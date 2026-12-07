"""Standalone test for docproc: mixed batch + zip + all formats."""
import io
import zipfile

import docproc
from humanizer import humanize

FLAGS = {k: True for k in [
    "Phrase Rewriting", "Contractions Swapping", "Synonym Swapping",
    "Determiner Swapping", "Sentence Fusion", "Clause & Word Reorder",
    "Transition Injection", "N-Gram Chain Breaking", "Discourse Rotation",
    "Relative-Clause Trim",
]}


def hz(t):
    return humanize(t, 75, FLAGS, [], "conversational")


def test_word_document_coverage():
    from types import SimpleNamespace

    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    document = Document()
    document.sections[0].header.paragraphs[0].text = "Editors utilize the header."
    document.sections[0].footer.paragraphs[0].text = "Readers utilize the footer."
    paragraph = document.add_paragraph("We ")
    paragraph.add_run("utilize our tools").bold = True
    paragraph.add_run(" here.")
    document.add_page_break()
    outer = document.add_table(1, 1).cell(0, 0)
    inner = outer.add_table(1, 1).cell(0, 0)
    inner.text = "We utilize the nested table."
    document.add_page_break()
    document.add_paragraph("We utilize the final page.")
    document.add_paragraph("We utilize repeated text. " * 160)
    field_paragraph = document.add_paragraph("We utilize field values. ")
    for kind in ("begin", "separate"):
        field = OxmlElement("w:fldChar")
        field.set(qn("w:fldCharType"), kind)
        field_paragraph.add_run()._r.append(field)
    field_paragraph.add_run("We utilize the field result.")
    field = OxmlElement("w:fldChar")
    field.set(qn("w:fldCharType"), "end")
    field_paragraph.add_run()._r.append(field)

    upload = io.BytesIO()
    document.save(upload)
    progress = []
    reviewed = []

    def rewrite(text):
        reviewed.append(text)
        revised = text.replace("utilize", "use")
        return revised, SimpleNamespace(changes=[text] if revised != text else [])

    _, [result], _ = docproc.process_files(
        [("example.docx", upload.getvalue())], rewrite, progress=lambda *event: progress.append(event)
    )
    revised = Document(io.BytesIO(result.data))
    assert revised.paragraphs[0].runs[1].text == "use our tools"
    assert revised.paragraphs[0].runs[1].bold
    assert len(revised.element.xpath('.//w:br[@w:type="page"]')) == 2
    assert revised.tables[0].cell(0, 0).tables[0].cell(0, 0).text == "We use the nested table."
    assert revised.paragraphs[3].text == "We use the final page."
    assert revised.paragraphs[4].text.count("We use repeated text.") == 160
    assert revised.paragraphs[5].text == "We use field values. We utilize the field result."
    assert revised.sections[0].header.paragraphs[0].text == "Editors use the header."
    assert revised.sections[0].footer.paragraphs[0].text == "Readers use the footer."
    assert max(len(chunk.split()) for chunk in reviewed) <= 300
    assert result.coverage["Headers"].revised == result.coverage["Footers"].revised == 1
    assert sum(area.chunks for area in result.coverage.values()) == len(reviewed)
    assert progress[-1][-1].endswith(f"{len(reviewed)}/{len(reviewed)}")


def test_careful_word_copyedit():
    from docx import Document

    from humanizer import copyedit_manuscript

    doc = Document()
    doc.add_heading("Agricultural Extension in Owo, Nigeria", 1)
    doc.add_paragraph(
        "Prior to the trial, farmers did not utilize the equipment on a daily basis. "
        "Adoption may increase by 14.2% (Adeyemi et al., 2024), "
        "but the difference was not significant (p = 0.31)."
    )
    doc.add_paragraph(
        'An interviewee said, “We utilize this method. We utilize it on a daily basis.” '
        "Pump operators utilize the equipment. We studied Prior To harvest as a label."
    )
    doc.add_heading("6. References", 1)
    doc.add_paragraph("Adeyemi, A. (2024). Adoption on a daily basis.")
    doc.add_heading("Appendix A: Field notes", 1)
    doc.add_paragraph("The team worked on a weekly basis.")
    source = io.BytesIO()
    doc.save(source)

    def standard_rewrite(_):
        raise AssertionError("Careful Word mode should not call the standard engine")

    _, [result], _ = docproc.process_files(
        [("manuscript.docx", source.getvalue())],
        standard_rewrite,
        word_copyedit=lambda text: copyedit_manuscript(text, ["Pump operators utilize"]),
    )
    revised = Document(io.BytesIO(result.data))
    text = revised.paragraphs[1].text
    assert "Before the trial, farmers did not use the equipment daily." in text
    assert "may increase by 14.2% (Adeyemi et al., 2024)" in text
    assert "was not significant (p = 0.31)" in text
    assert revised.paragraphs[2].text == doc.paragraphs[2].text
    assert revised.paragraphs[4].text == doc.paragraphs[4].text
    assert revised.paragraphs[6].text == "The team worked weekly."
    assert result.output_name == "manuscript_humanized.docx"


