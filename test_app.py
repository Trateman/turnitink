import io
import json
import unittest
import zipfile

from docx import Document
from streamlit.testing.v1 import AppTest


def button(at, label):
    return next(item for item in at.button if item.label == label)


def download(at, label):
    return next(item for item in at.get("download_button") if item.label == label)


class StudioButtonTests(unittest.TestCase):
    def test_every_button_workflow(self):
        at = AppTest.from_file("app.py", default_timeout=90).run()
        self.assertFalse(at.exception)

        # Voice matching and undo.
        at.text_area(key="voice_sample").set_value(
            "We don't think it's ready. It's not working, and we can't fix it today. We'll try tomorrow."
        ).run()
        button(at, "Match sample voice").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(at.selectbox(key="style").value, "Casual")
        self.assertEqual(at.slider(key="tune_tone").value, 85)
        self.assertEqual(at.slider(key="tune_length").value, 12)
        self.assertTrue(any("Matched Casual style" in item.value for item in at.success))
        at.text_area(key="voice_sample").set_value("Too short.").run()
        button(at, "Match sample voice").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("at least" in item.value.lower() for item in at.warning))
        self.assertEqual(at.selectbox(key="style").value, "Casual")
        self.assertEqual(at.slider(key="tune_tone").value, 85)
        self.assertFalse(button(at, "Undo matched voice").disabled)
        button(at, "Undo matched voice").click().run()
        self.assertEqual(at.selectbox(key="style").value, "Conversational")
        self.assertEqual(at.slider(key="tune_tone").value, 65)
        self.assertEqual(at.slider(key="tune_length").value, 26)
        self.assertTrue(button(at, "Undo matched voice").disabled)

        # Profile preset changes all four sliders.
        at.selectbox(key="tune_profile").set_value("Deep").run()
        self.assertEqual(at.slider(key="intensity").value, 100)
        self.assertEqual(at.slider(key="tune_wording").value, 100)
        self.assertEqual(at.slider(key="tune_structure").value, 100)
        self.assertEqual(at.slider(key="tune_tone").value, 80)
        self.assertEqual(at.slider(key="tune_synonym").value, 100)
        at.selectbox(key="tune_profile").set_value("Balanced").run()

        # Protected-term JSON import merges with the text box.
        terms_uploader = next(item for item in at.get("file_uploader")
                              if item.label == "Import terms (.json)")
        terms_uploader.upload(
            "terms.json", json.dumps(["utilized", "Atlas-7", "calibration"]).encode(),
            "application/json",
        ).run()
        self.assertTrue(any("Imported 3 protected terms" in item.value for item in at.caption))

        # Direct text revise, manual edit, undo, report, clear.
        source_text = (
            "Prior to the trial, the library staff utilized the Atlas-7 booking system on a daily basis. "
            "The team reviewed the report."
        )
        at.text_area(key="original_text").set_value(source_text).run()
        button(at, "Revise draft").click().run()
        self.assertFalse(at.exception)
        generated = at.text_area(key="revision_text").value
        self.assertTrue(generated)
        self.assertNotEqual(generated, source_text)
        self.assertIn("utilized", generated)
        self.assertIn("Atlas-7", generated)
        self.assertTrue(any(metric.label == "Automatic edits" for metric in at.metric))

        highlight = next(item for item in at.toggle if item.label == "Highlight changes")
        highlight.set_value(True).run()
        self.assertTrue(any("revision-diff" in item.proto.body for item in at.get("html")))

        at.text_area(key="revision_text").set_value("Manual revision.").run()
        button(at, "Undo manual edits").click().run()
        self.assertEqual(at.text_area(key="revision_text").value, generated)
        download(at, "Download revised text")

        button(at, "Analyze writing").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(at.metric)
        download(at, "Download writing report")

        at.number_input(key="word_target").set_value(10).run()
        self.assertTrue(any("over limit" in item.value for item in at.caption))

        button(at, "Clear draft").click().run()
        self.assertEqual(at.text_area(key="original_text").value, "")
        self.assertEqual(at.text_area(key="revision_text").value, "")
        self.assertTrue(button(at, "Clear draft").disabled)

        # Word processing, reference protection, download and clearing uploads.
        document = Document()
        document.add_paragraph(
            "In order to reduce waiting times, the library staff utilized the Atlas-7 booking system "
            "on a daily basis."
        )
        document.add_heading("References", 1)
        reference_text = "Lee, S. (2025). How to utilize a library. Example Journal."
        document.add_paragraph(reference_text)
        source = io.BytesIO()
        document.save(source)
        doc_uploader = next(item for item in at.get("file_uploader")
                            if item.label == "Choose documents or ZIP archives")
        doc_uploader.upload(
            "study.docx", source.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ).run()
        self.assertTrue(any("1 file selected" in item.value for item in at.caption))
        mode = next(item for item in at.radio if item.label == "Word editing mode")
        self.assertEqual(mode.value, "Standard rewrite")
        mode.set_value("Standard rewrite").run()
        button(at, "Revise document").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Document humanized successfully" in item.value for item in at.success))
        download(at, "Download Humanized Word Document (.docx)")
        batch = at.session_state["doc_batch"]
        with zipfile.ZipFile(io.BytesIO(batch[2])) as archive:
            word_name = batch[3][0].output_name
            revised = Document(io.BytesIO(archive.read(word_name)))
        self.assertNotEqual(revised.paragraphs[0].text, document.paragraphs[0].text)
        self.assertEqual(revised.paragraphs[2].text, reference_text)

        button(at, "Clear uploads").click().run()
        self.assertFalse(any(item.label == "Download results (.zip)" for item in at.get("download_button")))
        self.assertNotIn("doc_batch", at.session_state)

        # Corrupt Word file is named and preserved.
        corrupt_uploader = next(item for item in at.get("file_uploader")
                                if item.label == "Choose documents or ZIP archives")
        corrupt_uploader.upload(
            "broken.docx", b"This is not a zip archive",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ).run()
        button(at, "Revise document").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("broken.docx" in item.value and "zip" in item.value for item in at.error))
        self.assertTrue(any("No documents were humanized" in item.value for item in at.warning))
        button(at, "Clear uploads").click().run()

        # Code comments: valid source, download, then invalid source warning.
        at.button(key="nav_code").click().run()
        self.assertEqual(at.title[0].value, "Code comments")
        at.text_area[0].set_value(
            "# Please utilize this function to facilitate the process\nprint('# utilize this string')\n"
        ).run()
        button(at, "Humanize comments").click().run()
        self.assertFalse(at.exception)
        self.assertIn("print('# utilize this string')", at.code[0].value)
        download(at, "Download source")
        at.text_area[0].set_value("def (:").run()
        button(at, "Humanize comments").click().run()
        self.assertTrue(any("Source left unchanged" in item.value for item in at.warning))

        # Similarity: compare, metrics, clear, empty warning.
        at.button(key="nav_similarity").click().run()
        self.assertEqual(at.title[0].value, "Compare documents")
        passage = (
            "Prior to the trial, the library staff utilized the Atlas-7 booking system on a daily basis. "
            "The team reviewed the report."
        )
        at.text_area(key="similarity_a").set_value(passage).run()
        at.text_area(key="similarity_b").set_value(passage).run()
        button(at, "Compare passages").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.metric), 6)
        self.assertTrue(all(metric.value == "100.0%" for metric in at.metric))
        self.assertTrue(any("High textual overlap" in item.value for item in at.info))
        download(at, "Download comparison report")
        button(at, "Clear comparison").click().run()
        self.assertEqual(at.text_area(key="similarity_a").value, "")
        self.assertEqual(at.text_area(key="similarity_b").value, "")
        button(at, "Compare passages").click().run()
        self.assertTrue(any("Enter passages that contain words" in item.value for item in at.warning))

        # Citations: add verified reference, insert citation, download, remove.
        at.button(key="nav_citation").click().run()
        self.assertEqual(at.title[0].value, "Citations")
        for label, value in {
            "Authors": "Lee, Sam", "Title": "Library trial", "Year": "2025",
            "Journal (optional)": "Example Journal", "DOI (optional)": "10.1234/test",
        }.items():
            next(item for item in at.text_input if item.label == label).set_value(value)
        button(at, "Add reference").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.session_state["references"]), 1)
        for item in at.text_input:
            if item.label in ("Authors", "Title", "Year", "Journal (optional)", "DOI (optional)"):
                item.set_value({
                    "Authors": "Ng, Ada", "Title": "Second study", "Year": "2026",
                    "Journal (optional)": "", "DOI (optional)": "",
                }[item.label])
        button(at, "Add reference").click().run()
        self.assertEqual(len(at.session_state["references"]), 2)
        next(item for item in at.selectbox
             if item.label == "Reference to cite").set_value(1).run()
        button(at, "Remove last reference").click().run()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.session_state["references"]), 1)
        self.assertEqual(
            next(item for item in at.selectbox if item.label == "Reference to cite").options,
            ["(Lee, 2025) — Library trial"],
        )
        at.get("file_uploader")[0].upload(
            "draft.txt", b"The uploaded trial reduced waiting times. Staff reported fewer queues.",
            "text/plain",
        ).run()
        self.assertEqual(
            at.text_area(key="citation_draft").value,
            "The uploaded trial reduced waiting times. Staff reported fewer queues.",
        )
        at.text_area(key="citation_draft").set_value(
            "The library trial reduced waiting times. Staff reported fewer queues."
        ).run()
        button(at, "Insert citation").click().run()
        self.assertFalse(at.exception)
        cited = next(item for item in at.text_area if item.label == "Draft with citation")
        self.assertEqual(
            cited.value,
            "The library trial reduced waiting times (Lee, 2025). Staff reported fewer queues.",
        )
        download(at, "Download cited draft (.txt)")
        button(at, "Remove last reference").click().run()
        self.assertEqual(at.session_state["references"], [])
        self.assertTrue(any("Add a verified reference above" in item.value for item in at.info))

        # About page button returns to the Writing desk.
        at.button(key="nav_home").click().run()
        self.assertEqual(at.title[0].value, "About TurnitInk")
        button(at, "Open the writing studio").click().run()
        self.assertEqual(at.session_state["page"], "remover")

    def test_word_defaults_to_rewrite_and_careful_warns_when_light(self):
        at = AppTest.from_file("app.py", default_timeout=90).run()
        self.assertFalse(at.exception)
        next(item for item in at.toggle if item.label == "Repeatable edits").set_value(True).run()
        document = Document()
        document.add_paragraph(
            "The library trial reduced waiting times for students. The team reviewed the report."
        )
        source = io.BytesIO()
        document.save(source)
        uploader = next(item for item in at.get("file_uploader")
                        if item.label == "Choose documents or ZIP archives")
        uploader.upload(
            "trial.docx", source.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ).run()

        mode = next(item for item in at.radio if item.label == "Word editing mode")
        self.assertEqual(mode.value, "Standard rewrite")
        self.assertTrue(any("Standard rewrite applies your writing style" in item.value
                            for item in at.caption))

        # The light pass leaves this draft unchanged and says so clearly.
        mode.set_value("Careful copyedit").run()
        self.assertTrue(any("light proofing pass" in item.value for item in at.caption))
        button(at, "Revise document").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("No edits were applied" in item.value for item in at.info))
        self.assertTrue(any("Careful copyedit is a light proofing pass and changed very little"
                            in item.value for item in at.warning))

        # Switching to the default mode reprocesses the same upload with the full engine.
        next(item for item in at.radio
             if item.label == "Word editing mode").set_value("Standard rewrite").run()
        self.assertTrue(any("Standard rewrite applies your writing style" in item.value
                            for item in at.caption))
        button(at, "Revise document").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Document humanized successfully!" in item.value for item in at.success))
        self.assertTrue(any("not a way to disguise AI-written work" in item.value
                            for item in at.caption))
        batch = at.session_state["doc_batch"]
        with zipfile.ZipFile(io.BytesIO(batch[2])) as archive:
            revised = Document(io.BytesIO(archive.read(batch[3][0].output_name)))
        self.assertEqual(
            revised.paragraphs[0].text,
            "The library trial lowered waiting times for students. The team reviewed the report.",
        )
        download(at, "Download Humanized Word Document (.docx)")


if __name__ == "__main__":
    unittest.main()
