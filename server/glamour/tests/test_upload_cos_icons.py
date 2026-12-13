import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from server.glamour.tools.upload_cos_icons import (
    collect_candidates,
    derive_bucket,
    normalize_relative_path,
    validate_candidates,
)


def _args(**overrides):
    base = {"files": None, "from_report": None, "since": None}
    base.update(overrides)
    return SimpleNamespace(**base)


class DeriveBucketTest(unittest.TestCase):
    def test_derives_bucket_from_mirror_layout(self):
        self.assertEqual(
            derive_bucket(Path("mirror/example-1000000000/ui/icon")),
            "example-1000000000",
        )

    def test_rejects_nonstandard_layout(self):
        with self.assertRaises(ValueError):
            derive_bucket(Path("mirror/invalid"))


class NormalizePathTest(unittest.TestCase):
    def test_normalizes_separators_and_leading_slash(self):
        self.assertEqual(normalize_relative_path("057000\\057387_hd.png"), "057000/057387_hd.png")
        self.assertEqual(normalize_relative_path("/057000/057387_hd.png"), "057000/057387_hd.png")


class ValidateCandidatesTest(unittest.TestCase):
    def test_accepts_icon_paths_and_skips_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "057000").mkdir()
            (root / "057000" / "057387_hd.png").write_bytes(b"x")
            candidates = validate_candidates(
                [{"rel": "057000/057387_hd.png", "abs": root / "057000" / "057387_hd.png"},
                 {"rel": "057000/057999_hd.png", "abs": root / "057000" / "057999_hd.png"}],
                root,
            )
            self.assertEqual([c["rel"] for c in candidates], ["057000/057387_hd.png"])

    def test_rejects_protected_or_malformed_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad_inputs = [
                "../info-custom/x.png",
                "info-custom/x.png",
                "sprites/x.png",
                "057000/057387.png",
                "057000/readme.txt",
            ]
            for rel in bad_inputs:
                with self.assertRaises(ValueError, msg=rel):
                    validate_candidates([{"rel": rel, "abs": root / rel}], root)


class CollectCandidatesTest(unittest.TestCase):
    def test_collects_from_report_manifest_and_healed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "057000").mkdir()
            (root / "057000" / "057387_hd.png").write_bytes(b"x")
            (root / "057000" / "057385_hd.png").write_bytes(b"x")
            report = root / "report.json"
            report.write_text(json.dumps({
                "manifest": [{"relativePath": "057000/057385_hd.png"}],
                "healed": [{"relativePath": "057000/057387_hd.png"}],
            }), encoding="utf-8")
            candidates = collect_candidates(root, _args(from_report=str(report)))
            self.assertEqual(
                [c["rel"] for c in candidates],
                ["057000/057385_hd.png", "057000/057387_hd.png"],
            )

    def test_dedupes_same_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidates = collect_candidates(
                root,
                _args(files=["057000/a_hd.png", "057000\\a_hd.png"]),
            )
            self.assertEqual(len(candidates), 1)


if __name__ == "__main__":
    unittest.main()
