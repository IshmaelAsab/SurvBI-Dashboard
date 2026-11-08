"""Shared styling helpers for the solution's Word documents (red/grey corporate theme)."""
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Cm

RED = "E60000"
DARK = "4A4D4E"
INK = "25282B"
LIGHT = "F2F2F2"
MID = "BEBEBE"
TINT = "FCE6E6"
FONT = "Arial"


def rgb(hex_):
    return RGBColor.from_string(hex_)


def new_document():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    for side in ("left_margin", "right_margin"):
        setattr(sec, side, Cm(2.0))
    sec.top_margin, sec.bottom_margin = Cm(2.2), Cm(2.0)

    st = doc.styles
    normal = st["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10)
    normal.font.color.rgb = rgb(INK)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15

    specs = {
        "Title": (28, RED, True, 0, 6),
        "Heading 1": (18, RED, True, 18, 8),
        "Heading 2": (13, DARK, True, 12, 4),
        "Heading 3": (11, INK, True, 8, 3),
    }
    for name, (size, color, bold, before, after) in specs.items():
        s = st[name]
        s.font.name = FONT
        s.font.size = Pt(size)
        s.font.bold = bold
        s.font.color.rgb = rgb(color)
        s.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        rfonts = s.element.rPr.rFonts
        rfonts.set(qn("w:ascii"), FONT)
        rfonts.set(qn("w:hAnsi"), FONT)
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            if rfonts.get(qn(a)) is not None:
                del rfonts.attrib[qn(a)]
        s.paragraph_format.space_before = Pt(before)
        s.paragraph_format.space_after = Pt(after)
        s.paragraph_format.keep_with_next = True
    for name in ("List Bullet", "List Number"):
        s = st[name]
        s.font.name = FONT
        s.font.size = Pt(10)
        s.paragraph_format.space_after = Pt(3)
    return doc


def para(doc, text="", bold=False, italic=False, color=None, size=None, align=None, after=None):
    p = doc.add_paragraph()
    if text:
        add_runs(p, text, bold=bold, italic=italic, color=color, size=size)
    if align:
        p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def add_runs(p, text, bold=False, italic=False, color=None, size=None):
    """Supports **bold** inline markup."""
    parts = text.split("**")
    for i, part in enumerate(parts):
        if not part:
            continue
        r = p.add_run(part)
        r.bold = bold or (i % 2 == 1)
        r.italic = italic
        if color:
            r.font.color.rgb = rgb(color)
        if size:
            r.font.size = Pt(size)
    return p


def bullets(doc, items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        add_runs(p, it)


def h(doc, text, level=1):
    return doc.add_heading(text, level=level)


def shade(cell, hex_):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_)
    tcPr.append(shd)


def cell_margins(table, top=50, bottom=50, left=80, right=80):
    tblPr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for k, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        e = OxmlElement(f"w:{k}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    tblPr.append(mar)


def borders(table, color=MID, size=4):
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), str(size))
        e.set(qn("w:color"), color)
        b.append(e)
    tblPr.append(b)


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    e = OxmlElement("w:tblHeader")
    e.set(qn("w:val"), "true")
    trPr.append(e)


def table(doc, header, rows, widths_cm, font_size=8.5, header_fill=RED, zebra=True, bold_first_col=False):
    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    borders(t)
    cell_margins(t)
    hdr = t.rows[0]
    repeat_header(hdr)
    for i, txt in enumerate(header):
        c = hdr.cells[i]
        c.width = Cm(widths_cm[i])
        shade(c, header_fill)
        p = c.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(txt)
        r.bold = True
        r.font.size = Pt(font_size)
        r.font.color.rgb = rgb("FFFFFF")
    for ri, row in enumerate(rows):
        cells = t.add_row().cells
        for i, txt in enumerate(row):
            c = cells[i]
            c.width = Cm(widths_cm[i])
            if zebra and ri % 2 == 1:
                shade(c, LIGHT)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            add_runs(p, str(txt), size=font_size, bold=(bold_first_col and i == 0))
    fix_widths(t, widths_cm)
    for row in t.rows:
        trPr = row._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit")
        cs.set(qn("w:val"), "true")
        trPr.append(cs)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def fix_widths(t, widths_cm):
    """Fixed layout + grid widths so Word and LibreOffice both honour column widths."""
    tblPr = t._tbl.tblPr
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    tblPr.append(lay)
    tw = tblPr.find(qn("w:tblW"))
    if tw is None:
        tw = OxmlElement("w:tblW")
        tblPr.append(tw)
    tw.set(qn("w:w"), str(int(sum(widths_cm) * 567)))
    tw.set(qn("w:type"), "dxa")
    for i, gc in enumerate(t._tbl.tblGrid.findall(qn("w:gridCol"))):
        gc.set(qn("w:w"), str(int(widths_cm[i] * 567)))
    for row in t.rows:
        for i, c in enumerate(row.cells):
            c.width = Cm(widths_cm[i])


