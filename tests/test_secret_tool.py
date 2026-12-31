import importlib.util
from contextlib import redirect_stdout
import io
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "secret_tool", Path(__file__).resolve().parents[1] / "scripts/secret_tool.py"
)
secret = importlib.util.module_from_spec(spec)
spec.loader.exec_module(secret)


class MemoryStore:
    name = "memory-test"

    def __init__(self):
        self.values = {}

    def get(self, service, username):
        return self.values.get((service, username))

    def set(self, service, username, value):
        self.values[(service, username)] = value

    def delete(self, service, username):
        self.values.pop((service, username), None)


class SecretToolTests(TestCase):
    def test_set_status_delete_and_event_log_never_store_value(self):
        store = MemoryStore()
        with TemporaryDirectory() as folder, patch.object(secret, "EVENTS_PATH", Path(folder) / "events.jsonl"):
            stored = secret.set_secret(store, "baidu-netdisk", "access_token", "super-secret")
            status = secret.status_secret(store, "baidu-netdisk", "access_token")
            deleted = secret.delete_secret(store, "baidu-netdisk", "access_token", confirm=True)
            self.assertEqual(stored["status"], "stored")
            self.assertEqual(status["status"], "present")
            self.assertEqual(deleted["status"], "deleted")
            self.assertNotIn("super-secret", (Path(folder) / "events.jsonl").read_text(encoding="utf-8"))

    def test_run_injects_secret_and_redacts_child_output(self):
        store = MemoryStore()
        store.set("demo", "token", "super-secret")
        command = [sys.executable, "-c", "import os; print(os.environ['DEMO_TOKEN']); print('safe')"]
        with TemporaryDirectory() as folder, patch.object(secret, "EVENTS_PATH", Path(folder) / "events.jsonl"):
            result, code = secret.run_with_secret(store, "demo", "token", "DEMO_TOKEN", command)
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "passed")
        self.assertNotIn("super-secret", result["stdout"])
        self.assertIn("<redacted>", result["stdout"])
        self.assertIn("safe", result["stdout"])
        self.assertFalse(result["value_exposed"])

    def test_run_failure_is_returned_without_secret(self):
        store = MemoryStore()
        store.set("demo", "token", "super-secret")
        command = [sys.executable, "-c", "import os,sys; sys.stderr.write(os.environ['DEMO_TOKEN']); raise SystemExit(3)"]
        with TemporaryDirectory() as folder, patch.object(secret, "EVENTS_PATH", Path(folder) / "events.jsonl"):
            result, code = secret.run_with_secret(store, "demo", "token", "DEMO_TOKEN", command)
        self.assertEqual(code, 3)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["stderr"], "<redacted>")

    def test_invalid_names_and_unconfirmed_delete_are_rejected(self):
        store = MemoryStore()
        with self.assertRaises(secret.SecretToolError):
            secret.set_secret(store, "bad/service", "token", "value")
        with self.assertRaises(secret.SecretToolError):
            secret.run_with_secret(store, "demo", "token", "lowercase", ["echo", "x"])
        with self.assertRaises(secret.SecretToolError):
            secret.delete_secret(store, "demo", "token", confirm=False)

    def test_cli_status_json_is_metadata_only(self):
        store = MemoryStore()
        store.set("demo", "token", "super-secret")
        output = io.StringIO()
        with TemporaryDirectory() as folder, patch.object(secret, "EVENTS_PATH", Path(folder) / "events.jsonl"), redirect_stdout(output):
            code = secret.main(["status", "demo", "token", "--json"], store=store)
        self.assertEqual(code, 0)
        self.assertIn('"status": "present"', output.getvalue())
        self.assertNotIn("super-secret", output.getvalue())

    def test_list_reports_metadata_and_never_values(self):
        store = MemoryStore()
        store.set("demo", "token", "super-secret")
        with TemporaryDirectory() as folder, patch.object(secret, "EVENTS_PATH", Path(folder) / "events.jsonl"), patch.object(secret, "CATALOG_PATH", Path(folder) / "catalog.json"):
            secret.set_secret(store, "demo", "token", "super-secret", "Demo access token", "demo-token")
            result = secret.list_secrets(store)
        self.assertEqual(result["status"], "listed")
        self.assertEqual(result["items"][0]["description"], "Demo access token")
        self.assertNotIn("super-secret", str(result))

    def test_export_requires_explicit_confirmation(self):
        store = MemoryStore()
        self.assertEqual(secret.main(["export", "--output", "bundle.json"], store=store), 2)

    def test_cli_import_previews_before_optional_local_write(self):
        source = MemoryStore()
        source.set("demo", "token", "super-secret")
        target = MemoryStore()
        with TemporaryDirectory() as folder, patch.object(secret, "CATALOG_PATH", Path(folder) / "catalog.json"):
            bundle_path = Path(folder) / "bundle.json"
            secret.export_bundle(source, [{"service": "demo", "username": "token", "description": "Demo"}], bundle_path, "correct")
            with patch("getpass.getpass", return_value="correct"), redirect_stdout(io.StringIO()) as output:
                self.assertEqual(secret.main(["import", str(bundle_path), "--json"], store=target), 0)
            self.assertIsNone(target.get("demo", "token"))
            self.assertIn('"status": "previewed"', output.getvalue())
            with patch("getpass.getpass", return_value="correct"):
                self.assertEqual(secret.main(["import", str(bundle_path), "--confirm-local-write", "--json"], store=target), 0)
            self.assertEqual(target.get("demo", "token"), "super-secret")
