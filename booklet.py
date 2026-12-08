#!/usr/bin/env python3
"""
A6 booklet maker: turns a PDF (e.g. past papers) into A4 sheets that become
an A6 booklet once you cut and fold them.

How the paper works
-------------------
* Each A4 sheet is printed on both sides with 4 A6 pages per side (2 x 2).
* Cut the whole printed A4 stack in half across the middle -> two stacks of A5.
* Put the TOP-half stack on top of the BOTTOM-half stack.
* Fold the combined stack in half (printed cover facing out) -> A6 booklet.
* Staple on the fold (saddle stitch) if you like.

The page order ("numbering") is worked out for you so that the pages come out
1, 2, 3, ... when the booklet is read.

Printing: duplex, "flip on LONG edge", actual size / 100% (no "fit to page").

Usage
-----
    python booklet.py paper.pdf                 # -> paper_a6_booklet.pdf
    python booklet.py *.pdf                     # several files at once
    python booklet.py paper.pdf --manual-duplex # separate fronts/backs PDFs
    python booklet.py                           # opens the GUI (same as gui.py)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pypdf import PageObject, PdfWriter, Transformation
from pypdf.generic import DecodedStreamObject, NameObject

MM = 72 / 25.4  # points per millimetre
A4_W, A4_H = 210 * MM, 297 * MM  # portrait
SLOT_W, SLOT_H = A4_W / 2, A4_H / 2  # one A6 page: 105 x 148.5 mm


# --------------------------------------------------------------------------- #
# Imposition (the "numbering" part)
# --------------------------------------------------------------------------- #
def impose(num_pages: int) -> list[dict]:
    """
    Work out which original page goes in which spot of every A4 sheet.

    Returns one dict per A4 sheet:
        {"front": [[top_left, top_right], [bottom_left, bottom_right]],
         "back":  [[top_left, top_right], [bottom_left, bottom_right]]}
    Values are 0-based page indexes, or None for a blank page.
    """
    total = max(8, -(-num_pages // 8) * 8)  # pad to multiple of 8
    a5_sheets = total // 4  # each A5 sheet = 4 A6 pages
    half = a5_sheets // 2  # A4 sheets needed

    def page(i: int):
        return i if i < num_pages else None

    # Standard saddle-stitch order for A5 sheet i (0 = outermost sheet).
    def a5(i: int):
        front = [page(total - 1 - 2 * i), page(2 * i)]
        back = [page(2 * i + 1), page(total - 2 - 2 * i)]
        return front, back

    sheets = []
    for j in range(half):
        # Top half of A4 sheet j holds A5 sheet j, bottom half holds A5
        # sheet j + half. So after cutting, "top stack on bottom stack"
        # gives A5 sheets 0, 1, 2, ... in order.
        top_f, top_b = a5(j)
        bot_f, bot_b = a5(j + half)
        sheets.append({"front": [top_f, bot_f], "back": [top_b, bot_b]})
    return sheets


# --------------------------------------------------------------------------- #
# Drawing
# --------------------------------------------------------------------------- #
def _place(target: PageObject, src: PageObject, col: int, row: int, margin: float):
    """Scale src to fit A6 slot (col 0/1, row 0=top/1=bottom) and centre it."""
    box = src.mediabox
    sw, sh = float(box.width), float(box.height)
    avail_w, avail_h = SLOT_W - 2 * margin, SLOT_H - 2 * margin
    s = min(avail_w / sw, avail_h / sh)
    x0 = col * SLOT_W + margin + (avail_w - sw * s) / 2
    y0 = (1 - row) * SLOT_H + margin + (avail_h - sh * s) / 2
    t = (
        Transformation()
        .translate(-float(box.left), -float(box.bottom))
        .scale(s)
        .translate(x0, y0)
    )
    target.merge_transformed_page(src, t)


def _add_guides(target: PageObject, writer: PdfWriter):
    """Thin dashed cut line across the middle and small fold ticks."""
    mid_y, mid_x, t = A4_H / 2, A4_W / 2, 6 * MM
    ops = (
        f"q 0.6 G 0.3 w [3 3] 0 d 0 {mid_y:.2f} m {A4_W:.2f} {mid_y:.2f} l S "
        f"[] 0 d "
        f"{mid_x:.2f} 0 m {mid_x:.2f} {t:.2f} l S "
        f"{mid_x:.2f} {A4_H:.2f} m {mid_x:.2f} {A4_H - t:.2f} l S "
        f"{mid_x:.2f} {mid_y - t:.2f} m {mid_x:.2f} {mid_y + t:.2f} l S Q"
    )
    overlay = PageObject.create_blank_page(width=A4_W, height=A4_H)
    stream = DecodedStreamObject()
    stream.set_data(ops.encode())
    overlay[NameObject("/Contents")] = writer._add_object(stream)
    target.merge_page(overlay)


def build_side(writer, pages, layout, margin, guides):
    side = PageObject.create_blank_page(width=A4_W, height=A4_H)
    for row in range(2):
        for col in range(2):
            idx = layout[row][col]
            if idx is not None:
                _place(side, pages[idx], col, row, margin)
    if guides:
        _add_guides(side, writer)
    return side


# --------------------------------------------------------------------------- #
# Main conversion
# --------------------------------------------------------------------------- #
def make_booklet(src: Path, out_dir: Path | None = None, margin_mm: float = 3,
                 guides: bool = True, manual_duplex: bool = False,
                 log=print) -> list[Path]:
    source = PdfWriter(clone_from=str(src))
    pages = []
    for p in source.pages:
        p.transfer_rotation_to_content()  # handle rotated pages
        pages.append(p)
    if not pages:
        raise ValueError(f"{src} has no pages")

    sheets = impose(len(pages))
    margin = margin_mm * MM
    out_dir = out_dir or src.parent
    stem = src.stem + "_a6_booklet"

    if manual_duplex:
        fronts, backs = PdfWriter(), PdfWriter()
        for sh in sheets:
            fronts.add_page(build_side(fronts, pages, sh["front"], margin, guides))
            backs.add_page(build_side(backs, pages, sh["back"], margin, guides))
        outs = [out_dir / f"{stem}_1_fronts.pdf", out_dir / f"{stem}_2_backs.pdf"]
        for w, path in zip((fronts, backs), outs):
            with open(path, "wb") as f:
                w.write(f)
    else:
        writer = PdfWriter()
        for sh in sheets:
            writer.add_page(build_side(writer, pages, sh["front"], margin, guides))
            writer.add_page(build_side(writer, pages, sh["back"], margin, guides))
        outs = [out_dir / f"{stem}.pdf"]
        with open(outs[0], "wb") as f:
            writer.write(f)

    blanks = len(sheets) * 8 - len(pages)
    log(f"{src.name}: {len(pages)} pages -> {len(sheets)} A4 sheet(s)"
          f"{f', {blanks} blank page(s) added at the end' if blanks else ''}")
    for o in outs:
        log(f"   saved {o}")
    return outs


INSTRUCTIONS = """\
How to print & assemble:
  1. Print double-sided, 'flip on LONG edge', at 100% / actual size.
  2. Keep the printed sheets in order (sheet 1 on top, printed side 1 up).
  3. Cut the whole stack in half along the dashed line.
  4. Put the TOP-half stack on top of the BOTTOM-half stack.
  5. Fold the stack in half so the cover (page 1) is on the outside.
  6. Staple along the fold if you like. Done!"""


def main():
    if len(sys.argv) == 1:
        from gui import run
        return run()

    ap = argparse.ArgumentParser(description="Convert PDFs into printable A6 booklets "
                                             "(A4 cut in half, then folded).")
    ap.add_argument("pdfs", nargs="+", type=Path, help="input PDF file(s)")
    ap.add_argument("-o", "--out-dir", type=Path, help="output folder (default: next to input)")
    ap.add_argument("-m", "--margin", type=float, default=3, help="margin in mm around each page (default 3)")
    ap.add_argument("--no-guides", action="store_true", help="don't draw the cut line / fold marks")
    ap.add_argument("--manual-duplex", action="store_true",
                    help="write separate fronts/backs PDFs for printers without duplex")
    args = ap.parse_args()

    if args.out_dir:
        args.out_dir.mkdir(parents=True, exist_ok=True)
    for pdf in args.pdfs:
        make_booklet(pdf, args.out_dir, args.margin, not args.no_guides, args.manual_duplex)
    print()
    print(INSTRUCTIONS)
    if args.manual_duplex:
        print("\n  Manual duplex: print *_1_fronts.pdf, put the stack back in the tray\n"
              "  so the backs print on the other side of the SAME sheets (sheet 1\n"
              "  first, top edge the same way), then print *_2_backs.pdf.")


if __name__ == "__main__":
    main()
