"""Manhattan coffee shop inspection explorer.

CS 230 final project. 

Lawrence DeLory, Section 5
manhattan_coffee_shop_violations
https://coffee-shop-explorer-8aqswvcvurzdekhzjytjbh.streamlit.app/
This app helps visualize the violations recorded in coffee shops throughout Manhattan
The target audience is any hopeful coffee shop owner who wants
to know what to look out for when setting up shop and what the competition
looks like depending on the area using ZIP codes.
LLM used: Claude (It did help with planning)
Data: NYC Department of Health restaurant inspection
results (most recent inspection per shop, one row per violation)

#[DEPLOY] Deployed on Streamlit Community Cloud from a GitHub repo that holds
app.py, the CSV, requirements.txt and .streamlit/config.toml. Followed instructions to deploy and had
to make a github account and streamlit account and link them.
Link: https://coffee-shop-explorer-8aqswvcvurzdekhzjytjbh.streamlit.app/
Run with: streamlit run app.py.
"""
import re
from pathlib import Path

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

# =====================================================================
# SETTINGS: everything you'll want to tweak lives in this block
# =====================================================================
DATA_FILE = Path(__file__).parent / "manhattan_coffee_shop_violations.csv"
CHAIN_MIN_LOCATIONS = 3  # a shop name with this many locations or more = chain
DEFAULT_ZIP_COUNT = 3    # how many ZIPs are preselected in the sidebar

# Colors (the page CSS reads these too, so change a color once, here)
PALETTE = {
    "cream": "#F6EFE6",
    "oat": "#FBF7F1",
    "latte": "#EADFCF",
    "line": "#D9C7AE",
    "espresso": "#3B2A20",
    "mocha": "#8B6B4E",
    "terracotta": "#B5532E",
    "sage": "#7A8F6B",
    "mustard": "#D9A441",
}

# All visible wording in one place: this is where you add your own voice
COPY = {
    "page_title": "Grounds for Concern",
    "kicker": "☕ Pre-opening research for hopeful café owners",
    "title": "Grounds for Concern",
    "tagline": (
        "What actually goes wrong inside Manhattan coffee shops, straight from "
        "NYC health inspections. Know the risks before you sign the lease."
    ),
    "sidebar_title": "Your filters",
    "q1_header": "Where are the shops, and how did they grade?",
    "q2_header": "What do inspectors write up most?",
    "q2_caption": "Counted by number of shops, so a shop with five of the same violation still counts once.",
    "q3_header": "Which ZIP codes run the cleanest shops?",
    "q3_caption": "Small ZIPs can look extreme by luck, so use the slider to require a minimum number of shops.",
    "warn_no_zip": "Pick at least one ZIP code in the sidebar.",
    "warn_no_grade": "Pick at least one letter grade.",
    "warn_no_match": "No shops match those choices. Try more ZIP codes, more grades, or a different search.",
    "warn_no_violations": "No violations found for those choices.",
    "warn_q3_small": "Not enough ZIP codes with data for this ranking. Loosen the sidebar filters.",
    "warn_q3_min": "No ZIP codes have that many shops. Try a smaller minimum.",
    "footer": "Data: NYC Department of Health restaurant inspection results. Each shop shows its most recent inspection.",
}

# #[DICT_DRIVEN] IDENTIFY & EXPLAIN grade -> label and map color. The map, the legend, the
# multiselect labels and the tooltips are all built from this dictionary.
# trace the key "B" to the screen (dot color, legend chip, dropdown label).
GRADE_INFO = {
    "A": {"label": "Grade A", "color": [95, 133, 92]},
    "B": {"label": "Grade B", "color": [226, 168, 59]},
    "C": {"label": "Grade C", "color": [194, 90, 60]},
    "N": {"label": "Not yet graded", "color": [130, 108, 160]},
    "Z": {"label": "Grade pending", "color": [160, 150, 140]},
    "None": {"label": "No grade on record", "color": [90, 75, 65]},
}