def test_structured_workspace():
    from types import SimpleNamespace

    def rewrite(text):
        revised = text.replace("utilize", "use")
        return revised, SimpleNamespace(changes=[text] if revised != text else [])

    python_source = (
        b'url = "https://example.org/# we utilize these tools"\r\n'
        b'# fmt: off do not change this directive\r\n'
        b'# Please utilize these tools here\r\n'
    )
    javascript = (
        b'const s = "https://example.org/ we utilize this string";\n'
        b'// Please utilize these tools here\n'
    )
    markdown = (
        b'---\r\ntitle: Please utilize these tools here\r\n---\r\n'
        b'Please utilize these tools here\r\n\r\n'
        b'```python\r\n# Please utilize these tools here\r\n```\r\n'
        b'[Please utilize these tools](assets/help.txt)\r\n'
    )
    latex = (
        b'\\begin{document}\nPlease utilize these tools here \\cite{source}.\n'
        b'\\begin{equation}x = 3\\end{equation}\n\\end{document}\n'
    )
    archive_input = io.BytesIO()
    with zipfile.ZipFile(archive_input, "w") as archive:
        archive.writestr("docs/guide.md", markdown)
        archive.writestr("docs/assets/help.txt", b"An unchanged plain text file.")
        archive.writestr("docs/empty/", b"")
        archive.writestr("scripts/start.py", python_source)
    result, _, _ = docproc.process_files(
        [("project.zip", archive_input.getvalue()), ("main.js", javascript),
         ("paper.tex", latex), ("invalid.zip", b"not an archive")], rewrite,
    )
    with zipfile.ZipFile(io.BytesIO(result)) as archive:
        assert archive.read("project.zip/docs/guide.md") == markdown.replace(
            b"\r\nPlease utilize", b"\r\nPlease use", 1
        )
        assert archive.read("project.zip/docs/assets/help.txt") == b"An unchanged plain text file."
        assert archive.getinfo("project.zip/docs/empty/").is_dir()
        assert archive.read("project.zip/scripts/start.py") == python_source.replace(
            b"# Please utilize", b"# Please use"
        )
        assert archive.read("main_humanized.js") == javascript.replace(b"// Please utilize", b"// Please use")
        assert archive.read("paper_humanized.tex") == latex.replace(b"Please utilize", b"Please use")
        assert archive.read("invalid.zip") == b"not an archive"


def build_files():
    import docx
    import openpyxl

    doc = docx.Document()
    doc.add_heading("Test Doc", 0)
    doc.add_paragraph(
        "In todays fast-paced world, robust systems utilize cutting-edge tools. "
        "Furthermore, they facilitate numerous tasks.")
    word = io.BytesIO()
    doc.save(word)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = "Note"
    ws["B1"] = "=SUM(1,2)"
    ws["A2"] = ("It is important to note that these results demonstrate "
                "a plethora of benefits for modern teams.")
    workbook = io.BytesIO()
    wb.save(workbook)

    csv_bytes = (b'id,comment\n1,"It is important to note that numerous '
                 b'users utilize this feature daily"\n')
    tex_bytes = ("\\section{Intro}\nIn todays digital age, we delve into robust "
                 "methods that play a crucial role. $E=mc^2$ stays.\n"
                 "% utilize this comment stays too\n").encode()
    return word.getvalue(), workbook.getvalue(), csv_bytes, tex_bytes


def main():
    word, workbook, csv_bytes, tex_bytes = build_files()
    image = b"\x89PNG\r\n\x1a\nbinary payload"
    batch = io.BytesIO()
    with zipfile.ZipFile(batch, "w") as sample:
        sample.writestr("docs/sample.txt", "These teams utilize robust tools for their work.")
        sample.writestr("code/script.py", "# utilize this function to facilitate the process\n")
        sample.writestr("assets/img.png", image)
    uploads = [
        ("batch.zip", batch.getvalue()),
        ("t.docx", word),
        ("t.xlsx", workbook),
        ("notes.csv", csv_bytes),
        ("paper.tex", tex_bytes),
    ]
    zb, results, changes = docproc.process_files(uploads, hz)
    for r in results:
        print(r.name, "|", r.words, "|", r.status)
    print("changes:", changes)

    z = zipfile.ZipFile(io.BytesIO(zb))
    print("zip entries:", z.namelist())

    def entry(sub):
        return z.read([n for n in z.namelist() if sub in n][0])

    print("\nsample.txt ->", entry("sample").decode())
    print("\nscript.py ->", entry("script").decode())
    assert entry("img") == image, "png changed!"
    print("png untouched: True")

    import docx
    import openpyxl
    dd = docx.Document(io.BytesIO(entry(".docx")))
    print("\ndocx p2:", dd.paragraphs[1].text)
    w2 = openpyxl.load_workbook(io.BytesIO(entry(".xlsx")))
    print("xlsx B1 formula preserved:", w2.active["B1"].value)
    print("xlsx A2:", w2.active["A2"].value)
    print("\ncsv:", entry(".csv").decode())
    print("tex:", entry(".tex").decode())

    assert "utilize" not in entry("script").decode()
    assert "$E=mc^2$" in entry(".tex").decode()
    assert "\\section{Intro}" in entry(".tex").decode()
    assert w2.active["B1"].value == "=SUM(1,2)"
    print("\nALL ASSERTIONS PASSED")


if __name__ == "__main__":
    test_word_document_coverage()
    test_careful_word_copyedit()
    test_structured_workspace()
    main()
