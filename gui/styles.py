"""Global CSS. Inputs are forced to black text on white so values are always readable."""

CSS = """
<style>
html, body, [class*="css"] { font-family: 'Segoe UI', 'Inter', system-ui, sans-serif; }
.stApp { background: #F3F6FA; color: #111827; }
.block-container { padding-top: 3.2rem; max-width: 1250px; }
h1, h2, h3, h4 { color: #0B2545; letter-spacing: -0.01em; }
p, li, label, span { color: #111827; }

/* ---- inputs: black text on white, always ---- */
.stTextInput input, .stNumberInput input, .stTextArea textarea,
div[data-baseweb="input"] input, div[data-baseweb="base-input"] input, div[data-baseweb="select"] input {
    color: #000 !important; -webkit-text-fill-color: #000 !important; background: #fff !important; caret-color:#000;
}
div[data-baseweb="input"], div[data-baseweb="base-input"], div[data-baseweb="select"] > div, .stTextArea textarea {
    background: #fff !important; border: 1px solid #9AA8B8 !important; border-radius: 10px !important;
}
div[data-baseweb="select"] input { color:#000 !important; -webkit-text-fill-color:#000 !important; }
[data-testid="stMultiSelect"] span[class*="st-emotion"] { color:#fff !important; -webkit-text-fill-color:#fff !important; }
ul[role="listbox"], ul[role="listbox"] li, div[data-baseweb="popover"] li, div[data-baseweb="menu"] {
    background: #fff !important; color: #000 !important;
}
ul[role="listbox"] li:hover { background: #E3F1F3 !important; }
.stNumberInput button { background:#EEF3F8 !important; color:#000 !important; }
.stNumberInput button svg { fill:#000 !important; }
label, .stMarkdown label, [data-testid="stWidgetLabel"] p { color: #0B2545 !important; font-weight: 600; }

/* ---- sidebar ---- */
section[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #DCE4EE; }
section[data-testid="stSidebar"] * { color: #111827; }
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {
    background: linear-gradient(135deg, #0E7C86, #0B5D75) !important; color: #fff !important;
    -webkit-text-fill-color: #fff !important; border: 0; border-radius: 12px; font-weight: 700;
    padding: .65rem 1rem; box-shadow: 0 4px 14px rgba(14,124,134,.35);
}
.stButton > button *, .stFormSubmitButton > button *, .stDownloadButton > button * { color:#fff !important; -webkit-text-fill-color:#fff !important; }
.stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover { filter: brightness(1.08); }

/* ---- hero ---- */
.hero { background: linear-gradient(120deg, #0B2545 0%, #0E7C86 100%); border-radius: 20px; padding: 26px 32px;
        margin-bottom: 18px; box-shadow: 0 8px 24px rgba(11,37,69,.25); }
.hero h1, .hero h1 *, .hero h1 span { color: #fff !important; -webkit-text-fill-color: #fff !important; margin: 0; font-size: 2.1rem; }
.hero p, .hero p * { color: #DCEFF2 !important; -webkit-text-fill-color: #DCEFF2 !important; margin: 6px 0 0 0; font-size: 1.02rem; }

/* ---- cards ---- */
.card { background: #fff; border: 1px solid #DCE4EE; border-radius: 16px; padding: 16px 18px; margin-bottom: 14px;
        box-shadow: 0 2px 8px rgba(16,24,40,.05); color:#111827; }
.card h4 { margin: 0 0 6px 0; color:#0B2545; }
.card p { margin: 2px 0; color:#1F2937; }
.kpi { background:#fff; border:1px solid #DCE4EE; border-radius:16px; padding:14px 16px; box-shadow:0 2px 8px rgba(16,24,40,.05); height:100%; }
.kpi .lbl { font-size:.78rem; text-transform:uppercase; letter-spacing:.06em; color:#5B6B7F !important; font-weight:700; }
.kpi .val { font-size:1.55rem; font-weight:800; color:#0B2545 !important; margin-top:2px; }
.kpi .sub { font-size:.82rem; color:#5B6B7F !important; }
.pill { display:inline-block; padding:3px 11px; border-radius:999px; font-size:.78rem; font-weight:700; margin-right:6px; }
.pill.green { background:#D9F5E5; color:#0B5B2E !important; } .pill.amber { background:#FFF0CC; color:#7A4B00 !important; }
.pill.red { background:#FFDADA; color:#8A1212 !important; } .pill.blue { background:#DCEBFA; color:#0B3F7A !important; }
.pill.gray { background:#E8EDF3; color:#2B3A4D !important; }
.bar-wrap { background:#E8EDF3; border-radius:999px; height:12px; overflow:hidden; }
.bar { height:12px; border-radius:999px; background:linear-gradient(90deg,#0E7C86,#35A7B0); }
.bar.over { background:linear-gradient(90deg,#D64545,#F08080); }
.barrow { margin:10px 0; } .barrow .t { display:flex; justify-content:space-between; font-size:.9rem; margin-bottom:4px; color:#111827; }
.day-head { background:linear-gradient(90deg,#0E7C86,#0B5D75); border-radius:14px 14px 0 0; padding:10px 16px; }
.day-head, .day-head * { color:#fff !important; } .day-head b { font-size:1.05rem; }
.day-body { background:#fff; border:1px solid #DCE4EE; border-top:0; border-radius:0 0 14px 14px; padding:10px 16px 6px 16px; margin-bottom:14px; }
.stop { border-left:4px solid #0E7C86; padding:4px 0 4px 12px; margin:10px 0; }
.stop b { color:#0B2545; } .stop small { color:#4B5B70 !important; }
.note { background:#EEF6FF; border-left:4px solid #3B82F6; padding:10px 14px; border-radius:8px; margin:8px 0; color:#10305A; }
.warn { background:#FFF7E0; border-left:4px solid #F59E0B; padding:10px 14px; border-radius:8px; margin:8px 0; color:#5C3B00; }
.stTabs [data-baseweb="tab-list"] { gap: 6px; }
.stTabs [data-baseweb="tab"] { background:#fff; border-radius:10px 10px 0 0; padding:8px 16px; border:1px solid #DCE4EE; }
.stTabs [data-baseweb="tab"] p { color:#0B2545 !important; font-weight:600; }
.stTabs [aria-selected="true"] { background:#0E7C86 !important; }
.stTabs [aria-selected="true"] p { color:#fff !important; }
[data-testid="stDataFrame"] { background:#fff; }
@media (max-width: 800px) { .hero h1 { font-size:1.5rem; } .kpi .val { font-size:1.2rem; } .block-container{padding-left:.8rem;padding-right:.8rem;} }
</style>
"""
