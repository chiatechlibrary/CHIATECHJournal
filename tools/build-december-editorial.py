"""Prepare the controlled December issue proofs and Crossref deposit."""

import argparse
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import re
import xmlschema

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.table import Table
from docx.text.paragraph import Paragraph
from lxml import etree as E

ROOT = Path(__file__).resolve().parents[1]
JOURNAL = "CHIATECH JOURNAL"
PUBLISHER = "CHIA TECH SOLUTIONS AND RESOURCES LIMITED"
ISSUE = "Volume 1, Issue 3 (December 2026)"
CSS = """
@page { size: A4; margin: 18mm 18mm 20mm; }
* { box-sizing: border-box; }
body { background: #f1f4fb; color: #182948; margin: 0; font: 17px/1.62 Georgia, serif; }
main { max-width: 850px; background: white; padding: clamp(1rem, 5vw, 3rem); margin: 1.5rem auto; }
.masthead { display: flex; gap: .65em; align-items: center; border-bottom: 3px solid #203875; padding-bottom: .65em; }
.masthead img { width: 40px; height: 40px; object-fit: contain; }
.masthead strong { font: 800 1.2em Arial, sans-serif; }
.record { color: #354668; font: 600 .86em/1.55 Arial, sans-serif; }
h1 { font-size: clamp(1.8rem, 4vw, 2.75rem); line-height: 1.12; margin: .6em 0; }
h2 { font-size: 1.4em; margin: 1.25em 0 .35em; }
h3 { font-size: 1.1em; margin: 1em 0 .3em; }
p { margin: .5em 0; }
a { color: #18469c; overflow-wrap: anywhere; }
figure { margin: 1em 0; }
figure img { width: 100%; height: auto; display: block; }
figcaption, caption { text-align: left; font: 700 .86em/1.35 Arial, sans-serif; margin: .4em 0; }
.table-scroll { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font: .79em/1.35 Arial, sans-serif; }
th, td { border: 1px solid #a8b4cd; padding: .45em .55em; vertical-align: top; }
th { background: #e5edfa; text-align: left; }
tr:nth-child(even) td { background: #f3f6fb; }
footer { margin-top: 2em; border-top: 1px solid #a8b4cd; padding-top: .5em; }
@media print {
  body { background: white; font-size: 10.5pt; line-height: 1.38; }
  main { padding: 0; margin: 0; max-width: none; }
  h1 { font-size: 23pt; }
  h1, h2, h3, caption { break-after: avoid; }
  figure, tr { break-inside: avoid; }
  thead { display: table-header-group; }
  .table-scroll { overflow: visible; }
  p { orphans: 3; widows: 3; }
}
"""


def linked(text):
    chunks = re.split(r"(https?://[^\s<>]+)", text)
    return "".join(
        f'<a href="{escape(part.rstrip("."), quote=True)}">{escape(part.rstrip("."))}</a>'
        + escape(part[len(part.rstrip(".")):])
        if index % 2 else escape(part)
        for index, part in enumerate(chunks)
    )


