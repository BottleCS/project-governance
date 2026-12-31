import importlib.util
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

spec = importlib.util.spec_from_file_location("migration", Path(__file__).resolve().parents[1] / "scripts/migrate_workspace.py")
migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(migration)

class MigrationTests(TestCase):
    def make_repo(self, root, dirty=False):
        repo = root / "project"
        (repo / ".agents").mkdir(parents=True)
        (repo / "AGENTS.md").write_text("# Project\n", encoding="utf-8")
        (repo / ".agents/project.yaml").write_text('project_id: demo\ndisplay_name: Demo\nvisibility: private\ngovernance_version: "5.0.0"\n', encoding="utf-8")
        subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "test@example.invalid"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Test"], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-m", "baseline"], check=True, capture_output=True)
        if dirty:
            (repo / "change.txt").write_text("dirty", encoding="utf-8")
        return repo

    def test_high_confidence_migrates_without_repo_marker(self):
        with TemporaryDirectory() as folder:
            repo = self.make_repo(Path(folder))
            result = migration.migrate(repo)
            self.assertEqual(result["status"], "migrated")
            self.assertTrue((repo / ".agents/project-context.md").is_file())
            self.assertFalse((repo / ".agents/migration.json").exists())

    def test_dirty_project_is_skipped(self):
        with TemporaryDirectory() as folder:
            repo = self.make_repo(Path(folder), dirty=True)
            result = migration.migrate(repo)
            self.assertEqual(result["status"], "skipped")
            self.assertEqual(result["reason"], "uncommitted-work")
            self.assertFalse((repo / ".agents/project-context.md").exists())

    def test_nested_git_subdirectory_is_not_a_repository_root(self):
        with TemporaryDirectory() as folder:
            repo = self.make_repo(Path(folder))
            nested = repo / "nested"
            (nested / ".agents").mkdir(parents=True)
            (nested / "AGENTS.md").write_text("# Nested\n", encoding="utf-8")
            (nested / ".agents/project.yaml").write_text("project_id: nested\n", encoding="utf-8")
            ok, reason = migration.candidate(nested)
            self.assertFalse(ok)
            self.assertEqual(reason, "not-repository-root")

    def test_linked_governance_path_is_skipped(self):
        with TemporaryDirectory() as folder:
            repo = self.make_repo(Path(folder))
            external = Path(folder) / "external-agents.md"
            external.write_text("# External\n", encoding="utf-8")
            agents = repo / "AGENTS.md"
            agents.unlink()
            try:
                agents.symlink_to(external)
            except OSError:
                self.skipTest("symlink creation is unavailable")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "linked agents"], check=True, capture_output=True)
            ok, reason = migration.candidate(repo)
            self.assertFalse(ok)
            self.assertEqual(reason, "linked-governance-path")

    def test_failed_migration_restores_existing_context(self):
        with TemporaryDirectory() as folder:
            repo = self.make_repo(Path(folder))
            context = repo / ".agents/project-context.md"
            context.write_text("original context\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "context"], check=True, capture_output=True)
            manifest = repo / ".agents/project.yaml"
            manifest.write_bytes(b"project_id: \xff\n")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "corrupt manifest"], check=True, capture_output=True)
            result = migration.migrate(repo)
            self.assertEqual(result["status"], "failed-rolled-back")
            self.assertEqual(context.read_text(encoding="utf-8"), "original context\n")

    def test_failed_migration_preserves_existing_context_directory(self):
        with TemporaryDirectory() as folder:
            repo = self.make_repo(Path(folder))
            context = repo / ".agents/project-context.md"
            context.mkdir()
            (context / "keep.txt").write_text("keep\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "context directory"], check=True, capture_output=True)
            manifest = repo / ".agents/project.yaml"
            manifest.write_bytes(b"project_id: \xff\n")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", "corrupt manifest"], check=True, capture_output=True)
            result = migration.migrate(repo)
            self.assertEqual(result["status"], "failed-rolled-back")
            self.assertTrue(context.is_dir())
            self.assertEqual((context / "keep.txt").read_text(encoding="utf-8"), "keep\n")
