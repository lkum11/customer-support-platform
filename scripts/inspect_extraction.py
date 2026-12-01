"""
Data inspection: what a PDF parser actually extracts from a messy manual.
Run:  python inspect_extraction.py
Needs: pip install pymupdf pdfplumber
Put coffee_machine_manual.pdf next to this file (or edit PDF_PATH).

Three demos:
  1. Plain text DESTROYS a table (columns interleave, row labels split)
  2. Table-aware extraction RECOVERS the same table cleanly
  3. Plain text BRAIDS two side-by-side procedures; coordinate sorting rebuilds order
"""

import pdfplumber
import pymupdf

PDF_PATH = "documents/coffee_machine_manual.pdf"
TABLE_PAGE = 15   # troubleshooting page (0-indexed PDF page)
STEP_PAGE = 5     # priming + using ground coffee (2 procedures on one sheet)


def hr(title):
    print("\n" + "#" * 70)
    print("#  " + title)
    print("#" * 70)


def demo1_plain_text_table():
    hr("DEMO 1  ->  PLAIN TEXT on a table  (BROKEN)")
    with pdfplumber.open(PDF_PATH) as pdf:
        print(pdf.pages[TABLE_PAGE].extract_text())
    print("\nNotice: 'My coffee is not' and 'hot enough' land on different lines,")
    print("cause + solution columns are crushed together, footer noise at the end.")


def demo2_table_aware():
    hr("DEMO 2  ->  TABLE-AWARE on the SAME table  (CLEAN)")
    doc = pymupdf.open(PDF_PATH)
    tables = doc[TABLE_PAGE].find_tables().tables
    print("tables found:", len(tables))
    for row in tables[0].extract():
        print([(c or "").replace("\n", " ").strip()[:40] for c in row])
    print("\nNotice: problem names whole, columns aligned, '' marks a row that")
    print("belongs to the problem above it. This is chunk-ready.")


def demo3_step_scramble_and_fix():
    hr("DEMO 3a  ->  PLAIN TEXT on a step page  (BROKEN)")
    with pdfplumber.open(PDF_PATH) as pdf:
        print(pdf.pages[STEP_PAGE].extract_text())
    print("\nNotice: two different procedures (Priming + Using Ground Coffee)")
    print("merged line-by-line; six steps' text braided into single lines.")

    hr("DEMO 3b  ->  COORDINATE SORT rebuilds step order  (FIXED)")
    doc = pymupdf.open(PDF_PATH)
    page = doc[STEP_PAGE]
    half = page.rect.width / 2
    # keep only the right half of the sheet = one procedure
    blocks = [b for b in page.get_text("blocks") if b[0] > half]
    # sort into rows (by y band) then columns (by x)
    blocks.sort(key=lambda b: (round(b[1] / 40), b[0]))
    for b in blocks:
        text = " ".join(b[4].split())
        if text:
            print("-", text[:75])
    print("\nNotice: title, intro, then step bodies in correct order.")
    print("Leftover noise (image labels, page numbers, number-header row) is")
    print("what the ~1 day 'shape router + noise strip' step cleans up.")


if __name__ == "__main__":
    demo1_plain_text_table()
    demo2_table_aware()
    demo3_step_scramble_and_fix()
    print("\nDone. Change TABLE_PAGE / STEP_PAGE at the top to inspect other pages.")
