from pathlib import Path
from unittest import TestCase


class CliEncodingTests(TestCase):
    def test_machine_json_boundaries_use_ascii_escaping(self):
        scripts = Path(__file__).resolve().parents[1] / "scripts"
        offenders = []
        for path in scripts.glob("*.py"):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if "json.dumps" in line and "ensure_ascii=False" in line and ("print(" in line or "return (" in line):
                    offenders.append(f"{path.name}:{number}")
        self.assertEqual(offenders, [], f"machine-readable JSON must be ASCII-safe: {offenders}")
