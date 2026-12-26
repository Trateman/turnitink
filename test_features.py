import io
import unittest
import zipfile

from citations import (
    citation_marker, draft_sentences, export_bibtex, export_json,
    insert_citation, make_reference,
)
from docproc import process_files
from humanizer import Report, humanize
from protected import combine_protected_terms, parse_protected_terms
from similarity import compare_documents, report_text
from voice import analyze_voice

PASSAGE = (
    "Prior to the trial, the library staff utilized the Atlas-7 booking system on a daily basis. "
    "The team reviewed the report. In March 2025, the average wait fell from 18 minutes to "
    "12 minutes [1]."
)


class SimilarityTests(unittest.TestCase):
    def test_identical_documents_score_full_overlap(self):
        comparison = compare_documents(PASSAGE, PASSAGE)
        self.assertIsNotNone(comparison)
        for value in (comparison.vocabulary, comparison.frequency, comparison.five_gram,
                      comparison.winnowing, comparison.tfidf, comparison.lcs):
            self.assertAlmostEqual(value, 1.0, places=6)
        self.assertEqual(comparison.band, "High textual overlap")
        self.assertTrue(comparison.matches)
        self.assertEqual(comparison.matches[0].coverage, 100.0)
        report = report_text(PASSAGE, PASSAGE, comparison, 0.01)
        self.assertIn("TF-IDF cosine: 100.0%", report)
        self.assertIn("Matching passages", report)
        self.assertIn("not an originality", report)

    def test_unrelated_documents_score_zero(self):
        other = "Astronomers measured ocean currents and volcanic rocks across remote islands."
        comparison = compare_documents(PASSAGE, other)
        self.assertIsNotNone(comparison)
        for value in (comparison.vocabulary, comparison.frequency, comparison.five_gram,
                      comparison.winnowing, comparison.tfidf, comparison.lcs):
            self.assertAlmostEqual(value, 0.0, places=6)
        self.assertEqual(comparison.band, "No measurable overlap")
        self.assertFalse(comparison.matches)
        self.assertFalse(comparison.phrases)

    def test_partial_overlap_finds_matching_passage(self):
        left = "The library trial reduced waiting times for students and staff during the spring term."
        right = "The library trial reduced waiting times for visitors and staff during the autumn term."
        comparison = compare_documents(left, right)
        self.assertGreater(comparison.vocabulary, 0.5)
        self.assertGreater(comparison.lcs, 0.5)
        self.assertLess(comparison.five_gram, 1.0)
        self.assertTrue(any("The library trial reduced waiting times" in match.text_a
                            for match in comparison.matches))
        self.assertIn(comparison.band, {"Moderate textual overlap", "High textual overlap"})

    def test_short_and_empty_inputs(self):
        short = compare_documents("one two three", "one two three")
        self.assertIsNone(short.five_gram)
        self.assertIsNone(short.winnowing)
        self.assertEqual(short.lcs, 1.0)
        self.assertEqual(short.matches, ())
        self.assertIsNone(compare_documents("", "some words here"))
        self.assertIn("Enter text", report_text("", "some words here", None))


