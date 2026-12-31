"""Safe Baidu Netdisk backup adapter using the official three-step upload flow.

The adapter uses only the Python standard library. It never accepts an access
token on the command line, never prints tokens, and never writes remotely
unless --confirm-external-write is supplied.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import random
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse, parse_qs, urlunparse
from urllib.request import Request, urlopen
import uuid


API_BASE = "https://pan.baidu.com/rest/2.0/xpan/file"
MULTIMEDIA_BASE = "https://pan.baidu.com/rest/2.0/xpan/multimedia"
UPLOAD_BASE = "https://d.pcs.baidu.com/rest/2.0/pcs/superfile2"
LOCATE_UPLOAD_BASE = "https://d.pcs.baidu.com/rest/2.0/pcs/file"
TOKEN_ENV = "BAIDU_NETDISK_ACCESS_TOKEN"
CHUNK_SIZE = 4 * 1024 * 1024
MAX_RETRIES = 3
SKIP_DIRS = {".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
             ".tox", ".mypy_cache", ".ruff_cache", "build", "dist"}
SKIP_FILE_NAMES = {".env", ".env.local", ".env.production", ".env.development"}
SKIP_FILE_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}
ON_DUP = {"fail": 0, "newcopy": 1, "overwrite": 2}


class BaiduNetdiskError(RuntimeError):
    """Sanitized adapter error."""


def _redact(value, extra_secret=None):
    text = str(value)
    secrets = {os.environ.get(TOKEN_ENV), extra_secret}
    for token in secrets:
        if token:
            text = text.replace(token, "<redacted>")
    return re.sub(r"access_token=[^&\s]+", "access_token=<redacted>", text)


def _remote_path(value):
    value = str(value or "").replace("\\", "/")
    if not value.startswith("/"):
        raise BaiduNetdiskError("remote path must start with /")
    path = PurePosixPath("/" + value.lstrip("/"))
    if ".." in path.parts:
        raise BaiduNetdiskError("remote path cannot contain ..")
    return "/" + "/".join(part for part in path.parts if part not in {"/", ""})


def _join_remote(root, relative):
    root = _remote_path(root)
    relative = str(relative).replace("\\", "/").lstrip("/")
    parts = [part for part in relative.split("/") if part not in {"", "."}]
    if any(part == ".." for part in parts):
        raise BaiduNetdiskError("relative path cannot contain ..")
    return root.rstrip("/") + "/" + "/".join(parts)


def collect_files(source):
    source = Path(source).expanduser().resolve()
    if not source.exists():
        raise BaiduNetdiskError(f"source does not exist: {source}")
    if source.is_file():
        return [(source, source.name)]
    if not source.is_dir():
        raise BaiduNetdiskError("source must be a file or directory")
    files = []
    for root, dirs, names in os.walk(source, followlinks=False):
        dirs[:] = sorted(name for name in dirs if name not in SKIP_DIRS)
        for name in sorted(names):
            if (name in SKIP_FILE_NAMES or name.startswith(".env.")
                    or Path(name).suffix.lower() in SKIP_FILE_SUFFIXES
                    or name.startswith(("id_rsa", "id_ed25519", "id_ecdsa", "id_dsa"))):
                continue
            path = Path(root) / name
            if path.is_symlink() or not path.is_file():
                continue
            files.append((path, path.relative_to(source).as_posix()))
    return files


def file_digest(path):
    content = hashlib.md5()
    chunks = []
    with path.open("rb") as stream:
        while True:
            block = stream.read(CHUNK_SIZE)
            if not block:
                break
            chunks.append(hashlib.md5(block).hexdigest())
            content.update(block)
    return content.hexdigest(), chunks


def _json_response(response):
    try:
        value = json.loads(response.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BaiduNetdiskError("Baidu Netdisk returned invalid JSON") from exc
    if not isinstance(value, dict):
        raise BaiduNetdiskError("Baidu Netdisk returned an unexpected response")
    errno = value.get("errno", 0)
    if isinstance(errno, int) and errno != 0:
        message = value.get("errmsg") or value.get("error_msg") or f"errno={errno}"
        raise BaiduNetdiskError(f"Baidu Netdisk API error {errno}: {_redact(message)}")
    return value


class BaiduNetdiskClient:
    def __init__(self, access_token, api_base=API_BASE, upload_base=UPLOAD_BASE,
                 locate_base=LOCATE_UPLOAD_BASE,
                 multimedia_base=MULTIMEDIA_BASE,
                 timeout=60, opener=urlopen, sleep=time.sleep):
        if not access_token:
            raise BaiduNetdiskError(f"set {TOKEN_ENV} in the process environment")
        self.access_token = access_token
        self.api_base = api_base
        self.upload_base = upload_base
        self.locate_base = locate_base
        self.multimedia_base = multimedia_base
        self.timeout = timeout
        self.opener = opener
        self.sleep = sleep

    def _safe(self, value):
        return _redact(value, self.access_token)

    def _call(self, base, params, form=None, files=None, method="POST"):
        query = dict(params)
        query["access_token"] = self.access_token
        url = base + "?" + urlencode(query)
        if method.upper() == "GET":
            body = None
            headers = {}
        elif files is None:
            body = urlencode(form or {}).encode("utf-8")
            headers = {"Content-Type": "application/x-www-form-urlencoded"}
        else:
            boundary = ("----governance-" + uuid.uuid4().hex).encode("ascii")
            pieces = []
            for key, value in files.get("fields", {}).items():
                pieces.extend([b"--" + boundary + b"\r\n",
                               f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode(),
                               str(value).encode("utf-8"), b"\r\n"])
            filename = files["filename"].replace('"', "_")
            pieces.extend([b"--" + boundary + b"\r\n",
                           f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode(),
                           b"Content-Type: application/octet-stream\r\n\r\n",
                           files["data"], b"\r\n--" + boundary + b"--\r\n"])
            body = b"".join(pieces)
            headers = {"Content-Type": f"multipart/form-data; boundary={boundary.decode()}"}
        request = Request(url, data=body, headers=headers, method=method.upper())
        last_error = None
        for attempt in range(MAX_RETRIES):
            try:
                with self.opener(request, timeout=self.timeout) as response:
                    return _json_response(response.read())
            except HTTPError as exc:
                last_error = exc
                if exc.code not in {408, 429, 500, 502, 503, 504} or attempt + 1 == MAX_RETRIES:
                    try:
                        body = exc.read()
                        detail = _json_response(body)
                        raise BaiduNetdiskError(str(detail)) from exc
                    except BaiduNetdiskError:
                        raise
                    except Exception:
                        raise BaiduNetdiskError(f"Baidu Netdisk HTTP error {exc.code}") from exc
            except (URLError, TimeoutError, OSError) as exc:
                last_error = exc
                if attempt + 1 == MAX_RETRIES:
                    raise BaiduNetdiskError(f"Baidu Netdisk network error: {self._safe(exc)}") from exc
            self.sleep((2 ** attempt) + random.random())
        raise BaiduNetdiskError(f"Baidu Netdisk request failed: {self._safe(last_error)}")

    def locate_upload(self, remote_path, uploadid):
        response = self._call(self.locate_base, {
            "method": "locateupload", "appid": "250528", "path": remote_path,
            "uploadid": uploadid, "upload_version": "2.0",
        })
        for key in ("servers", "bak_servers"):
            servers = response.get(key)
            if isinstance(servers, list):
                for item in servers:
                    if isinstance(item, dict) and item.get("server", "").startswith("https://"):
                        return item["server"]
        return None

    def upload_file(self, local_path, remote_path, ondup="fail"):
        local_path = Path(local_path)
        size = local_path.stat().st_size
        if size == 0:
            raise BaiduNetdiskError("Baidu Netdisk adapter does not upload empty files")
        content_md5, block_list = file_digest(local_path)
        rtype = ON_DUP[ondup]
        with local_path.open("rb") as stream:
            slice_md5 = hashlib.md5(stream.read(min(size, 256 * 1024))).hexdigest()
        precreate = self._call(self.api_base, {"method": "precreate"}, {
            "path": remote_path, "size": size, "isdir": 0, "autoinit": 1,
            "rtype": rtype, "block_list": json.dumps(block_list, separators=(",", ":")),
            "content-md5": content_md5,
            "slice-md5": slice_md5,
        })
        if precreate.get("return_type") == 2:
            return {"status": "already_exists", "remote_path": remote_path, "size": size,
                    "md5": content_md5}
        uploadid = precreate.get("uploadid")
        if not uploadid:
            raise BaiduNetdiskError("Baidu Netdisk precreate response did not include uploadid")
        required = precreate.get("block_list")
        indexes = list(range(len(block_list))) if not isinstance(required, list) else [int(item) for item in required]
        upload_base = self.upload_base
        try:
            upload_base = self.locate_upload(remote_path, uploadid) or upload_base
        except BaiduNetdiskError:
            upload_base = self.upload_base
        with local_path.open("rb") as stream:
            for index in indexes:
                stream.seek(index * CHUNK_SIZE)
                data = stream.read(CHUNK_SIZE)
                self._call(upload_base, {
                    "method": "upload", "type": "tmpfile", "path": remote_path,
                    "uploadid": uploadid, "partseq": index,
                }, files={"fields": {}, "filename": local_path.name, "data": data})
        created = self._call(self.api_base, {"method": "create"}, {
            "path": remote_path, "size": size, "isdir": 0, "uploadid": uploadid,
            "rtype": rtype, "block_list": json.dumps(block_list, separators=(",", ":")),
        })
        return {"status": "uploaded", "remote_path": remote_path, "size": size,
                "md5": content_md5, "fs_id": created.get("fs_id")}

    def _list_parent(self, remote_path):
        parent = str(PurePosixPath(remote_path).parent)
        items = []
        for start in range(0, 10000, 1000):
            response = self._call(self.api_base, {
                "method": "list", "dir": parent, "start": start, "limit": 1000,
            }, method="GET")
            page = response.get("list", [])
            if not isinstance(page, list):
                break
            items.extend(page)
            if len(page) < 1000:
                break
        return items

    def download_file(self, remote_path, local_path, overwrite=False):
        remote_path = _remote_path(remote_path)
        local_path = Path(local_path).expanduser().resolve()
        if local_path.exists() and not overwrite:
            raise BaiduNetdiskError(f"local target already exists: {local_path}")
        matches = [item for item in self._list_parent(remote_path)
                   if isinstance(item, dict) and item.get("path") == remote_path]
        if not matches:
            raise BaiduNetdiskError("remote file was not found")
        fs_id = matches[0].get("fs_id", matches[0].get("fsid"))
        if fs_id is None:
            raise BaiduNetdiskError("remote file metadata did not include fs_id")
        meta = self._call(self.multimedia_base, {
            "method": "filemetas", "fsids": json.dumps([fs_id], separators=(",", ":")), "dlink": 1,
        }, method="GET")
        entries = meta.get("list", [])
        if not entries or not isinstance(entries[0], dict) or not entries[0].get("dlink"):
            raise BaiduNetdiskError("remote file metadata did not include dlink")
        parsed = urlparse(entries[0]["dlink"])
        query = parse_qs(parsed.query)
        query["access_token"] = [self.access_token]
        dlink = urlunparse(parsed._replace(query=urlencode(query, doseq=True)))
        local_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = local_path.with_name(local_path.name + ".part")
        try:
            request = Request(dlink, headers={"User-Agent": "pan.baidu.com"}, method="GET")
            with self.opener(request, timeout=self.timeout) as response, temporary.open("wb") as stream:
                while True:
                    block = response.read(1024 * 1024)
                    if not block:
                        break
                    stream.write(block)
            os.replace(temporary, local_path)
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            try:
                temporary.unlink()
            except OSError:
                pass
            raise BaiduNetdiskError(f"Baidu Netdisk download failed: {self._safe(exc)}") from exc
        return {"status": "downloaded", "remote_path": remote_path,
                "local_path": str(local_path), "size": local_path.stat().st_size,
                "md5": file_digest(local_path)[0]}


def plan(source, target):
    files = collect_files(source)
    items = [{"local_path": str(path), "remote_path": _join_remote(target, relative),
              "size": path.stat().st_size} for path, relative in files]
    return {"status": "planned", "external_write": False, "source": str(Path(source).expanduser().resolve()),
            "remote_root": _remote_path(target), "files": items,
            "file_count": len(items), "total_bytes": sum(item["size"] for item in items),
            "skipped_directory_names": sorted(SKIP_DIRS)}


def upload(source, target, ondup="fail", confirm=False, access_token=None, client=None):
    result = plan(source, target)
    if not confirm:
        result["confirmation_required"] = True
        return result, 0
    client = client or BaiduNetdiskClient(access_token or os.environ.get(TOKEN_ENV))
    uploaded = []
    for item in result["files"]:
        try:
            uploaded.append(client.upload_file(item["local_path"], item["remote_path"], ondup=ondup))
        except (BaiduNetdiskError, OSError) as exc:
            uploaded.append({"status": "failed", "remote_path": item["remote_path"],
                             "error": _redact(exc)})
    result["external_write"] = True
    result["results"] = uploaded
    result["uploaded"] = sum(item["status"] == "uploaded" for item in uploaded)
    result["already_exists"] = sum(item["status"] == "already_exists" for item in uploaded)
    result["failed"] = sum(item["status"] == "failed" for item in uploaded)
    result["status"] = "passed" if result["failed"] == 0 else "failed"
    return result, 0 if result["failed"] == 0 else 2


def download_plan(remote, local):
    return {"status": "planned", "external_write": False, "local_write": False,
            "remote_path": _remote_path(remote),
            "local_path": str(Path(local).expanduser().resolve()),
            "confirmation_required": True}


def download(remote, local, confirm=False, overwrite=False, access_token=None, client=None):
    result = download_plan(remote, local)
    if not confirm:
        return result, 0
    client = client or BaiduNetdiskClient(access_token or os.environ.get(TOKEN_ENV))
    downloaded = client.download_file(remote, local, overwrite=overwrite)
    downloaded["external_write"] = False
    downloaded["local_write"] = True
    return downloaded, 0


def main():
    parser = argparse.ArgumentParser(description="Baidu Netdisk backup adapter")
    parser.add_argument("--mode", choices=["upload", "download"], default="upload")
    parser.add_argument("--source", required=True)
    parser.add_argument("--target", default="/apps/project-governance")
    parser.add_argument("--ondup", choices=sorted(ON_DUP), default="fail")
    parser.add_argument("--confirm-external-write", action="store_true")
    parser.add_argument("--confirm-local-write", action="store_true")
    parser.add_argument("--overwrite-local", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        if args.mode == "download":
            result, code = download(args.source, args.target, args.confirm_local_write,
                                    args.overwrite_local)
        else:
            result, code = upload(args.source, args.target, args.ondup, args.confirm_external_write)
    except (BaiduNetdiskError, OSError) as exc:
        result, code = {"status": "failed", "error": _redact(exc), "external_write": False}, 2
    print(json.dumps(result, ensure_ascii=True, indent=2) if args.json else
          f"baidu-netdisk={result['status']} files={result.get('file_count', 0)} failed={result.get('failed', 0)}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
