import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

spec = importlib.util.spec_from_file_location("catalog", Path(__file__).resolve().parents[1] / "scripts/catalog.py")
catalog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(catalog)

class CatalogTests(TestCase):
    def make_project(self, root, name, project_id):
        project = root / name / ".agents"
        project.mkdir(parents=True)
        (project / "project.yaml").write_text(f"project_id: {project_id}\ndisplay_name: {name}\ngovernance_version: '5.1.0'\n", encoding="utf-8")

    def test_duplicate_project_id_is_reported(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            self.make_project(root, "a", "same")
            self.make_project(root, "b", "same")
            result = catalog.scan(root)
            self.assertEqual(result["count"], 2)
            self.assertEqual(result["risk_count"], 1)
            self.assertEqual(result["risks"][0]["risk"], "duplicate-project-id")

    def test_manifest_scan_skips_dependency_and_build_trees(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            self.make_project(root, "real", "real")
            self.make_project(root / "node_modules", "ignored", "ignored")
            self.make_project(root / "build", "ignored-build", "ignored-build")
            paths = list(catalog.find_manifests(root))
            self.assertEqual([path.parent.parent.name for path in paths], ["real"])