class CitationFeatureTests(unittest.TestCase):
    def setUp(self):
        self.reference = make_reference(
            "Lee, Sam", "Library trial", "2025", "Example Journal", "10.1234/test", set()
        )

    def test_markers_and_exports(self):
        self.assertEqual(citation_marker(self.reference, "author-date"), "(Lee, 2025)")
        self.assertEqual(citation_marker(self.reference, "numbered", 3), "[3]")
        self.assertEqual(citation_marker(self.reference, "latex"), r"\cite{lee2025}")
        with self.assertRaises(ValueError):
            citation_marker(self.reference, "unknown")
        self.assertIn("author = {Lee, Sam}", export_bibtex([self.reference]))
        self.assertIn('"title": "Library trial"', export_json([self.reference]))

    def test_insert_citation_in_sentences(self):
        text = "The trial reduced waiting times. Staff reported fewer queues."
        cited, marker, inserted = insert_citation(text, self.reference, "author-date", 0)
        self.assertTrue(inserted)
        self.assertEqual(marker, "(Lee, 2025)")
        self.assertEqual(
            cited,
            "The trial reduced waiting times (Lee, 2025). Staff reported fewer queues.",
        )
        cited, _, _ = insert_citation(text, self.reference, "numbered", 1, number=3)
        self.assertEqual(cited, "The trial reduced waiting times. Staff reported fewer queues [3].")
        cited, _, _ = insert_citation(text, self.reference, "latex", 0)
        self.assertEqual(
            cited,
            r"The trial reduced waiting times \cite{lee2025}. Staff reported fewer queues.",
        )

    def test_quote_ellipsis_and_duplicate(self):
        quoted = 'She asked, "Does it work?"'
        cited, _, _ = insert_citation(quoted, self.reference)
        self.assertEqual(cited, 'She asked, "Does it work?" (Lee, 2025).')
        ellipsis, _, _ = insert_citation("The trial succeeded...", self.reference)
        self.assertEqual(ellipsis, "The trial succeeded... (Lee, 2025).")
        existing = "The trial succeeded (Lee, 2025)."
        unchanged, _, inserted = insert_citation(existing, self.reference)
        self.assertFalse(inserted)
        self.assertEqual(unchanged, existing)

    def test_errors_and_abbreviations(self):
        with self.assertRaises(ValueError):
            insert_citation("", self.reference)
        with self.assertRaises(ValueError):
            insert_citation("One sentence.", self.reference, sentence_index=4)
        self.assertEqual(
            draft_sentences("The trial ran. Smith et al. (2024) agreed. Done?"),
            ["The trial ran.", "Smith et al. (2024) agreed.", "Done?"],
        )


class VoiceTests(unittest.TestCase):
    def test_casual_sample(self):
        match = analyze_voice(
            "We don't think it's ready. It's not working, and we can't fix it today. We'll try tomorrow."
        )
        self.assertEqual(match.style, "casual")
        self.assertGreaterEqual(match.tone, 25)
        self.assertLessEqual(match.tone, 85)
        self.assertGreaterEqual(match.split_from, 12)
        self.assertLessEqual(match.split_from, 60)
        self.assertIn("Matched Casual style", match.summary)

    def test_academic_sample(self):
        match = analyze_voice(
            "The experimental investigation demonstrates considerable improvements in institutional "
            "outcomes across participating academic departments and regional public healthcare "
            "facilities throughout the study period. Researchers examined longitudinal measurements "
            "and evaluated several alternative methodological frameworks before publishing their "
            "conclusions in the national report."
        )
        self.assertEqual(match.style, "academic")
        self.assertGreater(match.avg_sentence_length, 18)
        self.assertLess(match.tone, 50)
        self.assertIn("Split from", match.summary)

    def test_short_and_empty_samples(self):
        with self.assertRaises(ValueError):
            analyze_voice("")
        with self.assertRaises(ValueError):
            analyze_voice("Too few words.")


class ProtectedTermTests(unittest.TestCase):
    def test_parse_list_and_object(self):
        self.assertEqual(parse_protected_terms(b'["Atlas-7", " utilized ", "atlas-7"]'),
                         ["Atlas-7", "utilized"])
        for key in ("protected_terms", "terms", "protected"):
            blob = ('{"%s": ["calibration", "uncertainty"]}' % key).encode()
            self.assertEqual(parse_protected_terms(blob), ["calibration", "uncertainty"])
        self.assertEqual(parse_protected_terms(b"[]"), [])

    def test_parse_errors(self):
        for blob in (b"not json", b'{"other": []}', b'{"protected_terms": "word"}',
                     b"[1, 2]", b'["' + b"x" * 121 + b'"]',
                     ('[' + ','.join('"w%d"' % i for i in range(501)) + ']').encode()):
            with self.assertRaises(ValueError):
                parse_protected_terms(blob)

    def test_combine_terms(self):
        self.assertEqual(
            combine_protected_terms("utilized, Atlas-7, utilized", ["atlas-7", "calibration", " "]),
            ["utilized", "Atlas-7", "calibration"],
        )


