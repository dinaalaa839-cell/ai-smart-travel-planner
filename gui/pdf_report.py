"""PDF trip plan generator (reportlab). Uses only data from the plan_trip() result."""
from __future__ import annotations

import io
import os
import unicodedata
from datetime import date
from xml.sax.saxutils import escape

from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

from gui.helpers import build_itinerary, get, usd

TEAL = colors.HexColor("#0E7C86")
NAVY = colors.HexColor("#0B2545")
LIGHT = colors.HexColor("#EEF4F8")
PALETTE = ["#0E7C86", "#F59E0B", "#3B82F6", "#8B5CF6", "#9CA3AF"]

_FONT_CANDIDATES = [  # (regular, bold) - Windows first, then Linux/macOS
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
]
_fonts: tuple[str, str, bool] | None = None


def _setup_fonts() -> tuple[str, str, bool]:
    """Returns (regular, bold, unicode_ok). Falls back to Helvetica + ASCII-safe text."""
    global _fonts
    if _fonts:
        return _fonts
    for reg, bold in _FONT_CANDIDATES:
        if os.path.exists(reg) and os.path.exists(bold):
            try:
                pdfmetrics.registerFont(TTFont("TP-Regular", reg))
                pdfmetrics.registerFont(TTFont("TP-Bold", bold))
                pdfmetrics.registerFontFamily("TP-Regular", normal="TP-Regular", bold="TP-Bold")
                _fonts = ("TP-Regular", "TP-Bold", True)
                return _fonts
            except Exception:
                continue
    _fonts = ("Helvetica", "Helvetica-Bold", False)
    return _fonts


def _safe(text) -> str:
    """Escape for Paragraph markup; strip glyphs the fallback font cannot draw."""
    s = "" if text is None else str(text)
    if not _setup_fonts()[2]:
        s = "".join(c if ord(c) < 256 else (unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode() or "?") for c in s)
    return escape(s)


def _styles():
    reg, bold, _ = _setup_fonts()
    base = getSampleStyleSheet()
    mk = lambda name, **kw: ParagraphStyle(name, parent=base["Normal"], fontName=kw.pop("fontName", reg), **kw)
    return {
        "title": mk("T", fontName=bold, fontSize=26, leading=30, textColor=colors.white),
        "sub": mk("S", fontSize=12, leading=16, textColor=colors.HexColor("#DCEFF2")),
        "h1": mk("H1", fontName=bold, fontSize=15, leading=19, textColor=NAVY, spaceBefore=12, spaceAfter=6, keepWithNext=1),
        "h2": mk("H2", fontName=bold, fontSize=11.5, leading=15, textColor=TEAL, spaceBefore=6, spaceAfter=3, keepWithNext=1),
        "body": mk("B", fontSize=9.5, leading=13.5, textColor=colors.HexColor("#1F2937")),
        "small": mk("Sm", fontSize=8, leading=11, textColor=colors.HexColor("#4B5563")),
        "cell": mk("C", fontSize=8.5, leading=11, textColor=colors.HexColor("#111827")),
        "cellb": mk("CB", fontName=bold, fontSize=8.5, leading=11, textColor=colors.white),
        "center": mk("Ce", fontSize=8, alignment=TA_CENTER, textColor=colors.HexColor("#6B7280")),
    }


def _table(data, col_widths, st, header=True, zebra=True):
    rows = []
    for r, row in enumerate(data):
        rows.append([Paragraph(_safe(c), st["cellb"] if (header and r == 0) else st["cell"]) for c in row])
    t = Table(rows, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), TEAL))
    if zebra:
        for i in range(1 if header else 0, len(rows)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), LIGHT))
    t.setStyle(TableStyle(style))
    return t


def _bullets(items, st):
    return [Paragraph("&bull; " + _safe(i), st["body"]) for i in items if i]


def _footer(canvas, doc):
    reg = _setup_fonts()[0]
    canvas.saveState()
    canvas.setFont(reg, 7.5)
    canvas.setFillColor(colors.HexColor("#6B7280"))
    canvas.drawString(2 * cm, 1.1 * cm, "AI Smart Travel Planner - estimates only; verify prices and opening hours before booking.")
    canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {doc.page}")
    canvas.restoreState()


