# Chinese formal documents with python-docx (公文 / 标书 / 报告)

Verified recipe for A4 Chinese documents where the result must look like
a typeset bid or report, not a default python-docx dump. All snippets
are runnable as-is; they were exercised end-to-end on a 78-page bid
document that opened cleanly in Word and LibreOffice.

## 1. Page and font setup

```python
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)   # A4
sec.top_margin = sec.bottom_margin = Cm(2.54)
sec.left_margin = sec.right_margin = Cm(2.6)           # usable width 15.8cm
sec.header_distance = sec.footer_distance = Cm(1.5)

st = doc.styles['Normal']
st.font.name = 'Times New Roman'
st.font.size = Pt(12)                                   # 小四
st.element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
st.paragraph_format.line_spacing = 1.5
```

Set the CJK face per run, not only on the style — runs added later do not
inherit a face you only wrote into `rFonts` by hand:

```python
def style_run(run, name='宋体', size=12, bold=False, color=None):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = 'Times New Roman'
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts'); rPr.insert(0, rFonts)
    rFonts.set(qn('w:ascii'), 'Times New Roman')
    rFonts.set(qn('w:hAnsi'), 'Times New Roman')
    rFonts.set(qn('w:eastAsia'), name)
    if color:
        run.font.color.rgb = RGBColor(*color)
```

Also rewrite the `Heading 1/2/3` styles: the built-in ones are blue
Calibri Light, and a TOC built from them inherits that look. Set
`font.color.rgb = RGBColor(0,0,0)`, 黑体 `eastAsia`, 15/13/12 pt,
`keep_with_next = True`, `first_line_indent = 0`.

首行缩进: `par.paragraph_format.first_line_indent = Pt(size * 2)` —
24 pt for 12 pt body. Prefer this over hand-appending `w:ind`, which can
land in the wrong pPr order.

## 2. Tables: fixed grid or nothing works

`cell.width = Cm(x)` writes `w:tcW` only. `w:tblGrid` keeps the equal
default widths, and both Word and LibreOffice lay out from the grid —
the table renders with a 1-character-wide text column, cells stack half a
page tall, and per-cell padding makes it look like a broken table. Always
write the grid, the fixed layout flag and the total width:

```python
TWP = 567  # twips per cm

def fix_grid(table, widths_cm):
    tbl = table._tbl
    tblPr = tbl.tblPr
    tblW = tblPr.find(qn('w:tblW'))
    if tblW is None:
        tblW = OxmlElement('w:tblW'); tblPr.append(tblW)
    tblW.set(qn('w:type'), 'dxa')
    tblW.set(qn('w:w'), str(int(sum(widths_cm) * TWP)))
    layout = OxmlElement('w:tblLayout'); layout.set(qn('w:type'), 'fixed')
    tblPr.append(layout)
    grid = tbl.find(qn('w:tblGrid'))
    for gc in list(grid):
        grid.remove(gc)
    for w in widths_cm:
        gc = OxmlElement('w:gridCol'); gc.set(qn('w:w'), str(int(w * TWP)))
        grid.append(gc)
```

Row-level flags that must be added by hand:

```python
def cant_split(row):          # keep a row on one page
    e = OxmlElement('w:cantSplit'); e.set(qn('w:val'), 'true')
    row._tr.get_or_add_trPr().append(e)

def repeat_header(row):       # re-draw header on every page
    e = OxmlElement('w:tblHeader'); e.set(qn('w:val'), 'true')
    row._tr.get_or_add_trPr().append(e)
```

Other table conventions that read as "typeset": header shading
`_shade(cell, 'DCE6F1')` via `w:shd`, header text 黑体 bold, cell text
8–9 pt, `w:vAlign center`, `space_before/after = Pt(2)`,
`line_spacing = 1.0`, table caption in 黑体 10.5 above the table with
`keep_with_next`.

Keep total width ≤ usable page width (15.7 cm for the margins above).
Scale silently rather than overflowing:

```python
if sum(widths) > 15.7:
    k = 15.7 / sum(widths)
    widths = [round(w * k, 2) for w in widths]
```