METRICS = {
    "Average inspection score (lower is better)": {
        "value": "avg_score",
        "count": "scored_shops",
        "ascending": True,
        "color": PALETTE["sage"],
        "x_title": "Average score",
        "format": ".1f",
        "tooltip": {"scored_shops": "Shops with a score"},
    },
    "Share of shops with a Grade A (higher is better)": {
        "value": "pct_grade_a",
        "count": "graded_shops",
        "ascending": False,
        "color": PALETTE["mustard"],
        "x_title": "% of letter-graded shops with an A",
        "format": ".0f",
        "tooltip": {"graded_shops": "Letter-graded shops"},
    },
}

OWNERSHIP_OPTIONS = ["All shops", "Independent only", "Chains only"]

TEXT_FIXES = {
    "\u00c2\u00b0": "\u00b0",            # Â°  ->  °   (so "Â°F" becomes "°F")
    "\u00c2\u00ba": "\u00ba",            # Âº  ->  º
    "\u00e2\u20ac\u2122": "\u2019",      # â€™ ->  ’
    "\u00e2\u20ac\u0153": "\u201c",      # â€œ ->  “
    "\u00e2\u20ac\u009d": "\u201d",      # â€  ->  ”
    "\u00e2\u20ac\u02dc": "\u2018",      # â€˜ ->  ‘
    "\u00c3\u2030": "\u00c9",            # Ã‰  ->  É
}

# CSS for the coffee-shop look. Colors come from PALETTE via CSS variables.
CSS = """
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=DM+Sans:wght@400;500;700&display=swap');

html, body, .stApp, [data-testid="stSidebar"] { font-family: 'DM Sans', sans-serif; color: var(--espresso); }
.stApp { background: var(--cream); }
h1, h2, h3, h4 { font-family: 'Fraunces', Georgia, serif !important; color: var(--espresso) !important; letter-spacing: -0.01em; }
.block-container { padding-top: 2rem; max-width: 1150px; }

[data-testid="stSidebar"] { background: var(--latte); border-right: 2px dashed var(--line); }

.hero { background: var(--oat); border: 2px solid var(--espresso); border-radius: 22px;
        padding: 26px 32px; margin-bottom: 22px; box-shadow: 6px 6px 0 var(--terracotta); }
.hero .kicker { font-size: 0.85rem; letter-spacing: 0.12em; text-transform: uppercase; color: var(--mocha); font-weight: 700; }
.hero h1 { font-size: 3rem; margin: 6px 0 8px 0; padding: 0; }
.hero p { font-size: 1.1rem; color: var(--espresso); margin: 0; max-width: 46rem; }

[data-testid="stMetric"] { background: var(--oat); border: 1.5px solid var(--line); border-radius: 18px;
                           padding: 14px 18px; box-shadow: 3px 3px 0 var(--line); }
[data-testid="stMetricValue"] { font-family: 'Fraunces', Georgia, serif; color: var(--terracotta); }

.stTabs [data-baseweb="tab-list"] { gap: 8px; border-bottom: none; }
.stTabs [data-baseweb="tab"] { background: var(--latte); border-radius: 999px; padding: 6px 20px; height: auto; }
.stTabs [aria-selected="true"] { background: var(--terracotta); }
.stTabs [aria-selected="true"], .stTabs [aria-selected="true"] p { color: #FFFFFF !important; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

.legend { display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 12px 0; }
.chip { background: var(--oat); border: 1.5px solid var(--line); border-radius: 999px;
        padding: 3px 12px 3px 8px; font-size: 0.85rem; display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 12px; height: 12px; border-radius: 50%; display: inline-block; border: 1px solid var(--espresso); }
"""


