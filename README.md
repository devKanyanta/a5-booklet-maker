# A6 Booklet Maker

Turns PDF past papers into A4 sheets that become an A6 booklet once you
**cut the A4 in half and fold the halves**. The page order is worked out for
you, so the booklet reads 1, 2, 3, ...

## Setup

```sh
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Use

```sh
.venv/bin/python booklet.py paper.pdf          # -> paper_a6_booklet.pdf
.venv/bin/python booklet.py papers/*.pdf -o booklets
.venv/bin/python booklet.py paper.pdf --manual-duplex   # no duplex printer
.venv/bin/python booklet.py                    # file picker window
```

Options: `-m/--margin` (mm, default 3), `--no-guides` (hide cut/fold marks).

## Print and assemble

1. Print double-sided, **flip on long edge**, at **100% / actual size**.
2. Keep the sheets in order: sheet 1 on top, side 1 facing up.
3. Cut the whole stack in half along the dashed line.
4. Put the **top-half** stack on top of the **bottom-half** stack.
5. Fold the stack in half with page 1 on the outside, then staple on the fold.

If the page count is not a multiple of 8, blank pages are added at the end.

## Windows app (.exe)

The window app is `gui.py`. To turn it into `A6BookletMaker.exe`:

- **On a Windows PC:** install Python from python.org (tick "Add to PATH"),
  then double-click `build_windows.bat`. The exe ends up in `dist\`.
- **Without Windows (GitHub):** push this folder to a GitHub repo, open
  *Actions → Build Windows exe → Run workflow*, and download the
  `A6BookletMaker` artifact when it finishes. Pushing a tag like `v1.0`
  also attaches the exe to a GitHub Release.

The exe is a single file: no Python needed on the computer that runs it.
Windows SmartScreen may warn the first time because the exe isn't signed:
click *More info → Run anyway*.