def read_study(source, folder):
    doc = Document(source)
    title = next(p.text.strip() for p in doc.paragraphs if p.text.startswith("Awareness and Utilisation"))
    if any(doc.element.xpath(".//w:ins | .//w:del")):
        raise ValueError("Resolve tracked revisions in the source manuscript before composing proofs.")
    blocks, pending_caption, figure_caption, abstract = [], "", "", []
    section = "Abstract"
    figure_count = 0
    for child in doc.element.body:
        if child.tag == qn("w:tbl"):
            rows = [[cell.text.strip() for cell in row.cells] for row in Table(child, doc).rows]
            blocks.append(("table", (pending_caption, rows)))
            pending_caption = ""
            continue
        if child.tag != qn("w:p"):
            continue
        p = Paragraph(child, doc)
        text = "".join(node.text or "" for node in child.xpath(".//w:t")).strip()
        # The supplied artwork includes brand marks and one research chart.
        if not blocks and text != "Abstract":
            continue
        if child.xpath(".//a:blip"):
            for blip in child.xpath(".//a:blip"):
                part = doc.part.related_parts[blip.get(qn("r:embed"))]
                figure_count += 1
                figure = f"figure-{figure_count}{Path(str(part.partname)).suffix}"
                (folder / figure).write_bytes(part.blob)
                blocks.append(("figure", (figure, figure_caption)))
                figure_caption = ""
        if not text:
            continue
        if re.match(r"^Table \d+\.", text):
            pending_caption = text
        elif re.match(r"^Figure \d+\.", text):
            if blocks[-1][0] == "figure":
                blocks[-1] = ("figure", (blocks[-1][1][0], text))
            else:
                figure_caption = text
        elif text.startswith("Keywords. "):
            keywords = text.removeprefix("Keywords. ")
            blocks.append(("p", text))
        elif re.match(r"^\d+(?:\.\d+)?\.?\s+[A-Z]", text):
            section = text
            blocks.append(("h3" if re.match(r"^\d+\.\d+", text) else "h2", text))
        elif text == "Abstract":
            blocks.append(("h2", text))
        else:
            if section == "Abstract":
                abstract.append(text)
            blocks.append(("p", text))
    assert sum(kind == "table" for kind, _ in blocks) == 5, "Expected all five research tables"
    assert figure_count == 1, "Expected one research figure"
    assert not figure_caption and any(kind == "figure" and value[1] for kind, value in blocks), "Expected a paired chart and caption"
    return dict(id="e063", title=title, portfolio="Education / Home Economics",
                article_type="Original research", abstract=" ".join(abstract), keywords=keywords, blocks=blocks,
                authors=[dict(given="Hannah Wadak", family="Seyilnan",
                              affiliation="Department of Home Economics, College of Education, Gindiri, Plateau State, Nigeria",
                              email="wadakseyil@gmail.com")])


def read_guide(folder):
    source = (folder / "manuscript.md").read_text(encoding="utf-8").strip()
    first, body = source.split("\n", 1)
    blocks, section = [], ""
    for item in re.split(r"\n\s*\n", body.strip()):
        if item.startswith("## "):
            section = item[3:]
            if section != "Keywords":
                blocks.append(("h2", section))
        elif item.startswith("| "):
            rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in item.splitlines()]
            label = "Illustrative subject scores and study decisions" if len(rows[0]) == 4 else "Eight-week practice schedule"
            blocks.append(("table", (label, rows)))
        elif section == "Keywords":
            keywords = item
            blocks.append(("p", f"Keywords. {item}"))
        else:
            if section == "Abstract":
                abstract = item
            blocks.append(("p", item.replace("**", "")))
    return dict(id="e064", title=first[2:], portfolio="Education", article_type="Practice guide",
                abstract=abstract, keywords=keywords, blocks=blocks,
                authors=[
                    dict(given="Shiaondo Kenneth", family="Chia", email="chiakenneth01@gmail.com",
                         orcid="0009-0009-6434-4586", affiliation="CHIA TECH SOLUTIONS AND RESOURCES LIMITED, Nigeria"),
                    dict(given="Gbaden", family="Amenger", email="amengergbaden1@gmail.com"),
                    dict(given="Teryima Paul", family="Chia", email="chiatpubt254749@st.futminna.edu.ng"),
                ])


def author_name(author):
    return f"{author['given']} {author['family']}"


