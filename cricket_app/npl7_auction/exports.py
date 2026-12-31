"""Pure-Python CSV, genuine Excel (.xlsx OOXML), and PDF A4 report exporters for the 7-team NPL 2026 Auction."""

from __future__ import annotations

import csv
import io
import zipfile
from typing import Any
from xml.sax.saxutils import escape as xml_esc


def build_csv_bytes(dashboard: dict[str, Any]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    cap = dashboard["capacity"]
    writer.writerow([
        "NPL 2026 CUSTOM 7-TEAM AUCTION REPORT",
        f"Retained Limit: {cap['max_retained_per_team']}x{cap['team_count']}={cap['total_retained_slots']}",
        f"Sold Limit: {cap['max_sold_per_team']}x{cap['team_count']}={cap['total_sold_slots']}",
        f"Max Squad: {cap['max_squad_per_team']}x{cap['team_count']}={cap['total_squad_slots']}",
    ])
    writer.writerow([])
    writer.writerow(["Franchise", "Player No.", "Player Name", "Country", "Role", "Status", "Price (NPR L)", "Source"])
    for team in dashboard["teams"]:
        for row in team["all_players"]:
            writer.writerow([
                team["name"],
                row["player_no"],
                row["name"],
                row["country"],
                row["role"],
                row["status"],
                row["price"],
                row["data_source"],
            ])
        writer.writerow([
            team["name"],
            "TOTAL",
            f"Retained: {team['retained_count']}/6 | Purchased: {team['sold_count']}/15 | Total: {team['total_squad']}/21",
            "",
            "",
            f"Rem Purse: {team['remaining_purse']}L",
            team["total_spent"],
            "",
        ])
        writer.writerow([])
    return buf.getvalue().encode("utf-8-sig")


def _col_letter(idx: int) -> str:
    res = ""
    n = idx
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res


def _sheet_xml(rows: list[list[Any]]) -> bytes:
    lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>',
    ]
    for r_idx, row in enumerate(rows, start=1):
        lines.append(f'<row r="{r_idx}">')
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                lines.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                lines.append(f'<c r="{ref}" t="inlineStr"><is><t>{xml_esc(str(val))}</t></is></c>')
        lines.append("</row>")
    lines.append("</sheetData></worksheet>")
    return "".join(lines).encode("utf-8")


def build_xlsx_bytes(dashboard: dict[str, Any]) -> bytes:
    """Generate a valid multi-sheet Excel (.xlsx) workbook in pure Python (no external deps)."""
    sheets: list[tuple[str, list[list[Any]]]] = []

    cap = dashboard["capacity"]
    summary_rows: list[list[Any]] = [
        ["NPL 2026 — 7-Team Live Player Auction Summary (Custom Configuration)"],
        ["Teams", cap["team_count"], "Max Retained / Team", cap["max_retained_per_team"], "Total Retained Capacity (6x7)", cap["total_retained_slots"]],
        ["Max Sold / Team", cap["max_sold_per_team"], "Total Sold Capacity (15x7)", cap["total_sold_slots"], "Total Squad Capacity (21x7)", cap["total_squad_slots"]],
        [],
        ["Franchise", "Starting Purse (L)", "Retention Spent (L)", "Auction Spent (L)", "Total Spent (L)", "Remaining Purse (L)", "Retained / 6", "Sold / 15", "Total / 21", "Slots Left (Sold)", "Overseas", "Nepalese"],
    ]
    for t in dashboard["teams"]:
        summary_rows.append([
            t["name"], t["starting_purse"], t["retention_spent"], t["auction_spent"],
            t["total_spent"], t["remaining_purse"], t["retained_count"], t["sold_count"],
            t["total_squad"], t["sold_slots_left"], t["overseas_count"], t["domestic_count"],
        ])
    sheets.append(("Summary", summary_rows))

    for t in dashboard["teams"]:
        rows: list[list[Any]] = [
            [f"{t['name']} — Official Auction Registration Sheet"],
            ["Starting Purse (L)", t["starting_purse"], "Retention Spent (L)", t["retention_spent"], "Auction Spent (L)", t["auction_spent"], "Remaining Purse (L)", t["remaining_purse"]],
            ["Retained", f"{t['retained_count']}/6", "Purchased (SOLD)", f"{t['sold_count']}/15", "Total Squad", f"{t['total_squad']}/21", "Representative", t["representative"]],
            [],
            ["Player No.", "Player Name", "Country", "Role", "Status", "Price (NPR L)", "Source"],
        ]
        for p in t["all_players"]:
            rows.append([p["player_no"], p["name"], p["country"], p["role"], p["status"], p["price"], p["data_source"]])
        rows.append([])
        rows.append(["Representative Signature:", "___________________________", "Date:", "________________"])
        sheets.append((t["name"][:31], rows))

    unsold_rows: list[list[Any]] = [["Player Name", "Country", "Role", "Status", "Base Price (L)", "Note"]]
    for u in dashboard.get("unsold_players", []):
        unsold_rows.append([u["name"], u["country"], u["role"], u["status"], u["base_price"], u.get("note", "")])
    sheets.append(("Unsold_Withdrawn", unsold_rows))

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        overrides = [
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        ]
        wb_sheets = []
        rels = []
        for idx, (title, srows) in enumerate(sheets, start=1):
            zf.writestr(f"xl/worksheets/sheet{idx}.xml", _sheet_xml(srows))
            overrides.append(
                f'<Override PartName="/xl/worksheets/sheet{idx}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            )
            wb_sheets.append(f'<sheet name="{xml_esc(title)}" sheetId="{idx}" r:id="rId{idx}"/>')
            rels.append(
                f'<Relationship Id="rId{idx}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{idx}.xml"/>'
            )

        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            + "".join(overrides)
            + "</Types>"
        )
        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        )
        workbook = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{''.join(wb_sheets)}</sheets></workbook>"
        )
        wb_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(rels)
            + "</Relationships>"
        )
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels.encode("utf-8"))
        zf.writestr("xl/workbook.xml", workbook.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels.encode("utf-8"))

    return out.getvalue()


