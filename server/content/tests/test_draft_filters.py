"""Draft list filtering/pagination tests with isolated storage."""
from __future__ import annotations
import json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))
from server.content import config, storage

VALID_DOC = {"schemaVersion": "content.document.v1", "doc": {"type": "doc", "content": []}}


class DraftFilterApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.old_paths = (storage._S, storage._E, storage._V, storage._L)
        storage._S = base / "drafts"
        storage._E = storage._S / "_entries.json"
        storage._V = storage._S / "revisions"
        storage._L = storage._S / ".global.lock"
        for title in ("Apple notes", "Banana guide", "Apricot diary"):
            storage.create_entry({"title": title, "tags": []}, VALID_DOC)
        entries = storage._load()
        apple = next(e for e in entries.values() if isinstance(e, dict) and e.get("title") == "Apple notes")
        apple["status"] = "PUBLISHED"
        storage._save(entries)
        from server.content.app import app
        self.app = app
        self.app.config.update(TESTING=True, SERVER_NAME="127.0.0.1:8770")

    def tearDown(self):
        storage._S, storage._E, storage._V, storage._L = self.old_paths
        self.tmp.cleanup()

    def _get(self, query):
        headers = {
            "X-Content-Studio-Token": config.get_token(),
            "Origin": "http://127.0.0.1:5175",
            "Host": "127.0.0.1:8770",
        }
        return self.app.test_client().get(f"/api/content-studio/drafts?{query}", headers=headers)

    def test_keyword_and_status_filter(self):
        response = self._get("keyword=apple&status=PUBLISHED")
        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.data)
        self.assertEqual([row["title"] for row in payload["data"]], ["Apple notes"])
        self.assertEqual(payload["pagination"]["totalItems"], 1)

    def test_pagination_applies_after_filtering(self):
        response = self._get("keyword=ap&page=2&pageSize=1")
        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.data)
        self.assertEqual(payload["pagination"]["totalItems"], 2)
        self.assertEqual(payload["pagination"]["totalPages"], 2)
        self.assertEqual(len(payload["data"]), 1)

    def test_invalid_status_is_rejected(self):
        self.assertEqual(self._get("status=UNKNOWN").status_code, 422)


if __name__ == "__main__":
    unittest.main()