def build_pdf(result: dict, inputs: dict) -> bytes:
    """Create the trip-plan PDF and return its bytes."""
    st = _styles()
    dest, bud, stay = result.get("destination") or {}, result.get("budget") or {}, result.get("hotel_transport") or {}
    city = dest.get("city") or inputs.get("city", "Trip")
    country = dest.get("country") or ""
    days = int(inputs.get("days") or bud.get("days") or 1)
    total = bud.get("total_budget_usd", inputs.get("total_budget_usd"))
    W = A4[0] - 4 * cm

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm,
                            bottomMargin=1.8 * cm, title=f"Trip plan - {city}", author="AI Smart Travel Planner")
    s = []

    # ---- cover banner
    banner = Table([[Paragraph(_safe(f"{city} Trip Plan"), st["title"])],
                    [Paragraph(_safe(f"{country}  |  {days} days  |  Budget {usd(total)} per traveller  |  Generated {date.today():%d %b %Y}"), st["sub"])]],
                   colWidths=[W])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("LEFTPADDING", (0, 0), (-1, -1), 16),
                                ("TOPPADDING", (0, 0), (0, 0), 18), ("BOTTOMPADDING", (0, -1), (-1, -1), 16)]))
    s += [banner, Spacer(1, 10)]

    # ---- 1. trip information
    s.append(Paragraph("1. Trip information", st["h1"]))
    prefs = inputs.get("preferences") or []
    info = [["Destination", f"{city}, {country}" if country else city],
            ["Trip length", f"{days} days ({max(days - 1, 1)} nights)"],
            ["Total budget", usd(total)],
            ["Preferences", ", ".join(prefs) if prefs else "none selected"],
            ["Local currency", f"{dest.get('currency')} (reference only, costs below are in USD)" if dest.get("currency") else "not available"]]
    s.append(_table(info, [4 * cm, W - 4 * cm], st, header=False))
    s.append(Paragraph("All costs are US dollars (USD) per traveller as calculated by the planner.", st["small"]))

    # ---- 2. destination
    s.append(Paragraph("2. Destination overview", st["h1"]))
    w = dest.get("weather") or {}
    if w:
        parts = []
        if w.get("avg_temp_c") is not None:
            parts.append(f"{w['avg_temp_c']:.0f} C")
        if w.get("condition"):
            parts.append(str(w["condition"]))
        s.append(Paragraph(_safe("Weather: " + ", ".join(parts) + (f". Suggested clothing: {w['best_clothes']}" if w.get("best_clothes") else "")), st["body"]))
    if dest.get("key_insights"):
        s.append(Paragraph("Key insights", st["h2"]))
        s += _bullets(dest["key_insights"], st)
    if dest.get("activities"):
        s.append(Paragraph("Suggested activities", st["h2"]))
        s += _bullets(dest["activities"], st)

    # ---- 3. attractions
    atts = dest.get("attractions") or []
    s.append(Paragraph("3. Attractions", st["h1"]))
    if atts:
        rows = [["Attraction", "Category", "Location", "Est. cost (USD)", "Hours", "Description"]]
        for a in atts:
            rows.append([a.get("name", ""), a.get("category", "") or "", a.get("location", "") or "",
                         "Free" if not a.get("estimated_cost_usd") else usd(a["estimated_cost_usd"]),
                         f"{a['duration_hours']:g}" if a.get("duration_hours") else "-", a.get("description", "") or ""])
        s.append(_table(rows, [2.9 * cm, 2.0 * cm, 2.1 * cm, 1.9 * cm, 1.3 * cm, W - 10.2 * cm], st))
    else:
        s.append(Paragraph("No attractions were returned for this destination.", st["body"]))

    # ---- 4. budget
    s.append(Paragraph("4. Budget summary and breakdown", st["h1"]))
    allocs = bud.get("allocations") or []
    status = str(bud.get("budget_status", "n/a")).replace("_", " ")
    rem = bud.get("remaining_or_deficit_usd")
    summary = [["Total budget", usd(total)], ["Budget status", status],
               ["Remaining" if (rem or 0) >= 0 else "Deficit", usd(abs(rem)) if rem is not None else "n/a"],
               ["Estimated attractions cost", usd(bud.get("estimated_attractions_cost_usd"))]]
    s.append(_table(summary, [6 * cm, W - 6 * cm], st, header=False))
    if allocs:
        s.append(Spacer(1, 6))
        rows = [["Category", "Share", "Total (USD)", "Per day (USD)", "Purpose"]]
        for a in allocs:
            rows.append([a.get("category", ""), f"{a.get('percentage', 0):.0f}%", usd(a.get("amount_usd"), 2),
                         usd(a.get("per_day_usd"), 2), a.get("purpose", "")])
        tbl = _table(rows, [3.4 * cm, 1.7 * cm, 2.4 * cm, 2.4 * cm, W - 9.9 * cm], st)
        d = Drawing(150, 110)
        pie = Pie()
        pie.x, pie.y, pie.width, pie.height = 20, 5, 100, 100
        pie.data = [max(float(a.get("amount_usd") or 0), 0.0001) for a in allocs]
        for i in range(len(allocs)):
            pie.slices[i].fillColor = colors.HexColor(PALETTE[i % len(PALETTE)])
            pie.slices[i].strokeColor = colors.white
        d.add(pie)
        legend = Table([[Paragraph(f'<font color="{PALETTE[i % len(PALETTE)]}">&#9632;</font> {_safe(a.get("category", ""))}', st["cell"])] for i, a in enumerate(allocs)],
                       colWidths=[W - 5.6 * cm])
        s += [tbl, Spacer(1, 8), Table([[d, legend]], colWidths=[5.6 * cm, W - 5.6 * cm])]
    daily = bud.get("daily_breakdown") or []
    if daily:
        s.append(Paragraph("Daily budget (USD)", st["h2"]))
        rows = [["Day", "Hotel", "Transport", "Food", "Attractions", "Contingency", "Total"]]
        for r in daily:
            rows.append([str(r.get("day_number")), usd(r.get("hotel_usd"), 2), usd(r.get("transport_usd"), 2), usd(r.get("food_usd"), 2),
                         usd(r.get("attractions_activities_usd"), 2), usd(r.get("contingency_usd"), 2), usd(r.get("total_budget_usd"), 2)])
        s.append(_table(rows, [1.2 * cm] + [(W - 1.2 * cm) / 6] * 6, st))
    s.append(Paragraph("The Budget Agent's remaining/deficit figure = total budget minus (hotel cap + transport cap + food + contingency + estimated attraction entry costs).", st["small"]))

    # ---- 5. hotel & transport
    s.append(Paragraph("5. Hotel and transportation", st["h1"]))
    if stay.get("hotels"):
        rows = [["Hotel", "Area", "Category", "USD / night", "Rating", "Nights", "Total (USD)"]]
        for h in stay["hotels"]:
            nm = h.get("name", "") + (" (recommended)" if h.get("name") == stay.get("recommended_hotel") else "")
            rows.append([nm, h.get("area", ""), h.get("category", ""), usd(h.get("price_per_night_usd")), f"{h.get('rating', 0):g}/10",
                         str(h.get("nights", "")), usd(h.get("total_usd"))])
        s.append(_table(rows, [3.6 * cm, 2.6 * cm, 2.1 * cm, 2.0 * cm, 1.7 * cm, 1.6 * cm, W - 13.6 * cm], st))
    if stay.get("transport"):
        s.append(Spacer(1, 6))
        rows = [["Mode", "From", "To", "Price (USD)", "Hours", "Notes"]]
        for t in stay["transport"]:
            rows.append([str(t.get("mode", "")).replace("_", " "), t.get("from_place", ""), t.get("to_place", ""), usd(t.get("price_usd")),
                         f"{t.get('duration_hours', 0):g}", t.get("notes", "")])
        s.append(_table(rows, [2.4 * cm, 2.6 * cm, 2.6 * cm, 1.9 * cm, 1.2 * cm, W - 10.7 * cm], st))
    if stay:
        wb = stay.get("within_budget")
        tot = [["Recommended hotel total", usd(stay.get("hotels_total_usd"))], ["Transport total", usd(stay.get("transport_total_usd"))],
               ["Grand total (hotel + transport)", usd(stay.get("grand_total_usd"))],
               ["Within budget caps", "Yes" if wb else ("No" if wb is False else "Unknown (no caps provided)")]]
        s += [Spacer(1, 6), _table(tot, [7 * cm, W - 7 * cm], st, header=False)]
        if stay.get("needs_reallocation"):
            s.append(Paragraph("Note: no option fit inside at least one budget cap - consider reallocating budget between categories.", st["body"]))

    # ---- 6. itinerary
    s.append(Paragraph("6. Daily itinerary", st["h1"]))
    plan = build_itinerary(atts, days)
    for day in plan:
        block = [Paragraph(_safe(f"Day {day['day']}" + (f"  -  about {day['hours']:g} h, entry fees {usd(day['cost_usd'])}" if day["stops"] else "")), st["h2"])]
        if day["stops"]:
            for stop in day["stops"]:
                line = f"<b>{_safe(stop.get('name'))}</b>"
                bits = [x for x in (stop.get("location"), f"{stop['duration_hours']:g} h" if stop.get("duration_hours") else None,
                                    "free" if not stop.get("estimated_cost_usd") else usd(stop["estimated_cost_usd"])) if x]
                block.append(Paragraph(f"&bull; {line} ({_safe(', '.join(bits))})", st["body"]))
                if stop.get("description"):
                    block.append(Paragraph(_safe(stop["description"]), st["small"]))
        else:
            block.append(Paragraph("Free day - no further attractions were returned by the Destination Agent.", st["body"]))
        s.append(KeepTogether(block))

    # ---- 7. recommendations
    s.append(Paragraph("7. Recommendations and money-saving tips", st["h1"]))
    tips = bud.get("money_saving_tips") or []
    s += _bullets(tips, st) or [Paragraph("No tips available.", st["body"])]
    if stay.get("key_insights"):
        s.append(Paragraph("Hotel and transport notes", st["h2"]))
        s += _bullets(stay["key_insights"], st)

    doc.build(s, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