# =====================================================================
# HELPER FUNCTIONS
# =====================================================================
def rgb_to_hex(rgb):
    """[95, 133, 92] -> '#5f855c' (the legend needs hex, the map needs RGB)."""
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def grade_info(grade):
    """Look up a grade, falling back to 'No grade on record' for surprises."""
    return GRADE_INFO.get(grade, GRADE_INFO["None"])


def clean_text(series):
    """Repair encoding junk using TEXT_FIXES, then trim stray spaces."""
    cleaned = series
    for broken, fixed in TEXT_FIXES.items():
        cleaned = cleaned.str.replace(broken, fixed, regex=False)
    return cleaned.str.strip()


def brand_key(name):
    """Boil a shop name down to a brand so chain locations group together.

    'STARBUCKS #20679', 'STARBUCKS (7427)' and 'STARBUCKS COFFEE' all become
    'STARBUCKS'.
    """
    key = re.split(r"[#(]", str(name).upper())[0]
    key = re.sub(r"[^A-Z0-9 ]", " ", key)
    key = re.sub(r"\s+", " ", key).strip()
    key = re.sub(r"\s\d+$", "", key)  # trailing store numbers
    words = key.split()
    while len(words) > 1 and words[-1] in {"COFFEE", "COMPANY", "CO"}:
        words.pop()
    return " ".join(words)


#[STR_CLEAN] REVISE / REWRITE – I had AI explain re.split() to me so I could rewrite and revise the original code because it suggested this more advanced technique.

# 1. Turns a long violation sentence into a short chart label. This replaces use of .split("."), [0], [:60]
# 2. This makes the chart more digestible and easier to see with smaller labels.
# 3. Example: A 142-character violation comes out as Food contact surface not properly washed, rinsed and sanitiz…, and a short one comes back unchanged
def short_label(text, limit=60):
    """Friendly chart label: first sentence only, cut to `limit` characters."""
    first = re.split(r"[.;]", str(text))[0].strip()
    if len(first) <= limit:
        return first
    return first[:limit].rsplit(" ", 1)[0].rstrip(",") + "…"


@st.cache_data
def load_data():
    df = pd.read_csv(DATA_FILE)

    # fix broken characters in the two text columns
    df["violation_description"] = clean_text(df["violation_description"])
    df["dba"] = clean_text(df["dba"])

    # Drop rows with no ZIP, then turn 10001.0 into "10001"
    df = df.dropna(subset=["zipcode"])
    df["zipcode"] = df["zipcode"].astype(int).astype(str)

    # Blank grades get their own key so dictionary lookups never fail
    df["grade"] = df["grade"].fillna("None")

    # Street address for tooltips and the shop list
    df["address"] = (
        df["building"].fillna("").astype(str).str.strip()
        + " "
        + df["street"].fillna("").astype(str).str.strip().str.title()
    ).str.strip()

    # Chain flag: the same brand appears at CHAIN_MIN_LOCATIONS or more shops
    df["brand"] = df["dba"].map(brand_key)reuse
    brand_sizes = df.drop_duplicates("camis")["brand"].value_counts()
    df["is_chain"] = df["brand"].map(brand_sizes) >= CHAIN_MIN_LOCATIONS
    return df


# #[REUSE_FUNC] One filter function with default parameters, used by Q1, Q2
# and Q3. Every filter is optional: leave it at its default and it is skipped.
def apply_filters(data, zips=None, grades=None, ownership="All shops", name_query=""):
    out = data
    if zips is not None:
        out = out[out["zipcode"].isin(zips)]
    if grades is not None:
        out = out[out["grade"].isin(grades)]
    if ownership == "Independent only":
        out = out[~out["is_chain"]]
    elif ownership == "Chains only":
        out = out[out["is_chain"]]
    if name_query.strip():
        out = out[out["dba"].str.contains(name_query.strip(), case=False, regex=False, na=False)]
    return out