def _pdf_escape(text: str) -> str:
    safe = "".join(ch if 32 <= ord(ch) <= 126 else "?" for ch in str(text))
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf_bytes(dashboard: dict[str, Any]) -> bytes:
    """Generate a clean multi-page A4 PDF report in pure Python (no external deps)."""
    pages_lines: list[list[str]] = []
    cap = dashboard["capacity"]

    # Page 1: Executive Summary
    p1 = [
        "NPL 2026 - 7-TEAM LIVE PLAYER AUCTION REPORT (CUSTOM CONFIGURATION)",
        f"Limits: 6 Retained x 7 = {cap['total_retained_slots']} | 15 Sold x 7 = {cap['total_sold_slots']} | Total 21 x 7 = {cap['total_squad_slots']}",
        "Note: Custom 7-team / 6-retained / 15-sold configuration requested by admin.",
        "-" * 88,
        f"{'FRANCHISE':<24} {'RET/6':<7} {'SOLD/15':<8} {'TOT/21':<7} {'SPENT(L)':<10} {'REM(L)':<10}",
        "-" * 88,
    ]
    for t in dashboard["teams"]:
        p1.append(
            f"{t['name'][:23]:<24} {t['retained_count']}/6    {t['sold_count']}/15     "
            f"{t['total_squad']}/21   {t['total_spent']:<10} {t['remaining_purse']:<10}"
        )
    p1.append("-" * 88)
    if dashboard.get("highest_priced_player"):
        hp = dashboard["highest_priced_player"]
        p1.append(f"Highest-Priced Player: {hp['name']} ({hp['team_name']}) - NPR {hp['price']}L")
    pages_lines.append(p1)

    # One A4 page per team registration sheet
    for t in dashboard["teams"]:
        lines = [
            f"OFFICIAL A4 AUCTION SHEET - {t['name'].upper()}",
            f"Purse: {t['starting_purse']}L | Retention: {t['retention_spent']}L | Auction: {t['auction_spent']}L | Remaining: {t['remaining_purse']}L",
            f"Retained: {t['retained_count']}/6 | Purchased (SOLD): {t['sold_count']}/15 | Total: {t['total_squad']}/21 | OS: {t['overseas_count']}",
            "-" * 88,
            f"{'NO':<4} {'PLAYER NAME':<32} {'COUNTRY':<13} {'ROLE':<14} {'STATUS':<10} {'PRICE(L)':<8}",
            "-" * 88,
        ]
        for row in t["all_players"]:
            lines.append(
                f"{row['player_no']:<4} {row['name'][:31]:<32} {row['country'][:12]:<13} "
                f"{row['role'][:13]:<14} {row['status'][:9]:<10} {row['price']:<8}"
            )
        if not t["all_players"]:
            lines.append("  (No players retained or purchased yet)")
        lines.extend([
            "-" * 88,
            "",
            f"Representative: {t['representative']}    Signature: _____________________    Date: __________",
        ])
        pages_lines.append(lines)

    # Build minimal valid PDF 1.4 object graph
    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    catalog_id = add_obj(b"")  # placeholder
    pages_id = add_obj(b"")    # placeholder
    font_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>")

    page_ids: list[int] = []
    for lines in pages_lines:
        stream_parts = ["BT", "/F1 9 Tf", "40 800 Td", "13 TL"]
        for line in lines[:56]:
            stream_parts.append(f"({_pdf_escape(line)}) Tj T*")
        stream_parts.append("ET")
        stream_bytes = "\n".join(stream_parts).encode("latin-1", "replace")
        content_id = add_obj(
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        page_id = add_obj(
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>".encode("ascii")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("ascii")
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")

    pdf = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for idx, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{idx} 0 obj\n".encode("ascii"))
        pdf.extend(body)
        pdf.extend(b"\nendobj\n")

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(pdf)
