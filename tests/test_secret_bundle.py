import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


spec = importlib.util.spec_from_file_location("secret_bundle", Path(__file__).resolve().parents[1] / "scripts/secret_bundle.py")
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)


class MemoryStore:
    def __init__(self):
        self.values = {}

    def get(self, service, username):
        return self.values.get((service, username))

    def set(self, service, username, value):
        self.values[(service, username)] = value


class SecretBundleTests(TestCase):
    def test_metadata_list_never_contains_values(self):
        with TemporaryDirectory() as folder:
            catalog = Path(folder) / "catalog.json"
            events = Path(folder) / "events.jsonl"
            bundle.upsert_metadata("demo", "token", "Demo token", "demo-token", catalog)
            catalog.write_text('{"items":[{"service":"demo","username":"token","alias":"demo-token","description":"Demo token","value":"secret-value"}]}', encoding="utf-8")
            events.write_text('{"action":"set","service":"other","username":"key"}\n', encoding="utf-8")
            items = bundle.list_metadata(catalog, events)
            self.assertEqual([item["alias"] for item in items], ["demo-token", "other/key"])
            self.assertNotIn("secret-value", str(items))

    def test_export_is_encrypted_and_import_requires_confirmation(self):
        source = MemoryStore()
        source.set("demo", "token", "secret-value")
        with TemporaryDirectory() as folder:
            output = Path(folder) / "secrets.age.json"
            item = {"service": "demo", "username": "token", "description": "demo"}
            result = bundle.export_bundle(source, [item], output, "passphrase")
            self.assertEqual(result["status"], "exported")
            raw = output.read_text(encoding="utf-8")
            self.assertNotIn("secret-value", raw)
            target = MemoryStore()
            target_catalog = Path(folder) / "target-catalog.json"
            preview = bundle.preview_bundle(target, output, "passphrase")
            self.assertEqual(preview["status"], "previewed")
            self.assertIsNone(target.get("demo", "token"))
            with patch.object(bundle, "_decode_bundle", wraps=bundle._decode_bundle) as decoder:
                imported = bundle.import_bundle(target, output, "passphrase", confirm=True, metadata_path=target_catalog, preview=preview)
            self.assertEqual(decoder.call_count, 1)
            self.assertEqual(imported["status"], "imported")
            self.assertEqual(target.get("demo", "token"), "secret-value")
            self.assertEqual(bundle.list_metadata(target_catalog)[0]["description"], "demo")

    def test_import_stops_when_preview_is_missing_or_stale(self):
        source = MemoryStore()
        source.set("demo", "token", "secret-value")
        with TemporaryDirectory() as folder:
            output = Path(folder) / "secrets.bundle"
            bundle.export_bundle(source, [{"service": "demo", "username": "token"}], output, "correct")
            target = MemoryStore()
            with self.assertRaisesRegex(ValueError, "preview is required"):
                bundle.import_bundle(target, output, "correct", confirm=True)
            preview = bundle.preview_bundle(target, output, "correct")
            output.write_text(output.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "stale"):
                bundle.import_bundle(target, output, "correct", confirm=True, preview=preview)
            self.assertIsNone(target.get("demo", "token"))

    def test_wrong_passphrase_does_not_import(self):
        source = MemoryStore()
        source.set("demo", "token", "secret-value")
        with TemporaryDirectory() as folder:
            output = Path(folder) / "secrets.age.json"
            bundle.export_bundle(source, [{"service": "demo", "username": "token"}], output, "correct")
            with self.assertRaises(Exception):
                bundle.import_bundle(MemoryStore(), output, "wrong", confirm=True)
