"""Writes a small, real Word document (.docx) from Markdown-ish text, with nothing but the standard library.

Understands what notes need: # / ## / ### headings, - or * bullets, 1. numbered lines, **bold**, and
plain paragraphs. Word, LibreOffice and Google Docs open the result as a normal document.
"""
from __future__ import annotations

import re
import zipfile
from xml.sax.saxutils import escape

_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""
_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""
_DOC_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""
_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def _style(sid, name, size, bold=False, color="1F1F1F", before=0, after=120, based="Normal", italic=False):
    return (f'<w:style w:type="paragraph" w:styleId="{sid}"><w:name w:val="{name}"/><w:basedOn w:val="{based}"/>'
            f'<w:next w:val="Normal"/><w:qFormat/><w:pPr><w:spacing w:before="{before}" w:after="{after}"/></w:pPr>'
            f'<w:rPr>{"<w:b/>" if bold else ""}{"<w:i/>" if italic else ""}<w:color w:val="{color}"/>'
            f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr></w:style>')


_STYLES = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {_W}>'
           '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
           '<w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr></w:rPrDefault>'
           '<w:pPrDefault><w:pPr><w:spacing w:after="100" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
           '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
           + _style("Title", "Title", 44, True, "C8553B", 0, 200)
           + _style("Subtitle", "Subtitle", 22, False, "7A6F69", 0, 240, italic=True)
           + _style("Heading1", "heading 1", 30, True, "C8553B", 280, 120)
           + _style("Heading2", "heading 2", 26, True, "2F2F2F", 220, 100)
           + _style("Heading3", "heading 3", 23, True, "4A4A4A", 180, 80)
           + _style("Transcript", "Transcript", 19, False, "5A5A5A", 0, 40)
           + '</w:styles>')


def _runs(text: str) -> str:
    out = []
    for i, part in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if not part:
            continue
        bold = "<w:rPr><w:b/></w:rPr>" if i % 2 else ""
        out.append(f'<w:r>{bold}<w:t xml:space="preserve">{escape(part)}</w:t></w:r>')
    return "".join(out) or '<w:r><w:t></w:t></w:r>'


def _para(text: str, style: str = "", indent: int = 0) -> str:
    ppr = ""
    if style or indent:
        ppr = "<w:pPr>" + (f'<w:pStyle w:val="{style}"/>' if style else "") + \
              (f'<w:ind w:left="{indent}" w:hanging="260"/>' if indent else "") + "</w:pPr>"
    return f"<w:p>{ppr}{_runs(text)}</w:p>"


def markdown_paragraphs(md: str) -> list[str]:
    paras = []
    for raw in (md or "").splitlines():
        line = raw.rstrip()
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", s)
        if m:
            paras.append(_para(m.group(2), f"Heading{len(m.group(1))}"))
            continue
        m = re.match(r"^[-*•]\s+(.*)$", s)
        if m:
            depth = (len(line) - len(line.lstrip())) // 2
            paras.append(_para("• " + m.group(1), indent=360 + 360 * min(depth, 3)))
            continue
        m = re.match(r"^(\d+)[.)]\s+(.*)$", s)
        if m:
            paras.append(_para(f"{m.group(1)}. {m.group(2)}", indent=360))
            continue
        paras.append(_para(s))
    return paras


def write(path: str, title: str, subtitle: str, markdown: str, appendix_title: str = "", appendix_lines=()):
    body = [_para(title, "Title")]
    if subtitle:
        body.append(_para(subtitle, "Subtitle"))
    md = markdown or ""
    first = md.strip().splitlines()[0] if md.strip() else ""
    if first.lstrip("# ").strip().lower() == (title or "").strip().lower():     # the notes repeat the title
        md = "\n".join(md.strip().splitlines()[1:])
    body += markdown_paragraphs(md)
    if appendix_lines:
        body.append(_para(appendix_title or "Appendix", "Heading1"))
        body += [_para(line, "Transcript") for line in appendix_lines]
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {_W}><w:body>' + "".join(body)
           + '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1300" w:right="1300" w:bottom="1300" '
             'w:left="1300" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CONTENT_TYPES)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("word/_rels/document.xml.rels", _DOC_RELS)
        z.writestr("word/document.xml", doc)
        z.writestr("word/styles.xml", _STYLES)
    return path
