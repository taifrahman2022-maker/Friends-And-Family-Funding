"""Turn report dicts into PDF (ReportLab) and Excel (OpenPyXL) files. No database access here."""
from datetime import date
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

GROUP_NAME = "Friends And Family Funding"
BDT = "BDT"  # ReportLab's built-in fonts have no ৳ glyph, so files say BDT


def fmt(value) -> str:
    if isinstance(value, Decimal):
        return f"{value:,.2f}"
    if isinstance(value, date):
        return value.isoformat()
    return "" if value is None else str(value)


def label(key: str) -> str:
    return key.replace("_", " ").capitalize()


def _sections(report: dict) -> list[tuple[str, list[str], list[list]]]:
    """Common table layout used by both PDF and Excel."""
    summary = [
        ["Opening balance", report["opening_balance"]],
        *[[f"In: {label(k)}", v] for k, v in report["inflow"].items()],
        ["Total in", report["total_in"]],
        *[[f"Out: {label(k)}", v] for k, v in report["outflow"].items()],
        ["Total out", report["total_out"]],
        ["Closing balance", report["closing_balance"]],
    ]
    out = [("Summary", ["Item", f"Amount ({BDT})"], summary)]
    if report.get("members"):
        keys = [k for k in report["members"][0].keys()]
        out.append(("Members", [label(k) for k in keys], [[m[k] for k in keys] for m in report["members"]]))
    if report.get("months"):
        out.append(("By month", ["Month", "Expected", "Collected"],
                    [[m["month"], m["expected"], m["collected"]] for m in report["months"]]))
    if report.get("expenses"):
        out.append(("Expenses", ["Date", "Category", "Description", "Amount"],
                    [[e["date"], e["category"], e["description"], e["amount"]] for e in report["expenses"]]))
    if report.get("expenses_by_category"):
        out.append(("Expenses by category", ["Category", "Amount"],
                    [[k, v] for k, v in report["expenses_by_category"].items()]))
    return out


def to_xlsx(report: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.append([GROUP_NAME])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([report["title"]])
    ws.append([f"Period: {fmt(report['period']['from'])} to {fmt(report['period']['to'])}"])
    header_fill = PatternFill("solid", fgColor="1F4E78")
    for title, headers, rows in _sections(report):
        ws.append([])
        ws.append([title])
        ws.cell(ws.max_row, 1).font = Font(bold=True, size=12)
        ws.append(headers)
        for c in ws[ws.max_row]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = header_fill
        for row in rows:
            ws.append([float(v) if isinstance(v, Decimal) else v for v in row])
            for c in ws[ws.max_row]:
                if isinstance(c.value, float):
                    c.number_format = "#,##0.00"
                    c.alignment = Alignment(horizontal="right")
    for col, width in zip("ABCDEF", (28, 18, 18, 18, 18, 18)):
        ws.column_dimensions[col].width = width
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def to_pdf(report: dict) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm, title=report["title"])
    styles = getSampleStyleSheet()
    story = [
        Paragraph(GROUP_NAME, styles["Title"]),
        Paragraph(report["title"], styles["Heading2"]),
        Paragraph(f"Period: {fmt(report['period']['from'])} to {fmt(report['period']['to'])}. "
                  f"Amounts in {BDT}.", styles["Normal"]),
        Spacer(1, 6 * mm),
    ]
    for title, headers, rows in _sections(report):
        story.append(Paragraph(title, styles["Heading3"]))
        data = [headers] + [[Paragraph(fmt(v), styles["BodyText"]) if isinstance(v, str) and len(v) > 40 else fmt(v)
                             for v in r] for r in rows]
        t = Table(data, repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#BBBBBB")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F6FA")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story += [t, Spacer(1, 5 * mm)]
    story.append(Paragraph("Generated from the group ledger. Only verified payments are included.", styles["Italic"]))
    doc.build(story)
    return buf.getvalue()
