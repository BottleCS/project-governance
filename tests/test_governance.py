import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main, mock
import shutil

spec = importlib.util.spec_from_file_location("gov", Path(__file__).resolve().parents[1] / "scripts/governance_core.py")
gov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gov)
ORIGINAL = gov.KIT
SEC = ".agents/rules/security.md"


class GovernanceTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="governance-tests-")
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root = base / "项目 with space"
        self.root.mkdir()
        self.sec = self.root / SEC
        kit = base / "kit"
        for rel in [*gov.FILES.values(), "AGENTS.md.template",
                    "templates/project.yaml.template", "templates/secrets.index.yaml.template"]:
            (kit / rel).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ORIGINAL / rel, kit / rel)
        patch = mock.patch.multiple(gov, KIT=kit, VAULT=base / "vault")
        patch.start()
        self.addCleanup(patch.stop)

    def run_mode(self, mode, force=False, modules=False):
        return gov.sync(self.root, SimpleNamespace(mode=mode, force=force, modules_only=modules))

    def test_cli_works_without_optional_yaml_dependency(self):
        manifest = self.root / gov.MANIFEST
        manifest.parent.mkdir(parents=True)
        manifest.write_text('schema_version: "1"\nproject_id: demo\ndisplay_name: Demo\nvisibility: private\ngovernance_version: "5.1.0"\n', encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-S", "scripts/gov.py", "config", "validate", str(self.root), "--json"],
            cwd=ORIGINAL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["valid"])

    def test_health_includes_evidence_maturity_without_gating_unknowns(self):
        manifest = self.root / gov.MANIFEST
        manifest.parent.mkdir(parents=True)
        manifest.write_text('schema_version: "1"\nproject_id: demo\ndisplay_name: Demo\nvisibility: private\ngovernance_version: "5.1.0"\ntest_command: python -m unittest\n', encoding="utf-8")
        result, code = gov.inspect(self.root, SimpleNamespace(mode="health", modules_only=False, force=False))
        self.assertIn("maturity", result)
        self.assertGreaterEqual(result["maturity"]["passed"], 1)
        self.assertGreater(result["maturity"]["unknown"], 0)

    def test_template_health_does_not_report_missing_generated_rules(self):
        result, code = gov.inspect(gov.KIT, SimpleNamespace(mode="health", modules_only=False, force=False))
        self.assertNotIn("review-rules", result["risks"])
        self.assertIn("Template source", result["ruleScope"])

    def test_check_readonly_init_idempotent(self):
        self.assertEqual(self.run_mode("check")[1], 2)
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(self.run_mode("init")[1], 0)
        self.assertIsNone(self.run_mode("init")[0]["backup"])
        self.assertEqual(self.run_mode("check")[1], 0)
        self.assertIsNone(self.run_mode("update")[0]["backup"])

    def test_cli_init_creates_missing_project_directory(self):
        target = self.root / "new-project"
        result = subprocess.run(
            [sys.executable, "scripts/gov.py", "project", "init", str(target), "--json"],
            cwd=ORIGINAL,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(target.is_dir())
        self.assertTrue((target / "AGENTS.md").is_file())
        self.assertTrue((target / gov.MANIFEST).is_file())
        self.assertTrue((target / gov.SECRETS_INDEX).is_file())
        self.assertNotIn("负责人", (target / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertIn("经验闭环", (target / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertIn("Reproducible workflow", (target / ".agents/templates/session-summary.md").read_text(encoding="utf-8"))
        self.assertIn("Reuse check", (target / ".agents/rules/continuity.md").read_text(encoding="utf-8"))

    def test_project_manifest_is_user_owned_after_init(self):
        self.assertEqual(self.run_mode("init")[1], 0)
        manifest = self.root / gov.MANIFEST
        manifest.write_text('schema_version: "1"\nproject_id: my-app\ndisplay_name: My App\nvisibility: private\ngovernance_version: "5.1.0"\n', encoding="utf-8")
        self.assertEqual(self.run_mode("update")[1], 0)
        self.assertIn("project_id: my-app", manifest.read_text(encoding="utf-8"))
        validation = gov.validate_manifest(self.root)
        self.assertTrue(validation["valid"])

    def test_private_modules(self):
        (self.root / "preferences.md").write_bytes(b"private")
        self.assertEqual(self.run_mode("init", modules=True)[1], 0)
        self.assertFalse((self.root / gov.ENTRY).exists())
        self.assertEqual((self.root / "preferences.md").read_bytes(), b"private")

    def test_validate_manifest_uses_nested_yaml(self):
        manifest = self.root / gov.MANIFEST
        manifest.parent.mkdir(parents=True)
        manifest.write_text('''schema_version: "1"\nproject_id: demo\ndisplay_name: Demo\nvisibility: private\ngovernance_version: "4.0.0"\nbackup:\n  enabled: true\n  provider: restic\nrequired_checks:\n  - unit\n''', encoding="utf-8")
        result = gov.validate_manifest(self.root)
        self.assertTrue(result["valid"])
        self.assertEqual(result["data"]["backup"]["provider"], "restic")
        self.assertEqual(result["data"]["required_checks"], ["unit"])

    def test_invalid_yaml_fails_validation(self):
        manifest = self.root / gov.MANIFEST
        manifest.parent.mkdir(parents=True)
        manifest.write_text("project_id: [broken\n", encoding="utf-8")
        self.assertEqual(self.run_mode("check")[1], 2)
        result = gov.validate_manifest(self.root)
        self.assertFalse(result["valid"])
        self.assertTrue(result["errors"])

    def test_secrets_index_returns_metadata_only(self):
        index = self.root / gov.SECRETS_INDEX
        index.parent.mkdir(parents=True)
        index.write_text('''- name: API_TOKEN\n  source: Windows Credential Manager\n  description: service token\n  status: managed\n''', encoding="utf-8")
        result = gov.secrets_index(self.root)
        self.assertEqual(result["entries"][0]["name"], "API_TOKEN")
        self.assertNotIn("value", result["entries"][0])

    def test_invalid_secrets_index_fails(self):
        index = self.root / gov.SECRETS_INDEX
        index.parent.mkdir(parents=True)
        index.write_text("- name: [broken\n", encoding="utf-8")
        result = gov.secrets_index(self.root)
        self.assertTrue(result["errors"])
        self.assertEqual(gov.inspect(self.root, SimpleNamespace(mode="secrets"))[1], 2)

    def test_keep_project_entry(self):
        entry = self.root / gov.ENTRY
        entry.write_bytes(b"my project")
        self.assertEqual(self.run_mode("init")[1], 2)
        self.assertEqual(self.run_mode("update", force=True)[1], 2)
        self.assertEqual(entry.read_bytes(), b"my project")
        self.assertTrue((self.root / "AGENTS.md.new").is_file())

    def test_unknown_and_existing_candidate(self):
        self.sec.parent.mkdir(parents=True)
        self.sec.write_bytes(b"custom")
        self.assertEqual(self.run_mode("update")[1], 2)
        candidate = Path(str(self.sec) + ".new")
        self.assertEqual(candidate.read_bytes(), (gov.KIT / SEC).read_bytes())
        candidate.write_bytes(b"under review")
        self.run_mode("update")
        self.assertEqual(candidate.read_bytes(), b"under review")
        self.assertEqual(self.sec.read_bytes(), b"custom")

    def test_classify_local_both_force_restore(self):
        self.run_mode("init")
        self.sec.write_bytes(b"user")
        def status():
            return next(r["status"] for r in self.run_mode("check")[0]["results"] if r["path"] == SEC)
        self.assertEqual(status(), "local")
        (gov.KIT / SEC).write_bytes(b"upstream")
        self.assertEqual(status(), "conflict")
        backup = self.run_mode("update", force=True)[0]["backup"]
        self.assertEqual(self.sec.read_bytes(), b"upstream")
        gov.rollback(self.root, backup)
        self.assertEqual(self.sec.read_bytes(), b"user")

    def test_clean_upgrade_rollback(self):
        self.run_mode("init")
        old = self.sec.read_bytes()
        (gov.KIT / SEC).write_bytes(b"upstream")
        self.assertEqual(self.run_mode("check")[1], 2)
        backup = self.run_mode("update")[0]["backup"]
        self.assertEqual(self.sec.read_bytes(), b"upstream")
        gov.rollback(self.root, backup)
        self.assertEqual(self.sec.read_bytes(), old)

    def test_newer_edit_blocks_rollback(self):
        backup = self.run_mode("init")[0]["backup"]
        self.sec.write_bytes(b"changed later")
        with self.assertRaises(ValueError):
            gov.rollback(self.root, backup)
        self.assertEqual(self.sec.read_bytes(), b"changed later")
        self.assertTrue((self.root / gov.ENTRY).exists())

    def test_corrupt_snapshot(self):
        self.run_mode("init")
        self.sec.write_bytes(b"local")
        backup = Path(self.run_mode("update", force=True)[0]["backup"])
        (backup / "before" / SEC).write_bytes(b"bad")
        with self.assertRaises(ValueError):
            gov.rollback(self.root, backup)

    def test_preflight(self):
        (gov.KIT / SEC).unlink()
        with self.assertRaises(ValueError):
            self.run_mode("init")
        self.assertFalse(list(self.root.iterdir()))

    def test_mirror_compare(self):
        d = self.root.parent / "copy"
        d.mkdir()
        (self.root / "sample").write_bytes(b"source")
        self.assertEqual(gov.mirror_check(self.root, d)[1], 2)
        (d / "sample").write_bytes(b"source")
        self.assertEqual(gov.mirror_check(self.root, d)[1], 0)
        (d / "sample").write_bytes(b"change")
        self.assertEqual(gov.mirror_check(self.root, d)[1], 2)
        with self.assertRaises(ValueError):
            gov.mirror_check(self.root, self.root)

    def test_legacy_and_invalid_paths(self):
        self.assertFalse(gov.routed(b"project-governance-template-version: 1.1\n.agents/rules/"))
        self.assertFalse(gov.valid_target("../evil"))
        self.assertFalse(gov.valid_target("AGENTS.md.new.new"))
        self.assertTrue(gov.routed((gov.KIT / "AGENTS.md.template").read_bytes()))


if __name__ == "__main__":
    main()