def zip_summary(shop_data):
    """One row per ZIP: average score and share of letter-graded shops with an A."""
    scored = shop_data.dropna(subset=["score"])
    graded = shop_data[shop_data["grade"].isin(["A", "B", "C"])]
    avg = scored.groupby("zipcode").agg(
        avg_score=("score", "mean"), scored_shops=("camis", "count")
    )
    pct = graded.groupby("zipcode").agg(
        pct_grade_a=("grade", lambda g: (g == "A").mean() * 100),
        graded_shops=("camis", "count"),
    )
    summary = avg.join(pct, how="outer").reset_index()
    summary[["scored_shops", "graded_shops"]] = (
        summary[["scored_shops", "graded_shops"]].fillna(0).astype(int)
    )
    summary["avg_score"] = summary["avg_score"].round(1)
    summary["pct_grade_a"] = summary["pct_grade_a"].round(0)
    return summary


# #[REUSE_FUNC] AUGMENT One bar chart function with default parameters, used by Q2 and Q3.
# Builds the bar chart to display data with accurate labels and visualizations, added default parameters like chart_title which adds a helpful title when changed.
def make_bar_chart(data, category, value, color=PALETTE["terracotta"], ascending=False,
                   x_title=None, number_format=".0f", extra_tooltip=None,
                   category_title="Name", chart_title=""):
    sort_order = "x" if ascending else "-x"
    x_title = x_title or value
    tooltip = {category: category_title, value: x_title}
    tooltip.update(extra_tooltip or {})
    tips = [alt.Tooltip(field, title=title) for field, title in tooltip.items()]

    bars = (
        alt.Chart(data)
        .mark_bar(color=color, cornerRadiusEnd=5)
        .encode(
            x=alt.X(f"{value}:Q", title=x_title),
            y=alt.Y(f"{category}:N", sort=sort_order, title=None,
                    axis=alt.Axis(labelLimit=420)),
            tooltip=tips,
        )
    )
    labels = bars.mark_text(align="left", dx=5, color=PALETTE["espresso"], font="DM Sans").encode(
        text=alt.Text(f"{value}:Q", format=number_format)
    )
    ink = PALETTE["espresso"]
    return (
        (bars + labels)
        .properties(height=max(220, 34 * len(data)), background=PALETTE["cream"], title=chart_title)
        .configure_axis(labelColor=ink, titleColor=ink, labelFont="DM Sans",
                        titleFont="DM Sans", gridColor=PALETTE["line"],
                        domainColor=PALETTE["line"])
        .configure_view(strokeWidth=0)
    )


def make_map(mapped):
    """PyDeck map of shops, colored by grade using GRADE_INFO."""
    data = mapped.copy()
    data["color"] = data["grade"].map(lambda g: grade_info(g)["color"])
    data["grade_label"] = data["grade"].map(lambda g: grade_info(g)["label"])
    data["score_text"] = data["score"].map(
        lambda s: "not available" if pd.isna(s) else str(int(s))
    )
    data = data[["dba", "address", "grade_label", "score_text", "latitude", "longitude", "color"]]

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=data,
        get_position=["longitude", "latitude"],
        get_fill_color="color",
        get_line_color=[59, 42, 32],
        stroked=True,
        line_width_min_pixels=1,
        get_radius=45,
        radius_min_pixels=5,
        radius_max_pixels=16,
        opacity=0.9,
        pickable=True,
    )
    view = pdk.ViewState(
        latitude=float(data["latitude"].mean()),
        longitude=float(data["longitude"].mean()),
        zoom=12,
    )
    return pdk.Deck(
        layers=[layer],
        initial_view_state=view,
        map_style="light",
        tooltip={
            "html": "<b>{dba}</b><br/>{address}<br/>{grade_label} | Score: {score_text}",
            "style": {"backgroundColor": PALETTE["espresso"], "color": PALETTE["cream"],
                      "fontFamily": "DM Sans, sans-serif", "borderRadius": "8px"},
        },
    )


