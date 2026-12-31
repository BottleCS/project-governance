"""Metadata catalog and password-encrypted secret bundles.

Values stay in the operating-system credential store. Export files use
Scrypt and AES-GCM from the optional ``cryptography`` package.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
from typing import Iterable

CATALOG_PATH = Path.home() / ".codex" / "governance" / "secrets.index.json"
FORMAT = "codex-governance-secret-bundle-v1"
PUBLIC_METADATA = ("alias", "service", "username", "description", "status", "created_at", "updated_at")


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def _load(path: Path = CATALOG_PATH) -> dict:
    if not Path(path).is_file():
        return {"version": 1, "items": []}
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"version": 1, "items": []}
    return value if isinstance(value, dict) else {"version": 1, "items": []}


def _save(value: dict, path: Path = CATALOG_PATH) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def upsert_metadata(service: str, username: str, description: str = "", alias: str = "", path: Path = CATALOG_PATH) -> dict:
    data = _load(path)
    items = data.setdefault("items", [])
    found = next((item for item in items if item.get("service") == service and item.get("username") == username), None)
    if found is None:
        found = {"service": service, "username": username, "created_at": _now()}
        items.append(found)
    if description:
        found["description"] = description
    found["alias"] = alias or found.get("alias") or f"{service}/{username}"
    found["updated_at"] = _now()
    found["status"] = "managed"
    _save(data, path)
    return {key: value for key, value in found.items() if key not in {"value", "secret"}}


def list_metadata(path: Path = CATALOG_PATH, events_path: Path | None = None) -> list[dict]:
    data = _load(path)
    items = {(item.get("service"), item.get("username")): dict(item) for item in data.get("items", []) if isinstance(item, dict)}
    if events_path and Path(events_path).is_file():
        for line in Path(events_path).read_text(encoding="utf-8").splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("action") == "set":
                key = (event.get("service"), event.get("username"))
                if all(key):
                    items.setdefault(key, {
                        "service": key[0], "username": key[1],
                        "alias": f"{key[0]}/{key[1]}",
                        "description": "未填写介绍", "status": "managed",
                    })
    public = [{key: item[key] for key in PUBLIC_METADATA if key in item} for item in items.values()]
    return sorted(public, key=lambda item: (str(item.get("service", "")), str(item.get("username", ""))))


def _crypto():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    except ImportError as exc:
        raise RuntimeError("安装可选依赖 cryptography 后才能导出或导入加密包") from exc
    return AESGCM, Scrypt


def _key(passphrase: str, salt: bytes):
    if not passphrase:
        raise ValueError("加密口令不能为空")
    _, Scrypt = _crypto()
    return Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(passphrase.encode("utf-8"))


def _decode_bundle(source: Path, passphrase: str) -> tuple[dict, str]:
    source = Path(source)
    envelope = json.loads(source.read_text(encoding="utf-8"))
    if envelope.get("format") != FORMAT:
        raise ValueError("unsupported encrypted bundle format")
    salt = base64.b64decode(envelope["salt"])
    nonce = base64.b64decode(envelope["nonce"])
    key = _key(passphrase, salt)
    AESGCM, _ = _crypto()
    plaintext = AESGCM(key).decrypt(nonce, base64.b64decode(envelope["ciphertext"]), FORMAT.encode("ascii"))
    payload = json.loads(plaintext.decode("utf-8"))
    if not isinstance(payload.get("items"), list) or not payload["items"]:
        raise ValueError("encrypted bundle contains no credential items")
    for item in payload["items"]:
        if not item.get("service") or not item.get("username") or not isinstance(item.get("value"), str) or not item["value"]:
            raise ValueError("encrypted bundle contains an invalid credential item")
    return payload, hashlib.sha256(source.read_bytes()).hexdigest()


def _preview_from_payload(store, source: Path, payload: dict, file_hash: str) -> dict:
    public_items = [{key: item.get(key) for key in ("alias", "service", "username", "description")} for item in payload["items"]]
    receipt_material = {
        "file_hash": file_hash,
        "target": getattr(store, "name", type(store).__name__),
        "items": public_items,
    }
    receipt = hashlib.sha256(json.dumps(receipt_material, ensure_ascii=True, sort_keys=True).encode("utf-8")).hexdigest()
    return {
        "status": "previewed",
        "receipt": receipt,
        "source": str(Path(source).resolve()),
        "items": public_items,
        "value_exposed": False,
    }


def preview_bundle(store, source: Path, passphrase: str) -> dict:
    payload, file_hash = _decode_bundle(source, passphrase)
    return _preview_from_payload(store, source, payload, file_hash)


def export_bundle(store, items: Iterable[dict], output: Path, passphrase: str) -> dict:
    AESGCM, _ = _crypto()
    selected = []
    for item in items:
        service, username = item["service"], item["username"]
        value = store.get(service, username)
        if value is None:
            raise ValueError(f"凭据不存在 {service}/{username}")
        selected.append({
            "alias": item.get("alias") or f"{service}/{username}",
            "service": service,
            "username": username,
            "description": item.get("description", ""),
            "value": value,
        })
    salt = os.urandom(16)
    nonce = os.urandom(12)
    key = _key(passphrase, salt)
    plaintext = json.dumps({"version": 1, "created_at": _now(), "items": selected}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, FORMAT.encode("ascii"))
    envelope = {
        "format": FORMAT,
        "kdf": "scrypt",
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
    }
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(envelope, ensure_ascii=True, indent=2) + "\n", encoding="utf-8", newline="\n")
    try:
        output.chmod(0o600)
    except OSError:
        pass
    return {"status": "exported", "output": str(output), "items": len(selected), "value_exposed": False}


def import_bundle(store, source: Path, passphrase: str, confirm: bool = False, metadata_path: Path = CATALOG_PATH, preview: dict | None = None) -> dict:
    payload, file_hash = _decode_bundle(source, passphrase)
    items = payload.get("items", [])
    current_preview = _preview_from_payload(store, source, payload, file_hash)
    if not confirm:
        return current_preview
    if not preview or not preview.get("receipt"):
        raise ValueError("preview is required before import")
    if preview.get("receipt") != current_preview["receipt"]:
        raise ValueError("preview is missing, stale or does not match this bundle")
    for item in items:
        store.set(item["service"], item["username"], item["value"])
        upsert_metadata(item["service"], item["username"], item.get("description", ""), item.get("alias", ""), metadata_path)
    return {"status": "imported", "items": len(items), "preview_receipt": current_preview["receipt"], "value_exposed": False}
