import importlib.util
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse
from unittest import TestCase

spec = importlib.util.spec_from_file_location(
    "baidu_netdisk", Path(__file__).resolve().parents[1] / "scripts/baidu_netdisk.py"
)
baidu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baidu)


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        return self.payload


class StreamResponse(FakeResponse):
    def __init__(self, payload):
        self.payload = payload
        self.offset = 0

    def read(self, size=-1):
        if size is None or size < 0:
            size = len(self.payload) - self.offset
        value = self.payload[self.offset:self.offset + size]
        self.offset += len(value)
        return value


class BaiduNetdiskTests(TestCase):
    def test_plan_is_local_and_skips_dependency_directories(self):
        with TemporaryDirectory() as folder:
            root = Path(folder) / "项目"
            root.mkdir()
            (root / "source.txt").write_text("hello", encoding="utf-8")
            (root / ".git").mkdir()
            (root / ".git" / "secret.txt").write_text("skip", encoding="utf-8")
            (root / ".env").write_text("TOKEN=skip", encoding="utf-8")
            (root / ".env.test").write_text("TOKEN=skip", encoding="utf-8")
            (root / "private.pem").write_text("skip", encoding="utf-8")
            (root / "id_ed25519").write_text("skip", encoding="utf-8")
            result, code = baidu.upload(root, "/apps/demo", confirm=False)
            self.assertEqual(code, 0)
            self.assertEqual(result["status"], "planned")
            self.assertEqual(result["file_count"], 1)
            self.assertFalse(result["external_write"])
            self.assertTrue(result["confirmation_required"])

    def test_remote_path_rejects_traversal(self):
        with self.assertRaises(baidu.BaiduNetdiskError):
            baidu._remote_path("/apps/../outside")

    def test_empty_file_is_rejected_before_network_write(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "empty.txt"
            path.write_bytes(b"")
            client = baidu.BaiduNetdiskClient("token", opener=lambda *args, **kwargs: self.fail("network call"))
            with self.assertRaises(baidu.BaiduNetdiskError):
                client.upload_file(path, "/apps/demo/empty.txt")

    def test_upload_uses_precreate_slice_upload_and_create(self):
        calls = []

        def opener(request, timeout):
            calls.append(request)
            method = request.full_url.split("method=", 1)[1].split("&", 1)[0]
            if method == "precreate":
                return FakeResponse({"errno": 0, "return_type": 1, "uploadid": "upload-1", "block_list": [0, 1]})
            if method == "locateupload":
                return FakeResponse({"errno": 0, "servers": [{"server": "https://dynamic.test/upload"}]})
            if method == "upload":
                return FakeResponse({"errno": 0, "md5": "ok"})
            return FakeResponse({"errno": 0, "fs_id": 42})

        with TemporaryDirectory() as folder:
            path = Path(folder) / "large.bin"
            path.write_bytes(b"a" * (baidu.CHUNK_SIZE + 10))
            client = baidu.BaiduNetdiskClient("secret-token", api_base="https://api.test/file",
                                              upload_base="https://upload.test/file", opener=opener)
            result = client.upload_file(path, "/apps/demo/large.bin")
        self.assertEqual(result["status"], "uploaded")
        self.assertEqual(len(calls), 5)
        self.assertTrue(all("access_token=secret-token" in request.full_url for request in calls))
        self.assertTrue(calls[2].full_url.startswith("https://dynamic.test/upload"))
        self.assertEqual(calls[2].headers["Content-type"].split(";", 1)[0], "multipart/form-data")

    def test_overwrite_uses_official_rtype_mapping(self):
        observed = {}

        def opener(request, timeout):
            method = request.full_url.split("method=", 1)[1].split("&", 1)[0]
            if method == "precreate":
                observed["rtype"] = parse_qs(request.data.decode("utf-8"))["rtype"][0]
                return FakeResponse({"errno": 0, "return_type": 2})
            return FakeResponse({"errno": 0})

        with TemporaryDirectory() as folder:
            path = Path(folder) / "file.txt"
            path.write_text("data", encoding="utf-8")
            client = baidu.BaiduNetdiskClient("token", opener=opener, sleep=lambda _: None)
            result = client.upload_file(path, "/apps/demo/file.txt", ondup="overwrite")
        self.assertEqual(result["status"], "already_exists")
        self.assertEqual(observed["rtype"], "2")

    def test_unified_gov_command_defaults_to_local_plan(self):
        repo = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as folder:
            source = Path(folder) / "project"
            source.mkdir()
            (source / "file.txt").write_text("data", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "scripts/gov.py", "backup", "baidu-upload",
                 "--source", str(source), "--target", "/apps/demo", "--json"],
                cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "planned")
        self.assertFalse(payload["external_write"])

    def test_download_uses_list_metadata_and_atomic_local_write(self):
        calls = []

        def opener(request, timeout):
            calls.append(request)
            parsed = urlparse(request.full_url)
            query = parse_qs(parsed.query)
            method = query.get("method", [""])[0]
            if method == "list":
                return FakeResponse({"errno": 0, "list": [{"path": "/apps/demo/file.txt", "fs_id": 9}]})
            if method == "filemetas":
                return FakeResponse({"errno": 0, "list": [{"dlink": "https://download.test/file"}]})
            return StreamResponse(b"restored content")

        with TemporaryDirectory() as folder:
            target = Path(folder) / "restored.txt"
            client = baidu.BaiduNetdiskClient(
                "token", api_base="https://api.test/file", multimedia_base="https://api.test/media",
                opener=opener, sleep=lambda _: None,
            )
            result = client.download_file("/apps/demo/file.txt", target)
            self.assertEqual(target.read_bytes(), b"restored content")
        self.assertEqual(result["status"], "downloaded")
        self.assertEqual([parse_qs(urlparse(item.full_url).query).get("method", [""])[0]
                          for item in calls[:2]], ["list", "filemetas"])
        self.assertEqual(calls[2].headers["User-agent"], "pan.baidu.com")

    def test_download_paginates_parent_listing(self):
        starts = []

        def opener(request, timeout):
            query = parse_qs(urlparse(request.full_url).query)
            method = query.get("method", [""])[0]
            if method == "list":
                start = int(query["start"][0])
                starts.append(start)
                if start == 0:
                    return FakeResponse({"errno": 0, "list": [
                        {"path": f"/apps/demo/other-{index}.txt", "fs_id": index}
                        for index in range(1000)
                    ]})
                return FakeResponse({"errno": 0, "list": [{"path": "/apps/demo/file.txt", "fs_id": 9}]})
            if method == "filemetas":
                return FakeResponse({"errno": 0, "list": [{"dlink": "https://download.test/file"}]})
            return StreamResponse(b"paged")

        with TemporaryDirectory() as folder:
            target = Path(folder) / "restored.txt"
            client = baidu.BaiduNetdiskClient("token", opener=opener, sleep=lambda _: None)
            result = client.download_file("/apps/demo/file.txt", target)
            self.assertEqual(target.read_bytes(), b"paged")
        self.assertEqual(result["status"], "downloaded")
        self.assertEqual(starts, [0, 1000])

    def test_download_plan_does_not_require_token(self):
        result, code = baidu.download("/apps/demo/file.txt", Path("restore.txt"), confirm=False)
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "planned")
        self.assertTrue(result["confirmation_required"])

    def test_confirmed_upload_requires_token(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "file.txt"
            path.write_text("data", encoding="utf-8")
            with self.assertRaises(baidu.BaiduNetdiskError) as context:
                baidu.upload(path, "/apps/demo", confirm=True, access_token="")
        self.assertIn(baidu.TOKEN_ENV, str(context.exception))

    def test_network_error_does_not_expose_direct_token(self):
        def opener(request, timeout):
            raise URLError(f"failed https://example.invalid/?access_token=secret-token")

        client = baidu.BaiduNetdiskClient("secret-token", opener=opener, sleep=lambda _: None)
        with self.assertRaises(baidu.BaiduNetdiskError) as context:
            client._call("https://example.invalid/file", {"method": "precreate"}, {})
        self.assertNotIn("secret-token", str(context.exception))
        self.assertIn("<redacted>", str(context.exception))

    def test_local_http_roundtrip_uses_real_urllib_requests(self):
        calls = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def do_POST(self):
                query = parse_qs(urlparse(self.path).query)
                length = int(self.headers.get("Content-Length", "0"))
                self.rfile.read(length)
                method = query.get("method", [""])[0]
                calls.append((method, self.headers.get("Content-Type", ""), length))
                if method == "locateupload":
                    host = f"http://{self.server.server_address[0]}:{self.server.server_address[1]}"
                    payload = {"errno": 0, "servers": [{"server": host + "/upload"}]}
                elif method == "precreate":
                    payload = {"errno": 0, "return_type": 1, "uploadid": "local", "block_list": [0]}
                elif method == "upload":
                    payload = {"errno": 0, "md5": "ok"}
                else:
                    payload = {"errno": 0, "fs_id": 7}
                body = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with TemporaryDirectory() as folder:
                path = Path(folder) / "local.txt"
                path.write_text("local", encoding="utf-8")
                base = f"http://127.0.0.1:{server.server_port}"
                client = baidu.BaiduNetdiskClient("token", api_base=base + "/api",
                                                  upload_base=base + "/upload", locate_base=base + "/locate")
                result = client.upload_file(path, "/apps/demo/local.txt")
            self.assertEqual(result["status"], "uploaded")
            self.assertEqual([item[0] for item in calls], ["precreate", "locateupload", "upload", "create"])
            self.assertTrue(all(item[2] > 0 for item in calls if item[0] != "locateupload"))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_local_http_download_roundtrip_uses_real_urllib_requests(self):
        calls = []
        payload = b"restored over local HTTP"

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                return

            def _json(self, value):
                body = json.dumps(value).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                query = parse_qs(urlparse(self.path).query)
                method = query.get("method", [""])[0]
                calls.append((method, self.headers.get("User-Agent", "")))
                if method == "list":
                    self._json({"errno": 0, "list": [{"path": "/apps/demo/file.txt", "fs_id": 9}]})
                elif method == "filemetas":
                    host = f"http://{self.server.server_address[0]}:{self.server.server_address[1]}"
                    self._json({"errno": 0, "list": [{"dlink": host + "/download"}]})
                elif urlparse(self.path).path == "/download":
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                else:
                    self.send_error(404)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with TemporaryDirectory() as folder:
                target = Path(folder) / "nested" / "restored.txt"
                base = f"http://127.0.0.1:{server.server_port}"
                client = baidu.BaiduNetdiskClient("token", api_base=base + "/api",
                                                  multimedia_base=base + "/media")
                result = client.download_file("/apps/demo/file.txt", target)
                self.assertEqual(target.read_bytes(), payload)
            self.assertEqual(result["status"], "downloaded")
            self.assertEqual([item[0] for item in calls[:2]], ["list", "filemetas"])
            self.assertEqual(calls[2][0], "")
            self.assertEqual(calls[2][1], "pan.baidu.com")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