class HumanizerFeatureTests(unittest.TestCase):
    BASE = {
        "Seed": 0, "Tone": 0, "Structure": 0, "Wording": 100,
        "Direct verbs": False, "Synonym Swapping": False,
    }

    def test_cliche_and_wordy_toggles_are_independent(self):
        source = "Prior to the trial, the staff utilized the tools."
        cliches = humanize(source, 100, {
            **self.BASE, "Phrase Rewriting": True, "Tighten wording": False,
        })[0]
        self.assertEqual(cliches, "Prior to the trial, the staff used the tools.")
        wordy = humanize(source, 100, {
            **self.BASE, "Phrase Rewriting": False, "Tighten wording": True,
        })[0]
        self.assertEqual(wordy, "Before the trial, the staff utilized the tools.")
        untouched = humanize(source, 100, {
            **self.BASE, "Phrase Rewriting": False, "Tighten wording": False,
        })[0]
        self.assertEqual(untouched, source)

    def test_synonym_alignment_and_direct_verbs(self):
        source = "The student started the method."
        flags = {**self.BASE, "Phrase Rewriting": False, "Tighten wording": False,
                 "Synonym Swapping": True}
        self.assertEqual(humanize(source, 100, {**flags, "Synonym alignment": 0})[0], source)
        changed = humanize(source, 100, {**flags, "Synonym alignment": 100})[0]
        self.assertNotEqual(changed, source)
        self.assertIn("learner", changed)
        direct = humanize("We reached a conclusion after reviewing the data.", 100, {
            **self.BASE, "Direct verbs": True, "Phrase Rewriting": False, "Tighten wording": False,
        })[0]
        self.assertEqual(direct, "We concluded after reviewing the data.")
        preposition = humanize("The team reached a conclusion about the schedule.", 100, {
            **self.BASE, "Direct verbs": True, "Phrase Rewriting": False, "Tighten wording": False,
        })[0]
        self.assertEqual(preposition, "The team decided on the schedule.")

    def test_context_sensitive_words_are_not_swapped(self):
        flags = {**self.BASE, "Synonym Swapping": True, "Synonym alignment": 100,
                 "Phrase Rewriting": False, "Tighten wording": False, "Direct verbs": False}
        for source in (
            "The manual is prepared to support community training.",
            "The information is available in the appendix.",
            "Let the fish grow for six months.",
            "The team will show participants how to fill the record sheets.",
            "We need to think about the pond design.",
            "Small-scale farmers grow fish in earthen ponds.",
            "Please keep the records in the office.",
            "The prices increase every year.",
            "This can lead to higher yields.",
            "We must cut the net carefully.",
            "The project will create jobs for youth.",
            "The biodiversity landscapes are mapped.",
            "Major constraints facing fish farmers.",
            "This is one of the most important factors.",
        ):
            self.assertEqual(humanize(source, 100, flags)[0], source)
        self.assertIn("learner", humanize("The student started the method.", 100, flags)[0])
        casual = {**flags, "Phrase Rewriting": True, "Tighten wording": True, "Direct verbs": True}
        self.assertNotIn("fields", humanize("The biodiversity landscapes are mapped.", 100, casual)[0])

    def test_expanded_passive_support(self):
        flags = {"Seed": 0, "Wording": 0, "Tone": 0, "Sentence Fusion": False,
                 "Split sentences": False}
        revised, _ = humanize("The report was examined by the committee.", 100, flags)
        self.assertEqual(revised, "The committee examined the report.")