A 2-character header like 序号 wraps to two lines in a 0.9 cm column —
enforce a floor (1.2 cm) for the first column and take the difference
from the widest column.

A header that must break at a chosen word needs a real break:
`run.text = '质量保障措施\n及服务内容'` keeps the `\n` as a literal
character, and Word/LibreOffice then wrap on their own terms ("…及服 /
务内容"). Split the text on `\n` and call `run.add_break()` between the
pieces — the same helper makes multi-line cell bodies possible.

## 3. A TOC that is correct before Word ever opens

A bare `TOC` field shows placeholder text until the reader presses F9.
For a document handed to someone else, put real entries *inside* the
field result: `begin` + `instrText` + `separate` in the first paragraph,
one paragraph per entry, `end` in the last.

```python
def toc_field(doc, entries):   # entries: [(level, text, page_number), ...]
    first = True
    for lvl, text, page in entries:
        par = doc.add_paragraph()
        pf = par.paragraph_format
        pf.line_spacing = Pt(15)          # exact spacing keeps height stable
        pf.left_indent = Cm(0 if lvl == 1 else 1.0)
        pf.tab_stops.add_tab_stop(Cm(15.7), WD_TAB_ALIGNMENT.RIGHT,
                                  WD_TAB_LEADER.DOTS)
        if first:
            for kind, instr in (('begin', None), (None, 'TOC \\o "1-2" \\h \\z \\u'),
                                ('separate', None)):
                r = par.add_run(); el = OxmlElement('w:fldChar') if kind else OxmlElement('w:instrText')
                if kind:
                    el.set(qn('w:fldCharType'), kind)
                else:
                    el.set(qn('xml:space'), 'preserve'); el.text = instr
                r._r.append(el)
            first = False
        style_run(par.add_run(text if text else ''), '黑体' if lvl == 1 else '宋体', 10.5, lvl == 1)
        style_run(par.add_run('\t' + str(page)), '宋体', 10.5, lvl == 1)
    r = doc.paragraphs[-1].add_run()
    e = OxmlElement('w:fldChar'); e.set(qn('w:fldCharType'), 'end'); r._r.append(e)
```

The page numbers need a two-pass build, because the TOC occupies pages
whose count depends on the entry list:

1. Build once with every page number as `0` (line count identical to the
   final TOC, so pagination does not shift between passes).
2. `soffice --headless --convert-to pdf --outdir pdf out.docx`, then for
   each heading search pages in order with pymupdf and record
   `index + 1`. Strip all whitespace from both sides first — the PDF
   renderer injects spaces around Latin/digits
   (`re.sub(r'\s+', '', page.get_text())`) and headings wrap across lines.
   Advance a cursor so a repeated heading text maps to the next page.
3. Rebuild with the real numbers and convert again; assert zero drift.
   With identical TOC line count the second pass matches on the first
   try. Ship the file from the second pass.

Finding where the body starts is the step that silently ruins the whole
pass: the TOC page itself contains every heading string, so a search
starting at page 1 maps every entry to the TOC page and the TOC comes out
uniformly wrong. Anchor on a sentence that appears only in the first body
paragraph — never on heading text, and never on page length:

```python
start = next(i for i, t in enumerate(pages)
             if '正文第一段独有的一句话' in t)
```

Keep that condition to the marker alone. Adding a second clause
(`and '1.1' not in t.split(marker)[0][-200:]`) skips the real body page
because the heading sits just before the marker, and the map silently
falls back to page 1.

Define `TOC 1` / `TOC 2` paragraph styles with the intended look (黑体
bold / 宋体, black, exact 18 pt leading, right tab stop with dot leader)
and give the generated entries those styles. A field result carries run
formatting, but the moment a reader presses F9 Word rebuilds the entries
from the TOC styles; undefined ones fall back to Word's default and the
TOC visibly degrades.

Check which faces the PDF actually embedded (`page.get_fonts()`). If the
CJK face came out as a substitute (Arial Unicode MS, SIL-*, Noto), the
file was rendered without 宋体/黑体 and Word will repaginate slightly
differently, so the pre-computed numbers can drift. Do not fight the
substitution — full-width CJK metrics keep the line count close — but say
in the handover that the numbers were computed against the render and
offer to rebuild after any edit.

Rendering caveat: LibreOffice prints the page-number field as the PDF
page index, so PDF page == printed page only because the cover carries
number 1. If the front matter is numbered separately, offset by the
known delta before writing numbers into the TOC.

## 3b. 填写线与签字栏

Never build fill-in lines out of repeated characters. Fullwidth `＿`
renders as separated dashes in both Word and LibreOffice, and ASCII
underscores come out a different length for every label, so a signature
block looks ragged and untypeset.

Use a right tab stop at the usable width and underline the tab run:

```python
p = doc.add_paragraph()
p.paragraph_format.tab_stops.add_tab_stop(Cm(15.7), WD_TAB_ALIGNMENT.RIGHT)
style_run(p.add_run('投标单位（全称、加盖公章）：'), '宋体', 12)
r = p.add_run('\t'); style_run(r, '宋体', 12); r.font.underline = True
```

Every line then ends flush at the right margin. Inside a table cell the
tab trick is unreliable — draw the line with a `w:tcBorders` bottom edge
set to `single` on that cell instead, and leave the value empty.

## 3c. Chapter page breaks

Give every top-level heading `paragraph_format.page_break_before = True`;
never call `doc.add_page_break()` between sections.

`add_page_break()` inserts its own paragraph. When the preceding section
ends near the bottom of a page that paragraph lands on the next page and
you get a completely blank page which survives rebuilds and reads as a
renderer bug. The paragraph property produces the same break with no
extra content:

```python
p = add_h(doc, '二、特殊服务', 1)
p.paragraph_format.page_break_before = True
```

## 4. Landscape pages for drawings, then back

```python
from docx.enum.section import WD_SECTION, WD_ORIENT
sec_l = doc.add_section(WD_SECTION.NEW_PAGE)
sec_l.orientation = WD_ORIENT.LANDSCAPE
sec_l.page_width, sec_l.page_height = Cm(29.7), Cm(21.0)
sec_l.left_margin = sec_l.right_margin = Cm(2.0)
sec_l.top_margin = sec_l.bottom_margin = Cm(2.0)
sec_l.different_first_page_header_footer = False   # else no header on p.1
```

Size an image by the page, not by a fixed width: `width_cm = min(usable_width,
usable_height * w / h)` with `usable_height ≈ 15.0` for the landscape
page above — a caption plus a 15 cm-tall image still fits, a 15 cm-wide
one wastes half the sheet. Do not put an intro paragraph above the first
image in a new section: heading + paragraph + caption + image usually
exceeds the page and the image is pushed onto a page of its own, leaving
an orphan caption. Put the explanatory sentence at the end of the
preceding portrait section instead.

Restore portrait for a signature page with another `add_section`, setting
`orientation`, `page_width/page_height` and margins again, plus
`different_first_page_header_footer = False`.

## 5. QA loop: never trust the first render

```python
import pymupdf
d = pymupdf.open('pdf/out.pdf')
for i in range(d.page_count):
    t = [x for x in d[i].get_text().split('\n') if x.strip()]
    print(i + 1, len(''.join(t)), t[:2])          # find near-empty / broken pages
d[66].get_pixmap(dpi=110).save('p67.png')         # then look at the pixels
```

Read the per-page character counts: a page with a few hundred characters
sandwiched between full pages is either a table that pushed content over
a page break or an orphaned caption. Render the suspicious pages and look
at them. Checks that caught real defects in this recipe's first draft:
column widths, a table row split across pages, a lone signature date on
its own page, a caption separated from its image, and a header missing on
the first page of a new section.

Two counts mean something specific. A page whose count is in the tens is
not a short page but a blank one — that is the `add_page_break` defect in
§3c. A table that splits leaving its repeated header plus a single row at
the bottom of a page reads as broken: shorten the cell text so at least
two rows fit, or move the whole table to a fresh page with
`page_break_before` on its caption and accept the gap at the previous
page foot.

Wrap the whole build in `build(pages_json)` + `paginate.py` scripts and
make the driver abort on non-zero exit — a build that raises mid-way
leaves the previous `out.docx` in place and a naive pipeline will happily
ship the stale file.