def callout(doc, title, text, fill=TINT, bar=RED):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.rows[0].cells[0]
    c.width = Cm(17)
    shade(c, fill)
    tcPr = c._tc.get_or_add_tcPr()
    tb = OxmlElement("w:tcBorders")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "36")
    left.set(qn("w:color"), bar)
    tb.append(left)
    tcPr.append(tb)
    cell_margins(t, 100, 100, 160, 160)
    p = c.paragraphs[0]
    add_runs(p, title, bold=True, color=bar, size=10)
    p.paragraph_format.space_after = Pt(2)
    items = text if isinstance(text, list) else [text]
    for it in items:
        q = c.add_paragraph()
        q.paragraph_format.space_after = Pt(2)
        add_runs(q, it, size=9.5)
        q.paragraph_format.keep_with_next = True
    p.paragraph_format.keep_with_next = True
    cs = OxmlElement("w:cantSplit")
    cs.set(qn("w:val"), "true")
    t.rows[0]._tr.get_or_add_trPr().append(cs)
    fix_widths(t, [17])
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def _field(run, instr):
    f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr
    f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "separate")
    t = OxmlElement("w:t"); t.text = "Right-click and choose Update Field to build the table of contents."
    f3 = OxmlElement("w:fldChar"); f3.set(qn("w:fldCharType"), "end")
    for e in (f1, it, f2, t, f3):
        run._r.append(e)


def toc(doc):
    # ask Word to refresh fields (TOC, page numbers) when the file is opened
    settings = doc.settings.element
    uf = OxmlElement("w:updateFields")
    uf.set(qn("w:val"), "true")
    settings.append(uf)
    p = doc.add_paragraph()
    _field(p.add_run(), 'TOC \\o "1-2" \\h \\z \\u')


def header_footer(doc, left_text, right_text):
    sec = doc.sections[0]
    sec.different_first_page_header_footer = True
    hp = sec.header.paragraphs[0]
    hp.text = ""
    add_runs(hp, left_text, color=DARK, size=8)
    hp.add_run("\t\t")
    add_runs(hp, right_text, color=RED, size=8, bold=True)
    pPr = hp._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    b.set(qn("w:val"), "single"); b.set(qn("w:sz"), "8"); b.set(qn("w:color"), RED)
    bdr.append(b); pPr.append(bdr)

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = fp.add_run("Page ")
    r.font.size = Pt(8); r.font.color.rgb = rgb(DARK)
    r2 = fp.add_run()
    r2.font.size = Pt(8)
    a = OxmlElement("w:fldChar"); a.set(qn("w:fldCharType"), "begin")
    b2 = OxmlElement("w:instrText"); b2.set(qn("xml:space"), "preserve"); b2.text = "PAGE"
    c = OxmlElement("w:fldChar"); c.set(qn("w:fldCharType"), "end")
    for e in (a, b2, c):
        r2._r.append(e)


def cover_band(doc, title, subtitle, meta_rows):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.rows[0].cells[0]
    c.width = Cm(17)
    shade(c, RED)
    cell_margins(t, 500, 500, 400, 400)
    p = c.paragraphs[0]
    add_runs(p, title, bold=True, color="FFFFFF", size=26)
    q = c.add_paragraph()
    add_runs(q, subtitle, color="FFFFFF", size=13)
    fix_widths(t, [17])
    for _ in range(2):
        para(doc, "")
    table(doc, ["Item", "Detail"], meta_rows, [5, 12], font_size=9.5, header_fill=DARK, bold_first_col=True)