class DocumentFeatureTests(unittest.TestCase):
    @staticmethod
    def _rewrite(text):
        revised = text.replace("utilize", "use")
        return revised, Report(changes=["rewrite"] if revised != text else [])

    def test_standard_word_protects_reference_sections(self):
        from docx import Document

        document = Document()
        document.add_paragraph("We utilize robust tools in the laboratory.")
        document.add_heading("References", 1)
        document.add_paragraph("Lee, S. (2025). How to utilize a library. Example Journal.")
        document.add_heading("Appendix A: Notes", 1)
        document.add_paragraph("We utilize the appendix method.")
        source = io.BytesIO()
        document.save(source)

        zip_bytes, [result], _ = process_files([("paper.docx", source.getvalue())], self._rewrite)
        self.assertEqual(result.output_name, "paper_humanized.docx")
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
            revised = Document(io.BytesIO(archive.read(result.output_name)))
        self.assertEqual(
            [paragraph.text for paragraph in revised.paragraphs],
            [
                "We use robust tools in the laboratory.",
                "References",
                "Lee, S. (2025). How to utilize a library. Example Journal.",
                "Appendix A: Notes",
                "We use the appendix method.",
            ],
        )

    def test_word_reviews_whole_sentence_across_markers_and_formatting(self):
        from docx import Document
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        document = Document()
        paragraph = document.add_paragraph()
        paragraph.add_run("The catfish ")
        italic = paragraph.add_run("Clarias gariepinus")
        italic.italic = True
        marker = OxmlElement("w:proofErr")
        marker.set(qn("w:type"), "spellStart")
        paragraph._p.insert(list(paragraph._p).index(italic._r) + 1, marker)
        paragraph.add_run(", has become one of the most important species. It is hardy.")
        source = io.BytesIO()
        document.save(source)

        seen = []

        def rewrite(text):
            seen.append(text)
            revised = text.replace("most important", "most key")
            return revised, Report(changes=["rewrite"] if revised != text else [])

        zip_bytes, [result], _ = process_files([("paper.docx", source.getvalue())], rewrite)
        self.assertIn(
            "The catfish Clarias gariepinus, has become one of the most important species. It is hardy.",
            seen,
        )
        self.assertFalse(any(chunk.lstrip().startswith(",") for chunk in seen))
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
            revised = Document(io.BytesIO(archive.read(result.output_name)))
        self.assertEqual(
            revised.paragraphs[0].text,
            "The catfish Clarias gariepinus, has become one of the most key species. It is hardy.",
        )
        self.assertEqual([run.text for run in revised.paragraphs[0].runs if run.italic],
                         ["Clarias gariepinus"])

    def test_corrupt_word_files_report_error_and_are_preserved(self):
        archive_input = io.BytesIO()
        with zipfile.ZipFile(archive_input, "w") as archive:
            archive.writestr("broken.docx", b"not a zip archive")
            archive.writestr("good.txt", b"These teams utilize robust tools daily.")
        zip_bytes, results, count = process_files(
            [("bundle.zip", archive_input.getvalue()), ("broken.docx", b"still not a zip")],
            self._rewrite,
        )
        by_name = {result.name: result for result in results}
        broken_member = by_name["bundle.zip → broken.docx"]
        self.assertIn("zip file", broken_member.error)
        self.assertIn("Not processed", broken_member.status)
        self.assertTrue(broken_member.untouched)
        self.assertIn("not a zip", by_name["broken.docx"].error)
        self.assertTrue(by_name["broken.docx"].untouched)
        self.assertFalse(by_name["bundle.zip → good.txt"].untouched)
        self.assertEqual(count, 1)
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
            self.assertEqual(archive.read("bundle.zip/broken.docx"), b"not a zip archive")
            self.assertEqual(archive.read("broken.docx"), b"still not a zip")
            self.assertIn(b"use", archive.read("bundle.zip/good.txt"))

    def test_revised_word_package_is_validated(self):
        from docx import Document

        document = Document()
        document.add_paragraph("The project utilized a useful method.")
        source = io.BytesIO()
        document.save(source)

        zip_bytes, [result], _ = process_files(
            [("verified.docx", source.getvalue())],
            lambda text: (text.replace("utilized", "used"), Report(changes=["rewrite"])),
        )
        self.assertFalse(result.untouched)
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
            output = archive.read(result.output_name)
        with zipfile.ZipFile(io.BytesIO(output)) as archive:
            self.assertIn("word/document.xml", archive.namelist())
            self.assertIsNone(archive.testzip())


if __name__ == "__main__":
    unittest.main()
