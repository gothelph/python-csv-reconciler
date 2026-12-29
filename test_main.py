import tempfile
import unittest
from pathlib import Path
from main import load_table, reconcile


class ReconcileTests(unittest.TestCase):
    def table(self, header, rows):
        return header, {row["id"]: row for row in rows}

    def test_changes_and_reordered_columns(self):
        before = self.table(["id", "value"], [{"id": "a", "value": "1"}, {"id": "b", "value": "2"}])
        after = self.table(["value", "id"], [{"id": "b", "value": "3"}, {"id": "c", "value": "4"}])
        result = reconcile(before, after, "id")
        self.assertEqual(result["summary"], {"added": 1, "removed": 1, "changed": 1, "unchanged": 0})
        self.assertEqual(result["changed"][0]["changes"]["value"], {"before": "2", "after": "3"})

    def test_ignored_column(self):
        before = self.table(["id", "time"], [{"id": "a", "time": "old"}])
        after = self.table(["id", "time"], [{"id": "a", "time": "new"}])
        self.assertEqual(reconcile(before, after, "id", ["time"])["summary"]["unchanged"], 1)
        with self.assertRaises(ValueError):
            reconcile(before, after, "id", ["id"])

    def test_csv_and_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.csv"
            path.write_text('\ufeffid,name\na,"one,two"\n', encoding="utf-8")
            self.assertEqual(load_table(path, "id")[1]["a"]["name"], "one,two")
            for text in ["id,x\na,1\na,2\n", "id,id\na,b\n", "id,x\n,1\n", "id,x\na\n"]:
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_table(path, "id")


if __name__ == "__main__":
    unittest.main()
