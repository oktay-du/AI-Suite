import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import suite_astra_support as support


class Controls(unittest.TestCase):
    def test_stats_feedback_once(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(support, "DB", Path(folder) / "report.db"),
        ):
            key = "1" * 32
            report = {"status": "Passed", "seconds": 1.2, "calls": []}
            support.record(key, report)
            support.record(key, report)
            self.assertTrue(support.feedback(key, 1)["saved"])
            self.assertTrue(support.feedback(key, -1)["saved"])
            self.assertFalse(support.feedback("bad", 1)["saved"])
            row = support.daily_report()["results"][0]
            self.assertEqual((row["jobs"], row["positive"], row["negative"]), (1, 0, 1))

    def test_secret_gate(self):
        self.assertFalse(support.memory("remember", "api key: fake_secret_value")["ok"])

    def test_file_formats(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "image.png"
            Image.new("RGB", (16, 16)).save(p)
            self.assertTrue(support.verify_artifact(p)["valid"])
            wrong = p.with_suffix(".jpg")
            wrong.write_bytes(p.read_bytes())
            self.assertFalse(support.verify_artifact(wrong)["valid"])
            text = Path(folder) / "a.json"
            text.write_text('{"a":1}', "utf8")
            self.assertTrue(support.verify_artifact(text)["valid"])
            text.write_text("{broken", "utf8")
            with self.assertRaises(ValueError):
                support.verify_artifact(text)

    def test_pii_report_does_not_copy_values(self):
        result = support.pii_patterns(
            "Test email name@example.invalid and token: secret_fake_value"
        )
        self.assertEqual(result["email"], 1)
        self.assertEqual(result["credential"], 1)
        self.assertNotIn("secret_fake_value", str(result))


if __name__ == "__main__":
    unittest.main()