def legend_html():
    chips = "".join(
        f'<span class="chip"><span class="dot" style="background:{rgb_to_hex(info["color"])}"></span>'
        f'{info["label"]}</span>'
        for info in GRADE_INFO.values()
    )
    return f'<div class="legend">{chips}</div>'


# ===================== PAGE =====================
st.set_page_config(page_title=COPY["page_title"], page_icon="☕", layout="wide")

root_vars = ":root{" + "".join(f"--{name}:{hex_};" for name, hex_ in PALETTE.items()) + "}"
st.markdown(f"<style>{root_vars}{CSS}</style>", unsafe_allow_html=True)

#[INPUT_CHECK] AUGMENT – Catches a file not found with the required try/except.

# 1. Checks for no ZIP, no grade, no matches or missing file.
# 2. This is a necessary check to make sure missing fields are handled without breaking the app.
# 3. User clears every ZIP, so this condition is true, so this message shows, and the map code never runs.
try:
    df = load_data()
except FileNotFoundError:
    st.error("Data file is missing")
    st.stop()

# One row per shop, for Q1 (map) and Q3 (ZIP ranking)
shops = df.drop_duplicates(subset="camis").copy()

# ---------- Header ----------
st.markdown(
    f'<div class="hero"><div class="kicker">{COPY["kicker"]}</div>'
    f'<h1>{COPY["title"]}</h1><p>{COPY["tagline"]}</p></div>',
    unsafe_allow_html=True,
)

# ---------- Sidebar: filters shared by all three questions ----------
all_zips = sorted(shops["zipcode"].unique())
st.sidebar.header(COPY["sidebar_title"])
zips = st.sidebar.multiselect("ZIP codes", all_zips, default=all_zips[:DEFAULT_ZIP_COUNT])
ownership = st.sidebar.radio("Shop type", OWNERSHIP_OPTIONS)
name_query = st.sidebar.text_input("Search by shop name", placeholder="e.g. blue bottle")
st.sidebar.caption(
    f"A name with {CHAIN_MIN_LOCATIONS}+ locations counts as a chain. Q3 ranks every ZIP, "
    "so it uses the shop type and name filters but not the ZIP picker."
)

# ---------- Summary cards ----------
selected = apply_filters(shops, zips, ownership=ownership, name_query=name_query)
letter_graded = selected[selected["grade"].isin(["A", "B", "C"])]
card1, card2, card3 = st.columns(3)
card1.metric("Shops in view", f"{len(selected):,}")
card2.metric(
    "Graded A (of letter-graded)",
    f"{(letter_graded['grade'] == 'A').mean() * 100:.0f}%" if len(letter_graded) else "n/a",
)
card3.metric(
    "Average inspection score",
    f"{selected['score'].mean():.1f}" if selected["score"].notna().any() else "n/a",
    help="Lower is better.",
)

st.info("Each shop shows only its latest inspection. Starbucks is a big share of all shops. Small ZIPs can look extreme. Many shops have no grade.")
tab1, tab2, tab3 = st.tabs(["Map", "Violations", "ZIP ranking"])

# ---------- Question 1: where are the shops? ----------
with tab1:
    st.header(COPY["q1_header"])
    grades = st.multiselect(
        "Letter grades",
        list(GRADE_INFO.keys()),
        default=["A", "B", "C"],
        format_func=lambda g: GRADE_INFO[g]["label"],
    )
    st.markdown(legend_html(), unsafe_allow_html=True)

    filtered = apply_filters(shops, zips, grades, ownership, name_query)

    # #[INPUT_CHECK] empty selections and ZIPs/grades with no results
    if not zips:
        st.warning(COPY["warn_no_zip"])
    elif not grades:
        st.warning(COPY["warn_no_grade"])
    elif filtered.empty:
        st.warning(COPY["warn_no_match"])
    else:
        mapped = filtered[filtered["latitude"].notna() & (filtered["latitude"] != 0)]
        st.pydeck_chart(make_map(mapped))
        st.caption(f"{len(mapped)} shops shown on the map.")
        with st.expander("See the shop list"):
            table = filtered[["dba", "address", "zipcode", "grade", "score"]].rename(
                columns={"dba": "Shop", "address": "Address", "zipcode": "ZIP",
                         "grade": "Grade", "score": "Score"}
            )
            st.dataframe(table, hide_index=True)

