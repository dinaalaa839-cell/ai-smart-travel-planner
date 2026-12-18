"""AI Smart Travel Planner - Streamlit GUI (Person 4: Integration, Orchestration, UI).

Run from the project root:   python -m streamlit run app.py

The GUI talks to the backend ONLY through integration.orchestrator.plan_trip().
It never imports or calls the individual agents or tools.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import plotly.graph_objects as go
import streamlit as st

from integration.orchestrator import plan_trip  # <- the single backend entry point
from gui.geo import geocode, resolve_points
from gui.helpers import (CURRENCY_NOTE, PREFERENCE_OPTIONS, build_itinerary, esc, friendly_error, get,
                         haversine_km, parse_prefs, usd, usd_short, validate_inputs)
from gui.pdf_report import build_pdf
from gui.styles import CSS

st.set_page_config(page_title="AI Smart Travel Planner", page_icon="🧭", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)

CHART_COLORS = ["#0E7C86", "#F59E0B", "#3B82F6", "#8B5CF6", "#9CA3AF", "#EF4444"]
DAY_COLORS = ["#0E7C86", "#F59E0B", "#3B82F6", "#8B5CF6", "#EF4444", "#10B981", "#EC4899", "#6366F1"]
STATUS_PILL = {"comfortable": ("green", "Comfortable"), "tight": ("amber", "Tight"), "over_budget": ("red", "Over budget")}


# ------------------------------------------------------------------ backend access (cached safely)
@st.cache_data(ttl=1800, show_spinner=False)
def cached_plan(city: str, budget: float, days: int, prefs: tuple, use_llm: bool) -> dict:
    """Thin cache around plan_trip(). Exceptions are never cached. Entries expire after 30 min."""
    return plan_trip(city=city, total_budget_usd=budget, days=days, preferences=list(prefs), use_llm=use_llm)


@st.cache_data(ttl=7 * 24 * 3600, show_spinner=False)
def cached_geocode(query: str):
    return geocode(query)  # only successful lookups (incl. "not found") are cached; network errors raise


# ------------------------------------------------------------------ small HTML helpers
def kpi(label: str, value: str, sub: str = "") -> str:
    return f'<div class="kpi"><div class="lbl">{esc(label)}</div><div class="val">{esc(value)}</div><div class="sub">{esc(sub)}</div></div>'


def pill(text: str, kind: str = "gray") -> str:
    return f'<span class="pill {kind}">{esc(text)}</span>'


def bar_row(label: str, value: float, cap: float, right: str) -> str:
    pct = 0 if not cap else min(value / cap * 100, 100)
    over = bool(cap) and value > cap
    return (f'<div class="barrow"><div class="t"><span><b>{esc(label)}</b></span><span>{esc(right)}</span></div>'
            f'<div class="bar-wrap"><div class="bar{" over" if over else ""}" style="width:{pct:.1f}%"></div></div></div>')


def plot_layout(fig, height=340):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=30, b=10), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color="#111827", size=13), legend=dict(font=dict(color="#111827")))
    return fig


# ------------------------------------------------------------------ sections
def render_destination(res: dict):
    dest = res.get("destination") or {}
    if not dest:
        st.warning("The Destination Agent returned no data.")
        return
    w = dest.get("weather") or {}
    st.markdown(f"### 📍 {esc(dest.get('city'))}, {esc(dest.get('country'))}")
    c1, c2, c3 = st.columns(3)
    c1.markdown(kpi("Local currency", dest.get("currency") or "n/a", "reference only - costs shown in USD"), unsafe_allow_html=True)
    temp = f"{w['avg_temp_c']:.0f} °C" if w.get("avg_temp_c") is not None else "n/a"
    c2.markdown(kpi("Weather", temp, w.get("condition") or "not available"), unsafe_allow_html=True)
    c3.markdown(kpi("Attractions found", str(len(dest.get("attractions") or [])), "from the Destination Agent"), unsafe_allow_html=True)
    if w.get("best_clothes"):
        st.markdown(f'<div class="note">🧥 <b>What to wear:</b> {esc(w["best_clothes"])}</div>', unsafe_allow_html=True)
    if dest.get("key_insights"):
        st.markdown('<div class="card"><h4>Destination overview</h4>' + "".join(f"<p>• {esc(i)}</p>" for i in dest["key_insights"]) + "</div>", unsafe_allow_html=True)
    if dest.get("activities"):
        st.markdown('<div class="card"><h4>Suggested activities</h4>' + " ".join(pill(a, "blue") for a in dest["activities"]) + "</div>", unsafe_allow_html=True)
    st.markdown("#### Top attractions")
    atts = dest.get("attractions") or []
    if not atts:
        st.info("No attractions were returned for this destination.")
    cols = st.columns(2)
    for i, a in enumerate(atts):
        cost = "Free" if not a.get("estimated_cost_usd") else f"{usd_short(a['estimated_cost_usd'])} USD / person"
        dur = f"{a['duration_hours']:g} h" if a.get("duration_hours") else None
        loc = a.get("location")
        meta = " ".join(filter(None, [pill(a["category"], "gray") if a.get("category") else "", pill(cost, "green" if not a.get("estimated_cost_usd") else "amber"),
                                      pill(dur, "blue") if dur else ""]))
        cols[i % 2].markdown(
            f'<div class="card"><h4>{i + 1}. {esc(a.get("name"))}</h4><div>{meta}</div>'
            f'<p>{esc(a.get("description") or "No description available.")}</p>'
            f'<p><small>📌 Location: {esc(loc) if loc else "not available"}</small></p></div>', unsafe_allow_html=True)


def render_budget(res: dict):
    bud, stay, dest = res.get("budget") or {}, res.get("hotel_transport") or {}, res.get("destination") or {}
    if not bud:
        st.warning("The Budget Agent returned no data.")
        return
    total, days = bud.get("total_budget_usd"), bud.get("days") or 1
    rem = bud.get("remaining_or_deficit_usd") or 0
    kind, label = STATUS_PILL.get(str(bud.get("budget_status")), ("gray", str(bud.get("budget_status") or "n/a")))
    st.markdown(f'### 💰 Budget dashboard &nbsp; {pill(label, kind)}', unsafe_allow_html=True)
    st.caption(CURRENCY_NOTE)
    c = st.columns(4)
    c[0].markdown(kpi("Total budget", usd(total), f"{usd(total / days) if total else 'n/a'} per day"), unsafe_allow_html=True)
    c[1].markdown(kpi("Remaining" if rem >= 0 else "Deficit", usd(abs(rem)), "after budget reservations and estimated attraction fees"), unsafe_allow_html=True)
    c[2].markdown(kpi("Attractions (est.)", usd(bud.get("estimated_attractions_cost_usd")), "sum of entry costs, 1 traveller"), unsafe_allow_html=True)
    c[3].markdown(kpi("Trip length", f"{days} days", f"{max(days - 1, 1)} nights"), unsafe_allow_html=True)

    dest_cost = sum(float(a.get("estimated_cost_usd") or 0) for a in (dest.get("attractions") or []))
    if dest_cost - float(bud.get("estimated_attractions_cost_usd") or 0) > 0.01:
        st.markdown(f'<div class="warn">⚠️ The Destination Agent lists attractions worth about {usd(dest_cost)} in entry fees, but the Budget Agent counted '
                    f'{usd(bud.get("estimated_attractions_cost_usd"))}. It was not given this city\'s attraction data, so the remaining amount '
                    f'above may be overstated.</div>', unsafe_allow_html=True)

    allocs = bud.get("allocations") or []
    left, right = st.columns([1, 1])
    with left:
        st.markdown("#### Budget allocation by category")
        st.caption("This shows how the total budget is allocated, not the actual amount spent.")
        if allocs:
            fig = go.Figure(go.Pie(labels=[a["category"] for a in allocs], values=[a["amount_usd"] for a in allocs], hole=0.55,
                                   marker=dict(colors=CHART_COLORS, line=dict(color="#fff", width=2)), textinfo="percent",
                                   hovertemplate="%{label}<br>$%{value:,.2f} USD<extra></extra>", sort=False))
            fig.add_annotation(text=f"<b>{usd_short(total)}</b><br>USD", showarrow=False, font=dict(size=16, color="#0B2545"))
            st.plotly_chart(plot_layout(fig, 330), width="stretch")
    with right:
        st.markdown("#### Where the money goes (USD)")
        html_rows = ""
        for a in allocs:
            html_rows += bar_row(a["category"], a["amount_usd"], total or 1, f'{usd_short(a["amount_usd"], 2)} · {a["percentage"]:.0f}% · {usd_short(a["per_day_usd"], 2)}/day')
        st.markdown(f'<div class="card">{html_rows or "No allocation data."}</div>', unsafe_allow_html=True)

    daily = bud.get("daily_breakdown") or []
    if daily:
        st.markdown("#### Daily budget breakdown (USD)")
        fig = go.Figure()
        for key, name, col in [("hotel_usd", "Hotel", CHART_COLORS[0]), ("transport_usd", "Transport", CHART_COLORS[1]), ("food_usd", "Food", CHART_COLORS[2]),
                               ("attractions_activities_usd", "Attractions", CHART_COLORS[3]), ("contingency_usd", "Contingency", CHART_COLORS[4])]:
            fig.add_bar(x=[f"Day {d['day_number']}" for d in daily], y=[d.get(key, 0) for d in daily], name=name, marker_color=col,
                        hovertemplate=name + ": $%{y:,.2f} USD<extra></extra>")
        fig.update_layout(barmode="stack", yaxis_title="USD per day")
        st.plotly_chart(plot_layout(fig, 340), width="stretch")
        d0 = bud.get("daily_budget") or daily[0]
        st.markdown(f'<div class="note">📅 <b>Per-day allowance:</b> {usd(d0.get("total_budget_usd"), 2)} = hotel {usd_short(d0.get("hotel_usd"), 2)} + '
                    f'transport {usd_short(d0.get("transport_usd"), 2)} + food {usd_short(d0.get("food_usd"), 2)} + attractions {usd_short(d0.get("attractions_activities_usd"), 2)} '
                    f'+ contingency {usd_short(d0.get("contingency_usd"), 2)} (all USD). Attractions use the dataset estimate spread over the days, so the parts may not add exactly to the day total.</div>', unsafe_allow_html=True)

    st.markdown("#### Plan vs. budget caps")
    rows = ""
    if stay:
        if stay.get("hotel_budget_usd") is not None:
            rows += bar_row("Recommended hotel vs. hotel cap", stay.get("hotels_total_usd") or 0, stay["hotel_budget_usd"], f'{usd(stay.get("hotels_total_usd"))} of {usd(stay["hotel_budget_usd"])}')
        if stay.get("transport_budget_usd") is not None:
            rows += bar_row("Transport vs. transport cap", stay.get("transport_total_usd") or 0, stay["transport_budget_usd"], f'{usd(stay.get("transport_total_usd"))} of {usd(stay["transport_budget_usd"])}')
    att_alloc = next((a["amount_usd"] for a in allocs if "attraction" in a["category"].lower()), None)
    if att_alloc is not None:
        rows += bar_row("Attraction entry fees vs. allocation", bud.get("estimated_attractions_cost_usd") or 0, att_alloc, f'{usd(bud.get("estimated_attractions_cost_usd"))} of {usd(att_alloc)}')
    st.markdown(f'<div class="card">{rows or "No cap data available."}</div>', unsafe_allow_html=True)
    st.caption(
    "Remaining/deficit is calculated by the Budget Agent after reserving "
    "the hotel budget cap, transport budget cap, food, contingency, "
    "and estimated attraction fees. Actual hotel and transport costs "
    "may be lower than their allocated caps.")

    st.markdown("#### 💡 Money-saving tips")
    tips = bud.get("money_saving_tips") or []
    st.markdown('<div class="card">' + ("".join(f"<p>✅ {esc(t)}</p>" for t in tips) or "No tips available.") + "</div>", unsafe_allow_html=True)


def render_stay(res: dict):
    stay = res.get("hotel_transport") or {}
    if not stay:
        st.warning("The Hotel & Transport Agent returned no data.")
        return
    wb = stay.get("within_budget")
    badge = pill("Within budget", "green") if wb else (pill("Over a budget cap", "red") if wb is False else pill("Budget check not available", "gray"))
    st.markdown(f"### 🏨 Hotel & Transportation &nbsp; {badge}", unsafe_allow_html=True)
    st.caption(f"{CURRENCY_NOTE} Prices are per traveller for {stay.get('nights', '?')} nights.")
    c = st.columns(3)
    c[0].markdown(kpi("Recommended hotel total", usd(stay.get("hotels_total_usd")), stay.get("recommended_hotel") or ""), unsafe_allow_html=True)
    c[1].markdown(kpi("Transport total", usd(stay.get("transport_total_usd")), f'{len(stay.get("transport") or [])} options included'), unsafe_allow_html=True)
    c[2].markdown(kpi("Grand total", usd(stay.get("grand_total_usd")), "hotel + transport"), unsafe_allow_html=True)
    if stay.get("needs_reallocation"):
        st.markdown('<div class="warn">⚠️ No option fits inside at least one budget cap. Consider moving budget between categories.</div>', unsafe_allow_html=True)

    st.markdown("#### Hotels")
    hotels = stay.get("hotels") or []
    if not hotels:
        st.info("No hotels returned.")
    cols = st.columns(2)
    for i, h in enumerate(hotels):
        rec = h.get("name") == stay.get("recommended_hotel")
        rating = pill("%g/10" % h["rating"], "blue") if h.get("rating") is not None else ""
        rec_pill = pill("Recommended", "green") if rec else ""
        border = "border:2px solid #0E7C86;" if rec else ""
        cols[i % 2].markdown(
            f'<div class="card" style="{border}"><h4>{esc(h.get("name"))} {rec_pill}</h4>'
            f'<div>{pill(h.get("category") or "hotel", "gray")}{rating}</div>'
            f'<p>📍 {esc(h.get("area") or "area not available")}</p>'
            f'<p><b>{usd(h.get("price_per_night_usd"))}</b> per night × {esc(h.get("nights", "?"))} nights = <b>{usd(h.get("total_usd"))}</b></p>'
            f'<p><small>{esc(h.get("notes") or "")}</small></p></div>', unsafe_allow_html=True)

    st.markdown("#### Transportation")
    tr = stay.get("transport") or []
    if tr:
        body = ""
        for t in tr:
            dur = "%g h" % t["duration_hours"] if t.get("duration_hours") else "n/a"
            mode = str(t.get("mode", "")).replace("_", " ").title()
            body += (f'<tr><td>{esc(mode)}</td><td>{esc(t.get("from_place"))} → {esc(t.get("to_place"))}</td>'
                     f'<td>{usd(t.get("price_usd"))}</td><td>{esc(dur)}</td><td>{esc(t.get("notes") or "")}</td></tr>')
        st.markdown('<div class="card" style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;color:#111827">'
                    '<tr style="text-align:left;border-bottom:2px solid #DCE4EE"><th>Mode</th><th>Route</th><th>Price (USD)</th><th>Duration</th><th>Notes</th></tr>'
                    + body.replace("<td>", '<td style="padding:6px 8px;border-bottom:1px solid #EEF2F6">') + "</table></div>", unsafe_allow_html=True)
    else:
        st.info("No transport options returned.")
    if stay.get("key_insights"):
        st.markdown('<div class="card"><h4>Hotel & transport notes</h4>' + "".join(f"<p>• {esc(i)}</p>" for i in stay["key_insights"]) + "</div>", unsafe_allow_html=True)


def render_map(trip: dict):
    import folium
    from streamlit_folium import st_folium

    res = trip["result"]
    dest, stay = res.get("destination") or {}, res.get("hotel_transport") or {}
    atts = dest.get("attractions") or []
    st.markdown("### 🗺️ Interactive map & routes")
    if not atts:
        st.info("No attractions to place on the map.")
        return
    key = trip["id"]
    geo_cache = st.session_state.setdefault("geo", {})

    def locate():
        rec = next((h for h in stay.get("hotels", []) if h.get("name") == stay.get("recommended_hotel")), None)
        with st.spinner("Locating attractions on the map (OpenStreetMap geocoding)…"):
            geo_cache[key] = resolve_points(dest.get("city", ""), dest.get("country", ""), atts, (rec or {}).get("area"), geocoder=cached_geocode)

    if key not in geo_cache:
        locate()
    geo_res = geo_cache[key]
    if geo_res.get("error"):
        st.markdown(f'<div class="warn">⚠️ {esc(geo_res["error"])}</div>', unsafe_allow_html=True)
        if st.button("🔄 Retry map lookup", key="retry_geo"):
            locate()
            st.rerun()
    pts, center = geo_res["points"], geo_res.get("center")
    if not pts and not center:
        st.info("The map could not be drawn because no coordinates could be verified. Locations as reported by the Destination Agent:")
        st.markdown('<div class="card">' + "".join(f"<p>📌 <b>{esc(a.get('name'))}</b> - {esc(a.get('location') or 'location not available')}</p>" for a in atts) + "</div>", unsafe_allow_html=True)
        return

    plan = build_itinerary(atts, trip["inputs"]["days"])
    day_of = {}
    for d in plan:
        for s in d["stops"]:
            day_of[s.get("name")] = d["day"]
    start = center or (pts[0]["lat"], pts[0]["lon"])
    m = folium.Map(location=start, zoom_start=12, tiles="OpenStreetMap", control_scale=True)
    if center:
        folium.Marker(center, tooltip=f"{dest.get('city')} (city centre)", icon=folium.Icon(color="darkblue", icon="star")).add_to(m)
    by_name = {p["name"]: p for p in pts}
    legend_rows, bounds = [], ([list(center)] if center else [])
    for p in pts:
        a = atts[p["index"]]
        day = day_of.get(p["name"], 1)
        col = DAY_COLORS[(day - 1) % len(DAY_COLORS)]
        cost = "Free" if not a.get("estimated_cost_usd") else f"{usd_short(a['estimated_cost_usd'])} USD / person"
        popup = (f"<div style='font-family:Segoe UI,sans-serif;width:230px;color:#111'><b>{esc(a.get('name'))}</b><br>"
                 f"<i>{esc(a.get('category') or '')}</i><br>{esc(a.get('description') or '')}<br>"
                 f"<b>Cost:</b> {esc(cost)}" + (f"<br><b>Visit time:</b> {a['duration_hours']:g} h" if a.get("duration_hours") else "") +
                 f"<br><b>Itinerary:</b> Day {day}<br><small>Position: {esc(p['source'])}</small></div>")
        folium.Marker([p["lat"], p["lon"]], tooltip=a.get("name"), popup=folium.Popup(popup, max_width=260),
                      icon=folium.DivIcon(html=f"<div style='background:{col};color:#fff;border:2px solid #fff;border-radius:50%;width:28px;height:28px;"
                                               f"line-height:24px;text-align:center;font-weight:700;box-shadow:0 1px 4px rgba(0,0,0,.5)'>{day}</div>",
                                          icon_size=(28, 28), icon_anchor=(14, 14))).add_to(m)
        bounds.append([p["lat"], p["lon"]])
    if geo_res.get("hotel"):
        h = geo_res["hotel"]
        folium.Marker([h["lat"], h["lon"]], tooltip=f"Recommended hotel area: {h['area']}",
                      popup=folium.Popup(f"<b>{esc(stay.get('recommended_hotel'))}</b><br>Area: {esc(h['area'])}<br><small>Position is the centre of the area, not the exact hotel address.</small>", max_width=240),
                      icon=folium.Icon(color="green", icon="home")).add_to(m)
        bounds.append([h["lat"], h["lon"]])
    # Straight-line connections between consecutive stops of each day (NOT calculated routes).
    for d in plan:
        seq = [by_name[s["name"]] for s in d["stops"] if s.get("name") in by_name]
        if len(seq) >= 2:
            line = [[q["lat"], q["lon"]] for q in seq]
            km = sum(haversine_km((a["lat"], a["lon"]), (b["lat"], b["lon"])) for a, b in zip(seq, seq[1:]))
            folium.PolyLine(line, color=DAY_COLORS[(d["day"] - 1) % len(DAY_COLORS)], weight=3, opacity=.8, dash_array="8 8",
                            tooltip=f"Day {d['day']}: straight-line connection ≈ {km:.1f} km (not a calculated route)").add_to(m)
        if seq:
            legend_rows.append((d["day"], len(seq)))
    if len(bounds) > 1:
        m.fit_bounds(bounds, padding=(30, 30))
    st_folium(m, height=540, use_container_width=True, returned_objects=[], key=f"map_{key}")
    st.markdown('<div class="note">Numbers show the itinerary day. Dashed lines are <b>straight-line connections</b> between consecutive stops of the same day - '
                'they are not calculated road or walking routes, so real travel distance and time will differ. Positions marked "approximate" come from area names.</div>', unsafe_allow_html=True)
    if geo_res["unresolved"]:
        st.markdown(f'<div class="warn">📍 Could not verify a location for: {esc(", ".join(geo_res["unresolved"]))}. They are not shown on the map.</div>', unsafe_allow_html=True)


def render_itinerary(trip: dict):
    res = trip["result"]
    dest, bud = res.get("destination") or {}, res.get("budget") or {}
    st.markdown("### 🗓️ Day-by-day itinerary")
    atts = dest.get("attractions") or []
    if not atts:
        st.info("No attractions were returned, so no itinerary can be built.")
        return
    st.caption("The attractions returned by the Destination Agent, grouped by area and balanced across your days. No opening hours or ticket times are available from the backend, so none are shown.")
    plan = build_itinerary(atts, trip["inputs"]["days"])
    allow = {d.get("day_number"): d for d in (bud.get("daily_breakdown") or [])}
    for d in plan:
        meta = f'{d["hours"]:g} h of visits · entry fees {usd_short(d["cost_usd"])} USD' if d["stops"] else "free day"
        st.markdown(f'<div class="day-head"><b>Day {d["day"]}</b> &nbsp;·&nbsp; {esc(meta)}</div>', unsafe_allow_html=True)
        body = ""
        for s in d["stops"]:
            cost = "Free" if not s.get("estimated_cost_usd") else f"{usd_short(s['estimated_cost_usd'])} USD"
            bits = " · ".join(filter(None, [esc(s.get("category")), f"{s['duration_hours']:g} h" if s.get("duration_hours") else "", cost, f"📌 {esc(s.get('location'))}" if s.get("location") else ""]))
            body += f'<div class="stop"><b>{esc(s.get("name"))}</b><br><small>{bits}</small><br>{esc(s.get("description") or "")}</div>'
        if not d["stops"]:
            body = "<p>No further attractions were returned by the Destination Agent - a free day to explore, rest or revisit a favourite.</p>"
        if d["day"] in allow:
            row = allow[d["day"]]
            body += f'<p><small>💵 Daily allowance from the Budget Agent: food {usd_short(row.get("food_usd"), 2)} · transport {usd_short(row.get("transport_usd"), 2)} · total {usd_short(row.get("total_budget_usd"), 2)} (USD)</small></p>'
        st.markdown(f'<div class="day-body">{body}</div>', unsafe_allow_html=True)
    if dest.get("activities"):
        st.markdown('<div class="card"><h4>More ideas (not scheduled)</h4>' + "".join(f"<p>• {esc(a)}</p>" for a in dest["activities"]) + "</div>", unsafe_allow_html=True)


def render_download(trip: dict):
    st.markdown("### 📄 Download your trip plan")
    st.write("A formatted PDF with the trip information, destination overview, attractions, budget breakdown, hotel & transport options, daily itinerary and saving tips.")
    pdf = trip.get("pdf")
    if pdf:
        st.download_button("⬇️ Download PDF Trip Plan", data=pdf, file_name=f"trip_plan_{trip['inputs']['city'].strip().replace(' ', '_').lower()}.pdf",
                           mime="application/pdf", width="stretch")
    else:
        st.error(f"The PDF could not be created: {trip.get('pdf_error') or 'unknown error'}")


# ------------------------------------------------------------------ page
st.markdown('<div class="hero"><h1>🧭 AI Smart Travel Planner</h1><p>Destination research, budget planning, hotels &amp; transport, maps, itinerary and a PDF - in one place.</p></div>', unsafe_allow_html=True)

with st.sidebar:
    st.markdown("## ✈️ Plan your trip")
    with st.form("trip_form"):
        city = st.text_input("Destination city", value="Paris", max_chars=60, help="Curated data: Paris, Cairo, London, Rome, Tokyo, Istanbul, Dubai, Barcelona, New York. Other cities use live lookups.")
        budget = st.number_input("Total trip budget (USD)", min_value=0.0, max_value=1_000_000.0, value=1800.0, step=100.0, format="%.0f")
        days = st.number_input("Number of days", min_value=1, max_value=30, value=5, step=1)
        selected = st.multiselect("Travel preferences", PREFERENCE_OPTIONS, default=["sightseeing", "food"])
        extra = st.text_input("Other preferences (optional)", placeholder="e.g. foodie, backpacker", max_chars=80)
        with st.expander("Advanced"):
            use_llm = st.checkbox("Use LLM in the Destination Agent", value=False, help="Needs ANTHROPIC_API_KEY. Off by default so the app runs without a key.")
        submitted = st.form_submit_button("🚀 Plan My Trip", width="stretch")
    st.caption("Costs are in USD per traveller.")

if submitted:
    prefs = parse_prefs(selected, extra)
    errors, warnings = validate_inputs(city, budget, int(days), prefs)
    if errors:
        for e in errors:
            st.error(e)
    else:
        for w in warnings:
            st.warning(w)
        try:
            with st.spinner("Coordinating the Destination, Budget and Hotel & Transport agents…"):
                result = cached_plan(city.strip(), float(budget), int(days), tuple(prefs), bool(use_llm))
            inputs = {"city": city.strip(), "total_budget_usd": float(budget), "days": int(days), "preferences": prefs}
            trip = {"result": result, "inputs": inputs, "id": f"{city.strip().lower()}|{budget}|{days}|{'/'.join(prefs)}|{use_llm}"}
            try:
                trip["pdf"] = build_pdf(result, inputs)
            except Exception as exc:  # PDF problems must never hide the plan itself
                trip["pdf"], trip["pdf_error"] = None, f"{type(exc).__name__}: {exc}"
            st.session_state["trip"] = trip
        except Exception as exc:
            st.session_state.pop("trip", None)
            st.error(friendly_error(exc))
            with st.expander("Technical details"):
                st.code(str(getattr(exc, "stderr", "") or exc)[-1500:])

trip = st.session_state.get("trip")
if not trip:
    c = st.columns(3)
    for col, (ic, t, d) in zip(c, [("🌍", "Destination", "Attractions, weather and local currency."), ("💰", "Budget & stay", "Smart allocation, hotel and transport within your caps."),
                                   ("🗺️", "Map, itinerary & PDF", "Day-by-day plan you can download.")]):
        col.markdown(f'<div class="card"><h4>{ic} {t}</h4><p>{d}</p></div>', unsafe_allow_html=True)
    st.info("Enter your destination, budget, days and preferences in the sidebar, then press **Plan My Trip**.")
else:
    res, inp = trip["result"], trip["inputs"]
    bud = res.get("budget") or {}
    kind, label = STATUS_PILL.get(str(bud.get("budget_status")), ("gray", "n/a"))
    k = st.columns(4)
    k[0].markdown(kpi("Destination", f'{get(res, "destination", "city", default=inp["city"])}', get(res, "destination", "country", default="")), unsafe_allow_html=True)
    k[1].markdown(kpi("Total budget", usd(inp["total_budget_usd"]), "per traveller"), unsafe_allow_html=True)
    k[2].markdown(kpi("Duration", f'{inp["days"]} days', ", ".join(inp["preferences"]) or "no preferences"), unsafe_allow_html=True)
    k[3].markdown(kpi("Budget status", label, f'{"Remaining" if (bud.get("remaining_or_deficit_usd") or 0) >= 0 else "Deficit"}: {usd(abs(bud.get("remaining_or_deficit_usd") or 0))}'), unsafe_allow_html=True)
    st.write("")
    tabs = st.tabs(["🌍 Destination", "💰 Budget", "🏨 Hotel & Transport", "🗺️ Map", "🗓️ Itinerary", "📄 PDF"])
    for tab, fn in zip(tabs, [lambda: render_destination(res), lambda: render_budget(res), lambda: render_stay(res),
                              lambda: render_map(trip), lambda: render_itinerary(trip), lambda: render_download(trip)]):
        with tab:
            try:
                fn()
            except Exception as exc:  # one broken section must not take down the whole page
                st.error(f"This section could not be displayed: {type(exc).__name__}: {exc}")
