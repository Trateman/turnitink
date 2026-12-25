import io
import unittest
from unittest.mock import patch

from openpyxl import Workbook, load_workbook

from docproc import process_files
from humanizer import humanize, Report
from review import revision_diff, writing_report


class ReviewTests(unittest.TestCase):
    def test_structure_only(self):
        flags = {"Seed": 0, "Wording": 0, "Tone": 0, "Sentence Fusion": False}
        source = "The report was reviewed by the team. To reduce costs, we utilize shared equipment."
        result, _ = humanize(source, 100, flags)
        self.assertEqual(result, "The team reviewed the report. We utilize shared equipment to reduce costs.")
        self.assertEqual(humanize(source, 100, dict(flags, Structure=0))[0], source)

    def test_direct_verbs_and_seed(self):
        source = "We conducted an analysis of the data. We provided an explanation of the results."
        flags = {"Seed": 0, "Structure": 0, "Tone": 0}
        self.assertEqual(humanize(source, 100, flags)[0], "We analyzed the data. We explained the results.")
        self.assertEqual(humanize(source, 75, flags), humanize(source, 75, flags))
        locked = humanize(source, 100, {**flags, "Keep word count": True})[0]
        self.assertEqual(len(locked.split()), len(source.split()))
        self.assertIn("an analysis of", locked)

    def test_intensity_and_split_threshold(self):
        text = "We reviewed every case in the study, but the team did not change the criteria."
        flags = {"Seed": 1, "Tone": 0, "Wording": 0, "Split at": 12}
        self.assertIn(". But the team", humanize(text, 100, flags)[0])
        self.assertEqual(humanize(text, 100, {**flags, "Split at": 30})[0], text)

    def test_library_passages(self):
        examples = [
            "In order to reduce waiting times, the library introduced a new booking system. "
            "Furthermore, staff members utilize the system to track reservations and identify unused rooms.\n\n"
            "In March 2025, the average wait fell from 18 minutes to 12 minutes [1]. "
            "The pilot did not include weekend visitors. The results suggest that the new system may help, "
            "but they do not prove that it caused the decline.",
            "Please bring your library card to the front desk by 4:30 p.m. on Friday. "
            "If you cannot come in person, email help@example.org. The notice says, “Do not send your PIN.”\n\n"
            "You can renew up to three books online. DVDs must be returned in person.",
        ]
        for seed in range(5):
            flags = {"Seed": seed, "Tone": 80}
            first, second = [humanize(text, 100, flags)[0] for text in examples]
            self.assertIn("library introduced a new booking system to", first)
            for item in ("March 2025", "18 minutes", "12 minutes [1]", "\n\n", "may help"):
                self.assertIn(item, first)
            for item in ("4:30 p.m. on Friday", "help@example.org", "“Do not send your PIN.”\n\n", "DVDs"):
                self.assertIn(item, second)

    def test_zero_preserves_input_and_reports(self):
        text = "  We utilize  tools.\r\n\r\nWe utilize tools.  "
        output, report = humanize(text, 0, {})
        self.assertEqual(output, text)
        self.assertEqual(report.after, report.before)
        self.assertFalse(report.changes)

    def test_lock_rejects_only_expanding_line(self):
        def rewrite(text, flags, style, rng, p, protected, edits):
            edits.append(text)
            return text.replace("use", "make use of").replace("test", "check")

        with patch("humanizer._rewrite_line", rewrite):
            output, report = humanize("  We use it.\r\n\r\n\tWe test it. ", 70, {"Keep word count": True})
        self.assertEqual(output, "  We use it.\r\n\r\n\tWe check it. ")
        self.assertEqual(report.changes, ["We test it."])

    def test_report_counts_within_sentences(self):
        report = writing_report("We test tools. We test tools.\n" + "word " * 31)
        self.assertIn("2 × we test tools", report["Repeated phrases"])
        self.assertIn("2 × we test", report["Repeated openings"])
        self.assertEqual(len(report["Sentences over 30 words"]), 1)

    def test_diff_handles_deletion_and_markup(self):
        markup, percent = revision_diff("one two three four\n<script>", "one")
        self.assertEqual(percent, 80)
        self.assertNotIn("<script>", markup)
        self.assertIn("&lt;script&gt;", markup)

    def test_sparse_excel(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet["A1"] = "We utilize several useful tools today."
        sheet["AZ2500"] = "=SUM(1,2)"
        data = io.BytesIO()
        workbook.save(data)
        _, results, count = process_files(
            [("sample.xlsx", data.getvalue())],
            lambda s: (s.replace("utilize", "use"), Report(changes=["use"])),
        )
        self.assertEqual(count, 1)
        self.assertIn("Sheet!A1: We use", results[0].preview_after)
        self.assertEqual(load_workbook(io.BytesIO(results[0].data)).active["AZ2500"].value, "=SUM(1,2)")


if __name__ == "__main__":
    unittest.main()
