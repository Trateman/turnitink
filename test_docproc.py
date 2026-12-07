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


def build_files(tmp):
    import docx
    import openpyxl

    doc = docx.Document()
    doc.add_heading("Test Doc", 0)
    doc.add_paragraph(
        "In todays fast-paced world, robust systems utilize cutting-edge tools. "
        "Furthermore, they facilitate numerous tasks.")
    doc.save(tmp + r"\t.docx")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = "Note"
    ws["B1"] = "=SUM(1,2)"
    ws["A2"] = ("It is important to note that these results demonstrate "
                "a plethora of benefits for modern teams.")
    wb.save(tmp + r"\t.xlsx")

    csv_bytes = (b'id,comment\n1,"It is important to note that numerous '
                 b'users utilize this feature daily"\n')
    tex_bytes = ("\\section{Intro}\nIn todays digital age, we delve into robust "
                 "methods that play a crucial role. $E=mc^2$ stays.\n"
                 "% utilize this comment stays too\n").encode()
    return csv_bytes, tex_bytes


def main():
    tmp = r"C:\Users\Trate_Man\AppData\Local\Temp\opencode"
    csv_bytes, tex_bytes = build_files(tmp)
    uploads = [
        ("batch.zip", open(tmp + r"\batch.zip", "rb").read()),
        ("t.docx", open(tmp + r"\t.docx", "rb").read()),
        ("t.xlsx", open(tmp + r"\t.xlsx", "rb").read()),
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
    assert entry("img") == open(tmp + r"\img.png", "rb").read(), "png changed!"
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
    main()