def write_html(record, folder):
    article = record["id"]
    title = escape(record["title"])
    authors = ", ".join(map(author_name, record["authors"]))
    affiliations = "".join(f"<p>{escape(a['affiliation'])}</p>" for a in record["authors"] if a.get("affiliation"))
    markup = []
    for kind, value in record["blocks"]:
        if kind == "table":
            caption, rows = value
            header = "".join(f'<th scope="col">{escape(x)}</th>' for x in rows[0])
            body = "".join("<tr>" + "".join(f"<td>{escape(x)}</td>" for x in row) + "</tr>" for row in rows[1:])
            markup.append(f'<div class="table-scroll"><table><caption>{escape(caption)}</caption><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div>')
        elif kind == "figure":
            src, caption = value
            alt = "Awareness is higher than active use in all seven categories. Synchronised calendars have the largest gap. Exact values appear in Table 1."
            markup.append(f'<figure><img src="{src}" alt="{alt}"><figcaption>{escape(caption)}</figcaption></figure>')
        else:
            markup.append(f"<{kind}>{linked(value)}</{kind}>")
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>{title} | {JOURNAL}</title><style>{CSS}</style></head>
<body><main><article>
<header><div class="masthead"><img src="../chiatech.png" alt=""><img src="../journal.png" alt=""><strong>{JOURNAL}</strong></div>
<p class="record">SETEHEM / {escape(record['portfolio'])}<br>{ISSUE} / {article}<br>{escape(record['article_type'])} / Editorial proof</p>
<h1>{title}</h1><p><strong>{escape(authors)}</strong></p>{affiliations}</header>
{chr(10).join(markup)}
<footer class="record">{PUBLISHER}</footer></article></main></body></html>
"""
    (folder / "index.html").write_text(html, encoding="utf-8")


def write_docx(record, folder):
    document = Document()
    page = document.sections[0]
    page.page_width, page.page_height = Inches(8.27), Inches(11.69)
    page.top_margin = page.bottom_margin = Inches(.77)
    page.left_margin = page.right_margin = Inches(.78)
    for style in ("Normal", "Title", "Heading 1", "Heading 2", "Caption"):
        document.styles[style].font.name = "Times New Roman"
        document.styles[style].font.color.rgb = RGBColor.from_string("182948")
    normal = document.styles["Normal"]
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    header = page.header.paragraphs[0]
    for image in ("chiatech.png", "journal.png"):
        header.add_run().add_picture(str(folder.parent / image), width=Inches(.3))
        header.add_run("  ")
    header.add_run(JOURNAL).bold = True
    footer = page.footer.paragraphs[0]
    footer.add_run(f"{JOURNAL} / {record['id']} / ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    document.add_paragraph(f"SETEHEM / {record['portfolio']}\n{ISSUE} / {record['id']}\n{record['article_type']} / Editorial proof")
    document.add_heading(record["title"], 0)
    document.add_paragraph(", ".join(map(author_name, record["authors"]))).runs[0].bold = True
    for a in record["authors"]:
        if a.get("affiliation"):
            document.add_paragraph(a["affiliation"])
    for kind, value in record["blocks"]:
        if kind == "table":
            caption, rows = value
            document.add_paragraph(caption, "Caption").paragraph_format.keep_with_next = True
            table = document.add_table(rows=0, cols=len(rows[0]))
            table.style = "Light Shading Accent 1"
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            if len(rows[0]) in (3, 4, 5):
                widths = {3: (.13, .48, .39), 4: (.23, .16, .16, .45), 5: (.42, .15, .14, .16, .13)}[len(rows[0])]
                table.autofit = False
                for col, proportion in zip(table.columns, widths):
                    col.width = Inches(6.68 * proportion)
            for index, data in enumerate(rows):
                row = table.add_row()
                props = row._tr.get_or_add_trPr()
                props.append(OxmlElement("w:cantSplit"))
                if index == 0:
                    props.append(OxmlElement("w:tblHeader"))
                for cell, content in zip(row.cells, data):
                    cell.text = content
                    p = cell.paragraphs[0]
                    p.paragraph_format.space_after = Pt(3)
                    p.runs[0].font.size = Pt(9)
        elif kind == "figure":
            src, caption = value
            p = document.add_paragraph()
            p.paragraph_format.keep_with_next = True
            p.add_run().add_picture(str(folder / src), width=Inches(6.2))
            document.add_paragraph(caption, "Caption")
        elif kind in ("h2", "h3"):
            document.add_heading(value, 1 if kind == "h2" else 2)
        else:
            document.add_paragraph(value)
    document.core_properties.title = record["title"]
    document.core_properties.author = ", ".join(map(author_name, record["authors"]))
    document.save(folder / f"{record['id']}-editorial-proof.docx")


def write_deposit(records, output, schema):
    namespace = "http://www.crossref.org/schema/5.5.0"
    jats = "http://www.ncbi.nlm.nih.gov/JATS1"
    ns_xsi = "http://www.w3.org/2001/XMLSchema-instance"
    batch = E.Element(f"{{{namespace}}}doi_batch", nsmap={None: namespace, "jats": jats, "xsi": ns_xsi}, version="5.5.0")
    batch.set(f"{{{ns_xsi}}}schemaLocation", f"{namespace} https://data.crossref.org/schemas/crossref5.5.0.xsd")

    def add(parent, key, value=None, **attrs):
        el = E.SubElement(parent, f"{{{namespace}}}{key}", **attrs)
        el.text = value
        return el

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    head = add(batch, "head")
    add(head, "doi_batch_id", f"chiatech-december-2026-e063-e064-{stamp}")
    add(head, "timestamp", stamp)
    depositor = add(head, "depositor")
    add(depositor, "depositor_name", PUBLISHER)
    add(depositor, "email_address", "chiatechlibrary@gmail.com")
    add(head, "registrant", PUBLISHER)
    journal = add(add(batch, "body"), "journal")
    add(add(journal, "journal_metadata", language="en"), "full_title", JOURNAL)
    issue = add(journal, "journal_issue")

    def date(parent):
        element = add(parent, "publication_date", media_type="online")
        add(element, "month", "12")
        add(element, "year", "2026")

    date(issue)
    add(add(issue, "journal_volume"), "volume", "1")
    add(issue, "issue", "3")
    for record in records:
        article = add(journal, "journal_article", publication_type="full_text")
        add(add(article, "titles"), "title", record["title"])
        authors = add(article, "contributors")
        for index, author in enumerate(record["authors"]):
            person = add(authors, "person_name", sequence="first" if index == 0 else "additional", contributor_role="author")
            add(person, "given_name", author["given"])
            add(person, "surname", author["family"])
            if author.get("orcid"):
                add(person, "ORCID", "https://orcid.org/" + author["orcid"], authenticated="false")
        abstract = E.SubElement(article, f"{{{jats}}}abstract")
        E.SubElement(abstract, f"{{{jats}}}p").text = record["abstract"]
        date(article)
        add(add(article, "publisher_item"), "item_number", record["id"], item_number_type="article_number")
        data = add(article, "doi_data")
        add(data, "doi", "10.68232/cj." + record["id"])
        add(data, "resource", f"https://journal.chiatechsolutions.com/papers/{record['id']}/")
    tree = E.ElementTree(batch)
    xmlschema.XMLSchema11(str(schema), allow="all").validate(E.tostring(batch))
    tree.write(str(output / "CHIATECH_CROSSREF_2026_V1I3_e063-e064.xml"), encoding="UTF-8", xml_declaration=True, pretty_print=True)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("source", type=Path)
    cli.add_argument("schema", type=Path)
    args = cli.parse_args()
    output = ROOT / "don't push" / "release" / "DECEMBER_2026"
    for article in ("e063", "e064"):
        (output / article).mkdir(parents=True, exist_ok=True)
    for source, target in (("chiatech-logo.png", "chiatech.png"), ("chiatechjournal-logo.PNG", "journal.png")):
        (output / target).write_bytes((ROOT / "assets/images" / source).read_bytes())
    records = [read_study(args.source, output / "e063"), read_guide(output / "e064")]
    for record in records:
        folder = output / record["id"]
        write_html(record, folder)
        write_docx(record, folder)
        metadata = {k: v for k, v in record.items() if k != "blocks"}
        metadata.update(volume="1", issue="3", issue_month="2026-12", status="DRAFT", doi_status="PENDING_REGISTRATION",
                        candidate_doi="10.68232/cj." + record["id"],
                        resource_url=f"https://journal.chiatechsolutions.com/papers/{record['id']}/")
        (folder / "editorial-metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_deposit(records, output, args.schema)
    print(output)


if __name__ == "__main__":
    main()