# ---------- Question 2: most common violations ----------
with tab2:
    st.header(COPY["q2_header"])
    st.caption(COPY["q2_caption"])
    flag_choice = st.radio("Violation type", ["Critical", "Not Critical", "Both"], horizontal=True)
    show_as = st.radio("Show as", ["Number of shops", "% of shops"], horizontal=True)

    scope = apply_filters(df, zips, ownership=ownership, name_query=name_query)
    total_shops = scope["camis"].nunique()
    violations = scope[scope["violation_description"].notna()]
    if flag_choice != "Both":
        violations = violations[violations["critical_flag"] == flag_choice]

    # #[INPUT_CHECK]
    if not zips:
        st.warning(COPY["warn_no_zip"])
    elif violations.empty:
        st.warning(COPY["warn_no_violations"])
    else:
        top = (
            violations.groupby("violation_description")["camis"]
            .nunique()
            .nlargest(10)
            .reset_index(name="shops")
        )
        top["pct_of_shops"] = (top["shops"] / total_shops * 100).round(1)
        top["violation"] = [
            f"{rank}. {short_label(text)}"
            for rank, text in enumerate(top["violation_description"], start=1)
        ]
        if show_as == "% of shops":
            value, x_title, fmt = "pct_of_shops", "% of shops with this violation", ".1f"
            extra = {"shops": "Number of shops", "violation_description": "Full description"}
        else:
            value, x_title, fmt = "shops", "Number of shops", ".0f"
            extra = {"pct_of_shops": "% of shops", "violation_description": "Full description"}
        st.altair_chart(
            make_bar_chart(top, "violation", value, x_title=x_title,
                           number_format=fmt, extra_tooltip=extra,
                           category_title="Violation", chart_title="Most Common Violations"),
            theme=None,
        )
        st.caption(f"Based on {total_shops} shops in view. Hover a bar for the full description.")

# ---------- Question 3: which ZIPs run the cleanest shops? ----------
with tab3:
    st.header(COPY["q3_header"])
    st.caption(COPY["q3_caption"])
    metric_name = st.selectbox("Rank ZIP codes by", list(METRICS.keys()))
    metric = METRICS[metric_name]

    # zips is left at its default (None), so every ZIP is ranked
    summary = zip_summary(apply_filters(shops, ownership=ownership, name_query=name_query))
    max_shops = int(summary[metric["count"]].max()) if not summary.empty else 0

    # #[INPUT_CHECK]
    if max_shops < 2:
        st.warning(COPY["warn_q3_small"])
    else:
        min_shops = st.slider("Minimum number of shops in a ZIP", 1, max_shops, min(5, max_shops))
        ranked = summary[summary[metric["count"]] >= min_shops].dropna(subset=[metric["value"]])
        ranked = ranked.sort_values(
            [metric["value"], metric["count"]], ascending=[metric["ascending"], False]
        ).head(15)
        if ranked.empty:
            st.warning(COPY["warn_q3_min"])
        else:
            st.altair_chart(
                make_bar_chart(
                    ranked, "zipcode", metric["value"],
                    color=metric["color"], ascending=metric["ascending"],
                    x_title=metric["x_title"], number_format=metric["format"],
                    extra_tooltip=metric["tooltip"], category_title="ZIP code",
                    chart_title="Which ZIP Runs The Cleanest Shops"
                ),
                theme=None,
            )
            st.caption(f"Showing the best {len(ranked)} ZIP codes with at least {min_shops} shops.")

st.divider()
st.caption(COPY["footer"])
