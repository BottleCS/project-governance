"""Standalone secret lifecycle tool.

Secrets are entered interactively, stored in an OS credential backend, injected
only into a child process, and redacted from captured output. The tool never
accepts a secret as a command-line argument and never prints the raw value.
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import datetime as dt
import getpass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Protocol

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

try:
    from .secret_bundle import CATALOG_PATH, export_bundle, import_bundle, list_metadata, preview_bundle, upsert_metadata
    from .clipboard_secret import copy_with_countdown
except ImportError:
    from secret_bundle import CATALOG_PATH, export_bundle, import_bundle, list_metadata, preview_bundle, upsert_metadata
    from clipboard_secret import copy_with_countdown


SERVICE_PREFIX = "codex-governance"
EVENTS_PATH = Path.home() / ".codex" / "governance" / "secret-events.jsonl"
NOT_FOUND = 1168
GENERIC_CREDENTIAL = 1
PERSIST_LOCAL_MACHINE = 2


class SecretToolError(RuntimeError):
    """A safe, user-facing secret tool error."""


class SecretStore(Protocol):
    name: str

    def get(self, service: str, username: str) -> str | None: ...
    def set(self, service: str, username: str, value: str) -> None: ...
    def delete(self, service: str, username: str) -> None: ...


def _validate_part(value: str, label: str) -> str:
    value = str(value or "")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._@-]{0,127}", value):
        raise SecretToolError(f"{label} must contain only letters, digits, dot, underscore, @ or hyphen")
    return value


def _target(service: str, username: str) -> str:
    return f"{SERVICE_PREFIX}:{_validate_part(service, 'service')}:{_validate_part(username, 'username')}"


def _event(action: str, service: str, username: str, backend: str, status: str = "ok") -> None:
    EVENTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "action": action,
        "service": service,
        "username": username,
        "backend": backend,
        "status": status,
    }
    with EVENTS_PATH.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(record, ensure_ascii=True, sort_keys=True) + "\n")


class WindowsCredentialStore:
    """Native Windows Credential Manager backend using CredWrite/CredRead."""

    name = "windows-credential-manager"

    class _Credential(ctypes.Structure):
        _fields_ = [
            ("Flags", wintypes.DWORD),
            ("Type", wintypes.DWORD),
            ("TargetName", wintypes.LPWSTR),
            ("Comment", wintypes.LPWSTR),
            ("LastWritten", wintypes.FILETIME),
            ("CredentialBlobSize", wintypes.DWORD),
            ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
            ("Persist", wintypes.DWORD),
            ("AttributeCount", wintypes.DWORD),
            ("Attributes", ctypes.c_void_p),
            ("TargetAlias", wintypes.LPWSTR),
            ("UserName", wintypes.LPWSTR),
        ]

    def __init__(self):
        if os.name != "nt":
            raise SecretToolError("Windows Credential Manager is available only on Windows")
        self._advapi = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        self._advapi.CredWriteW.argtypes = [ctypes.POINTER(self._Credential), wintypes.DWORD]
        self._advapi.CredWriteW.restype = wintypes.BOOL
        self._advapi.CredReadW.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
            ctypes.POINTER(ctypes.POINTER(self._Credential)),
        ]
        self._advapi.CredReadW.restype = wintypes.BOOL
        self._advapi.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._advapi.CredDeleteW.restype = wintypes.BOOL
        self._advapi.CredFree.argtypes = [ctypes.c_void_p]
        self._advapi.CredFree.restype = None

    def get(self, service: str, username: str) -> str | None:
        pointer = ctypes.POINTER(self._Credential)()
        if not self._advapi.CredReadW(_target(service, username), GENERIC_CREDENTIAL, 0, ctypes.byref(pointer)):
            error = ctypes.get_last_error()
            if error == NOT_FOUND:
                return None
            raise OSError(error, "CredReadW failed")
        try:
            credential = pointer.contents
            data = ctypes.string_at(credential.CredentialBlob, credential.CredentialBlobSize)
            return data.decode("utf-8")
        finally:
            self._advapi.CredFree(pointer)

    def set(self, service: str, username: str, value: str) -> None:
        blob = value.encode("utf-8")
        buffer = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
        credential = self._Credential()
        credential.Type = GENERIC_CREDENTIAL
        credential.TargetName = _target(service, username)
        credential.CredentialBlobSize = len(blob)
        credential.CredentialBlob = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))
        credential.Persist = PERSIST_LOCAL_MACHINE
        credential.UserName = username
        if not self._advapi.CredWriteW(ctypes.byref(credential), 0):
            raise OSError(ctypes.get_last_error(), "CredWriteW failed")

    def delete(self, service: str, username: str) -> None:
        if not self._advapi.CredDeleteW(_target(service, username), GENERIC_CREDENTIAL, 0):
            error = ctypes.get_last_error()
            if error != NOT_FOUND:
                raise OSError(error, "CredDeleteW failed")


class KeyringStore:
    """Optional cross-platform keyring backend."""

    name = "python-keyring"

    def __init__(self):
        try:
            import keyring  # type: ignore
        except ImportError as exc:
            raise SecretToolError("install optional dependency 'keyring' for this platform") from exc
        self._keyring = keyring

    def get(self, service: str, username: str) -> str | None:
        return self._keyring.get_password(_target(service, username), username)

    def set(self, service: str, username: str, value: str) -> None:
        self._keyring.set_password(_target(service, username), username, value)

    def delete(self, service: str, username: str) -> None:
        try:
            self._keyring.delete_password(_target(service, username), username)
        except Exception as exc:
            if "not found" not in str(exc).lower() and "no password" not in str(exc).lower():
                raise


def default_store() -> SecretStore:
    if os.name == "nt":
        return WindowsCredentialStore()
    return KeyringStore()


def _redact(text: str, secret: str) -> str:
    if not secret:
        return text
    return text.replace(secret, "<redacted>")


def set_secret(store: SecretStore, service: str, username: str, value: str, description: str = "", alias: str = "") -> dict:
    _validate_part(service, "service")
    _validate_part(username, "username")
    if not value:
        raise SecretToolError("secret cannot be empty")
    store.set(service, username, value)
    upsert_metadata(service, username, description, alias, CATALOG_PATH)
    _event("set", service, username, store.name)
    return {"status": "stored", "service": service, "username": username, "backend": store.name}


def status_secret(store: SecretStore, service: str, username: str) -> dict:
    _validate_part(service, "service")
    _validate_part(username, "username")
    present = store.get(service, username) is not None
    _event("status", service, username, store.name)
    return {"status": "present" if present else "missing", "service": service,
            "username": username, "backend": store.name, "value_exposed": False}


def list_secrets(store: SecretStore | None = None) -> dict:
    items = list_metadata(CATALOG_PATH, EVENTS_PATH)
    if store is not None:
        for item in items:
            try:
                item["status"] = "present" if store.get(item["service"], item["username"]) is not None else "missing"
            except Exception:
                item["status"] = "unknown"
    return {"status": "listed", "items": items, "value_exposed": False}


def delete_secret(store: SecretStore, service: str, username: str, confirm: bool) -> dict:
    if not confirm:
        raise SecretToolError("deletion requires --confirm")
    _validate_part(service, "service")
    _validate_part(username, "username")
    store.delete(service, username)
    _event("delete", service, username, store.name)
    return {"status": "deleted", "service": service, "username": username,
            "backend": store.name, "value_exposed": False}


def run_with_secret(store: SecretStore, service: str, username: str, env_name: str,
                    command: list[str]) -> tuple[dict, int]:
    if not re.fullmatch(r"[A-Z_][A-Z0-9_]{0,127}", env_name):
        raise SecretToolError("env name must be an uppercase environment variable name")
    if not command:
        raise SecretToolError("run requires a command after --")
    secret = store.get(service, username)
    if secret is None:
        raise SecretToolError(f"secret is not stored for {service}/{username}")
    child_env = os.environ.copy()
    child_env[env_name] = secret
    completed = subprocess.run(command, env=child_env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", check=False)
    stdout = _redact(completed.stdout, secret)
    stderr = _redact(completed.stderr, secret)
    _event("run", service, username, store.name, "passed" if completed.returncode == 0 else "failed")
    return {"status": "passed" if completed.returncode == 0 else "failed",
            "returncode": completed.returncode, "service": service,
            "username": username, "env": env_name, "stdout": stdout,
            "stderr": stderr, "value_exposed": False}, completed.returncode


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OS-backed secret storage and safe child-process injection")
    sub = parser.add_subparsers(dest="action", required=True)

    def add_json(item):
        item.add_argument("--json", action="store_true")

    for action in ("set", "status", "delete"):
        item = sub.add_parser(action)
        item.add_argument("service")
        item.add_argument("username")
        add_json(item)
    sub.choices["delete"].add_argument("--confirm", action="store_true")
    sub.choices["set"].add_argument("--description", default="")
    sub.choices["set"].add_argument("--alias", default="")
    listing = sub.add_parser("list")
    add_json(listing)
    exporting = sub.add_parser("export")
    exporting.add_argument("--output", required=True)
    exporting.add_argument("--item", action="append", default=[], help="service/username, repeatable")
    exporting.add_argument("--confirm-export", action="store_true")
    exporting.add_argument("--clipboard", action="store_true", help="copy encrypted bundle text with countdown")
    exporting.add_argument("--clipboard-seconds", type=int, default=60)
    add_json(exporting)
    importing = sub.add_parser("import")
    importing.add_argument("bundle")
    importing.add_argument("--confirm-local-write", action="store_true")
    add_json(importing)
    copying = sub.add_parser("copy")
    copying.add_argument("service")
    copying.add_argument("username")
    copying.add_argument("--seconds", type=int, default=30)
    copying.add_argument("--confirm-clipboard", action="store_true")
    add_json(copying)
    run = sub.add_parser("run")
    run.add_argument("service")
    run.add_argument("username")
    run.add_argument("--env", required=True, dest="env_name")
    run.add_argument("command", nargs=argparse.REMAINDER)
    add_json(run)
    redact = sub.add_parser("redact")
    redact.add_argument("service")
    redact.add_argument("username")
    add_json(redact)
    return parser


def main(argv: list[str] | None = None, store: SecretStore | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        store = store or default_store()
        if args.action == "set":
            first = getpass.getpass("Secret: ")
            second = getpass.getpass("Repeat secret: ")
            if first != second:
                raise SecretToolError("secret values do not match")
            result = set_secret(store, args.service, args.username, first, args.description, args.alias)
            code = 0
        elif args.action == "status":
            result, code = status_secret(store, args.service, args.username), 0
        elif args.action == "delete":
            result, code = delete_secret(store, args.service, args.username, args.confirm), 0
        elif args.action == "list":
            result, code = list_secrets(store), 0
        elif args.action == "export":
            if not args.confirm_export:
                raise SecretToolError("export requires --confirm-export")
            items = list_metadata(CATALOG_PATH, EVENTS_PATH)
            if args.item:
                wanted = set()
                for value in args.item:
                    if "/" not in value:
                        raise SecretToolError("--item uses service/username format")
                    wanted.add(tuple(value.split("/", 1)))
                items = [item for item in items if (item.get("service"), item.get("username")) in wanted]
            if not items:
                raise SecretToolError("no exportable credential metadata")
            passphrase = getpass.getpass("Export passphrase: ")
            repeat = getpass.getpass("Repeat export passphrase: ")
            if passphrase != repeat:
                raise SecretToolError("export passphrases do not match")
            result = export_bundle(store, items, Path(args.output), passphrase)
            if args.clipboard:
                result["clipboard"] = copy_with_countdown(Path(args.output).read_text(encoding="utf-8"), args.clipboard_seconds)
            code = 0
        elif args.action == "import":
            passphrase = getpass.getpass("Import passphrase: ")
            preview = preview_bundle(store, Path(args.bundle), passphrase)
            if args.confirm_local_write:
                result = import_bundle(store, Path(args.bundle), passphrase, True, preview=preview)
            else:
                result = preview
            code = 0
        elif args.action == "copy":
            if not args.confirm_clipboard:
                raise SecretToolError("写入剪贴板需要 --confirm-clipboard")
            secret = store.get(args.service, args.username)
            if secret is None:
                raise SecretToolError(f"secret is not stored for {args.service}/{args.username}")
            result, code = copy_with_countdown(secret, args.seconds), 0
        elif args.action == "run":
            command = list(args.command)
            if command[:1] == ["--"]:
                command = command[1:]
            result, code = run_with_secret(store, args.service, args.username, args.env_name, command)
        else:
            secret = store.get(args.service, args.username)
            if secret is None:
                raise SecretToolError(f"secret is not stored for {args.service}/{args.username}")
            text = sys.stdin.read()
            result, code = {"status": "redacted", "service": args.service,
                            "username": args.username, "value_exposed": False}, 0
            sys.stdout.write(_redact(text, secret))
            _event("redact", args.service, args.username, store.name)
        if args.json:
            print(json.dumps(result, ensure_ascii=True, sort_keys=True))
        elif args.action != "redact":
            print(f"secret-tool={result['status']} service={result['service']} username={result['username']}")
        return code
    except (SecretToolError, OSError, ValueError) as exc:
        result = {"status": "failed", "error": str(exc), "value_exposed": False}
        if getattr(args, "json", False):
            print(json.dumps(result, ensure_ascii=True, sort_keys=True))
        else:
            print(f"secret-tool=failed error={exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
