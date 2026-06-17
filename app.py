from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components


st.set_page_config(
    page_title="World Cup 2026 Monitor",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
SCOREBOARD_URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard"
STANDINGS_URL = "https://site.api.espn.com/apis/v2/sports/soccer/fifa.world/standings"
TEAM_RATINGS = {
    "Argentina": 93,
    "France": 94,
    "Brazil": 93,
    "Spain": 92,
    "England": 91,
    "Portugal": 89,
    "Germany": 88,
    "Netherlands": 87,
    "Belgium": 86,
    "Uruguay": 86,
    "Colombia": 85,
    "Croatia": 85,
    "Morocco": 84,
    "Switzerland": 83,
    "Japan": 83,
    "Senegal": 82,
    "Mexico": 82,
    "United States": 82,
    "South Korea": 81,
    "Ecuador": 80,
    "Austria": 80,
    "Türkiye": 80,
    "Norway": 79,
    "Canada": 79,
    "Australia": 79,
    "Iran": 78,
    "Ghana": 78,
    "Ivory Coast": 78,
    "Scotland": 78,
    "Czechia": 77,
    "Paraguay": 77,
    "Saudi Arabia": 76,
    "Tunisia": 76,
    "Algeria": 76,
    "Egypt": 76,
    "South Africa": 75,
    "Panama": 75,
    "Qatar": 75,
    "Bosnia-Herzegovina": 75,
    "Iraq": 74,
    "Uzbekistan": 74,
    "Congo DR": 74,
    "New Zealand": 73,
    "Jordan": 72,
    "Cape Verde": 72,
    "Haiti": 71,
    "Curaçao": 71,
    "Sweden": 84,
    "Prancis": 94,
    "Brasil": 93,
    "Spanyol": 92,
    "Inggris": 91,
    "Jerman": 88,
    "Belanda": 87,
    "Maroko": 84,
    "Jepang": 83,
    "Meksiko": 82,
    "Kanada": 79,
    "Swiss": 83,
    "Korea Selatan": 81,
    "Kolombia": 85,
    "Ekuador": 80,
}


@st.cache_data
def load_local_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    matches = pd.read_csv(DATA_DIR / "matches.csv", parse_dates=["date"])
    teams = pd.read_csv(DATA_DIR / "teams.csv")
    return matches, teams


def _get_json(url: str, params: dict[str, str | int]) -> dict:
    response = requests.get(
        url,
        params=params,
        headers={"User-Agent": "World-Cup-2026-Monitor/1.0"},
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


@st.cache_data(ttl=60, show_spinner=False)
def load_espn_matches() -> pd.DataFrame:
    payload = _get_json(
        SCOREBOARD_URL,
        {"dates": "20260611-20260719", "limit": 200},
    )
    rows = []
    for event in payload.get("events", []):
        competition = event["competitions"][0]
        competitors = {item["homeAway"]: item for item in competition["competitors"]}
        home = competitors["home"]
        away = competitors["away"]
        status = competition["status"]
        state = status["type"]["state"]
        stage = competition.get("altGameNote") or event.get("season", {}).get("slug", "")
        group = stage.rsplit("Group ", 1)[-1] if "Group " in stage else stage.replace("FIFA World Cup, ", "")
        rows.append(
            {
                "date": pd.to_datetime(event["date"], utc=True),
                "group": group,
                "home_team": home["team"]["displayName"],
                "away_team": away["team"]["displayName"],
                "home_score": float(home["score"]) if state != "pre" else np.nan,
                "away_score": float(away["score"]) if state != "pre" else np.nan,
                "status": {"post": "finished", "in": "live", "pre": "upcoming"}.get(state, "upcoming"),
                "clock": status.get("displayClock", ""),
                "status_detail": status.get("type", {}).get("detail", ""),
                "status_short_detail": status.get("type", {}).get("shortDetail", ""),
                "venue": competition.get("venue", {}).get("fullName", ""),
            }
        )
    if len(rows) != 104:
        raise ValueError(f"Feed ESPN hanya mengembalikan {len(rows)} dari 104 pertandingan")
    return pd.DataFrame(rows)


@st.cache_data(ttl=3600, show_spinner=False)
def load_espn_standings() -> pd.DataFrame:
    payload = _get_json(STANDINGS_URL, {"season": 2026})
    rows = []
    for group in payload.get("children", []):
        group_name = group["name"].replace("Group ", "")
        for entry in group.get("standings", {}).get("entries", []):
            stats = {stat["name"]: stat.get("value", 0) for stat in entry["stats"]}
            rows.append(
                {
                    "group": group_name,
                    "team": entry["team"]["displayName"],
                    "played": int(stats.get("gamesPlayed", 0)),
                    "won": int(stats.get("wins", 0)),
                    "drawn": int(stats.get("ties", 0)),
                    "lost": int(stats.get("losses", 0)),
                    "goal_difference": int(stats.get("pointDifferential", 0)),
                    "points": int(stats.get("points", 0)),
                }
            )
    if not rows:
        raise ValueError("Feed klasemen ESPN kosong")
    return pd.DataFrame(rows)


def load_dashboard_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, bool, str]:
    fallback_matches, model_teams = load_local_data()
    try:
        return load_espn_matches(), load_espn_standings(), model_teams, True, "ESPN"
    except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
        fallback_standings = model_teams[
            ["group", "team", "played", "won", "drawn", "lost", "goal_difference", "points"]
        ].copy()
        return fallback_matches, fallback_standings, model_teams, False, str(exc)


def calculate_predictions(teams: pd.DataFrame, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    result = teams.copy()
    result["model_score"] = (
        result["rating"] * 0.40
        + result["recent_form"] * 0.25
        + result["squad_depth"] * 0.20
        + result["path_advantage"] * 0.15
        + rng.normal(0, 1.2, len(result))
    )
    temperature = 8.5
    exp_scores = np.exp((result["model_score"] - result["model_score"].max()) / temperature)
    result["champion_probability"] = exp_scores / exp_scores.sum() * 100
    return result.sort_values("champion_probability", ascending=False).reset_index(drop=True)


def _stable_seed(*parts: object) -> int:
    digest = sha256("|".join(str(part) for part in parts).encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def _outcome(home_score: float, away_score: float) -> str:
    if home_score > away_score:
        return "Home"
    if home_score < away_score:
        return "Away"
    return "Draw"


def _prediction_ready(home_team: str, away_team: str) -> bool:
    placeholder_words = ("Winner", "Runner-up", "Semifinal", "Quarterfinal", "Round")
    return not any(word in f"{home_team} {away_team}" for word in placeholder_words)


def calculate_score_predictions(matches: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, match in matches.iterrows():
        ready = _prediction_ready(match["home_team"], match["away_team"])
        if ready:
            home_rating = TEAM_RATINGS.get(match["home_team"], 76)
            away_rating = TEAM_RATINGS.get(match["away_team"], 76)
            rating_gap = home_rating - away_rating
            rng = np.random.default_rng(_stable_seed(match["date"], match["home_team"], match["away_team"]))
            home_xg = np.clip(1.25 + rating_gap / 45 + rng.normal(0, 0.18), 0.15, 3.6)
            away_xg = np.clip(1.15 - rating_gap / 50 + rng.normal(0, 0.18), 0.15, 3.4)
            predicted_home = int(np.clip(round(home_xg), 0, 5))
            predicted_away = int(np.clip(round(away_xg), 0, 5))
            predicted_score = f"{predicted_home} - {predicted_away}"
        else:
            predicted_home = np.nan
            predicted_away = np.nan
            predicted_score = "Menunggu tim"

        finished = match["status"] == "finished" and pd.notna(match["home_score"]) and pd.notna(match["away_score"])
        actual_score = (
            f"{int(match['home_score'])} - {int(match['away_score'])}"
            if finished
            else "-"
        )
        exact_score = (
            bool(finished and ready and predicted_home == int(match["home_score"]) and predicted_away == int(match["away_score"]))
            if ready
            else False
        )
        outcome_match = (
            bool(finished and ready and _outcome(predicted_home, predicted_away) == _outcome(match["home_score"], match["away_score"]))
            if ready
            else False
        )
        goal_error = (
            abs(predicted_home - int(match["home_score"])) + abs(predicted_away - int(match["away_score"]))
            if finished and ready
            else np.nan
        )
        rows.append(
            {
                **match.to_dict(),
                "predicted_home_score": predicted_home,
                "predicted_away_score": predicted_away,
                "predicted_score": predicted_score,
                "actual_score": actual_score,
                "exact_score": exact_score,
                "outcome_match": outcome_match,
                "goal_error": goal_error,
                "prediction_status": "Siap dibandingkan" if finished and ready else ("Prediksi tersedia" if ready else "Menunggu peserta"),
            }
        )
    return pd.DataFrame(rows)


def status_label(status: str) -> str:
    return {"finished": "Selesai", "live": "Live", "upcoming": "Akan datang"}.get(status, status)


def match_status_text(match: pd.Series, include_date: bool = False) -> str:
    if match["status"] == "live":
        clock = str(match.get("clock", "") or match.get("status_short_detail", "") or "").strip()
        return f"Live · {clock}" if clock else "Live"
    if include_date and pd.notna(match["date"]):
        return f"{status_label(match['status'])}<br>{match['date'].strftime('%d %b')}"
    return status_label(match["status"])


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@500;600;700;800&display=swap');
        :root { --navy:#101b31; --lime:#c8f33d; --orange:#ff7247; --paper:#f3f4ef; }
        .stApp { background: radial-gradient(circle at 80% 0%, #e4efc6 0, transparent 25%), #f3f4ef; }
        html, body, [class*="css"] { font-family: 'Manrope', sans-serif; color: var(--navy); }
        [data-testid="stSidebar"] { background: #101b31; }
        [data-testid="stSidebar"] * { color: #f8f8f3; }
        [data-testid="stMetric"] { background: rgba(255,255,255,.82); border: 1px solid rgba(16,27,49,.1); padding: 18px; border-radius: 16px; box-shadow: 0 12px 35px rgba(16,27,49,.06); }
        [data-testid="stMetricLabel"] { text-transform: uppercase; letter-spacing: .08em; font-size: .68rem; }
        [data-testid="stMetricValue"] { font-weight: 800; letter-spacing: -.04em; }
        .hero { padding: 26px 0 20px; }
        .eyebrow { color: var(--orange); font-size:.7rem; letter-spacing:.16em; font-weight:800; }
        .hero h1 { font-size:clamp(2.6rem,6vw,5.8rem); line-height:.92; letter-spacing:-.075em; margin:.3rem 0 1rem; }
        .hero h1 span { color:transparent; -webkit-text-stroke:1.5px var(--navy); }
        .hero p { color:#6e7582; max-width:720px; }
        .demo-note { border:1px dashed rgba(16,27,49,.2); background:rgba(255,255,255,.45); border-radius:12px; padding:10px 14px; font-size:.76rem; color:#687080; }
        .match-card { display:grid; grid-template-columns:80px 1fr 80px 1fr 80px; align-items:center; background:rgba(255,255,255,.78); border:1px solid rgba(16,27,49,.09); border-radius:13px; padding:14px 16px; margin:8px 0; }
        .match-card .status { font-size:.68rem; font-weight:800; text-transform:uppercase; color:#737985; }
        .match-card .live { color:var(--orange); }
        .match-card .team { font-size:.86rem; font-weight:700; }
        .match-card .away { text-align:right; }
        .match-card .score { text-align:center; font-size:1.25rem; font-weight:800; }
        .match-card .group { text-align:right; font-size:.68rem; color:#7a808a; }
        .leader { background:var(--navy); color:white; padding:20px; border-radius:16px; margin-bottom:12px; }
        .leader small { color:#aab1bd; text-transform:uppercase; letter-spacing:.12em; }
        .leader strong { display:block; font-size:1.6rem; margin-top:6px; }
        .leader b { color:var(--lime); }
        div[data-testid="stDataFrame"] { border:1px solid rgba(16,27,49,.1); border-radius:14px; overflow:hidden; }
        .stButton > button { border-radius:10px; border:0; background:var(--navy); color:white; font-weight:700; }
        .stButton > button:hover { background:#273650; color:var(--lime); }
        @media(max-width:700px){.match-card{grid-template-columns:55px 1fr 55px 1fr}.match-card .group{display:none}.match-card{padding:11px 8px}.match-card .team{font-size:.7rem}}
        </style>
        """,
        unsafe_allow_html=True,
    )


matches, standings, teams, data_is_live, source_message = load_dashboard_data()
inject_styles()
has_live_matches = bool((matches["status"] == "live").any())

if "simulation_seed" not in st.session_state:
    st.session_state.simulation_seed = 2026

with st.sidebar:
    st.title("WC PULSE 2026")
    st.caption("Tournament Intelligence")
    st.divider()
    page = st.radio(
        "Navigasi",
        ["Overview", "Pertandingan", "Klasemen", "Prediksi Skor", "Prediksi Juara", "Metodologi"],
        label_visibility="collapsed",
    )
    st.divider()
    confederations = ["Semua"] + sorted(teams["confederation"].unique().tolist())
    selected_confederation = st.selectbox("Konfederasi", confederations)
    group_options = sorted(standings["group"].dropna().unique().tolist())
    selected_group = st.selectbox("Grup", ["Semua"] + group_options)
    if st.button("Perbarui data", width="stretch"):
        st.cache_data.clear()
        st.rerun()
    if data_is_live and has_live_matches:
        st.caption("Live aktif · skor auto-refresh 60 detik")
    elif data_is_live:
        st.caption("Data pertandingan: ESPN · cache skor 60 detik")
    else:
        st.caption("Mode fallback: data lokal")

if data_is_live and has_live_matches:
    components.html(
        "<script>setTimeout(() => window.parent.location.reload(), 60000);</script>",
        height=0,
    )

filtered_teams = teams if selected_confederation == "Semua" else teams[teams["confederation"] == selected_confederation]
filtered_matches = matches.copy()
if selected_group != "Semua":
    filtered_matches = filtered_matches[filtered_matches["group"] == selected_group]

predictions = calculate_predictions(filtered_teams, st.session_state.simulation_seed)
score_predictions = calculate_score_predictions(matches)
filtered_score_predictions = score_predictions.copy()
if selected_group != "Semua":
    filtered_score_predictions = filtered_score_predictions[filtered_score_predictions["group"] == selected_group]
finished_predictions = score_predictions[
    (score_predictions["status"] == "finished")
    & score_predictions["goal_error"].notna()
]
finished = matches[matches["status"] == "finished"]
goals = int(finished[["home_score", "away_score"]].fillna(0).sum().sum())
progress = len(finished) / 104

st.markdown(
    """
    <div class="hero">
      <div class="eyebrow">UNITED 2026 · MONITORING & FORECAST</div>
      <h1>Jalan menuju<br><span>juara dunia.</span></h1>
      <p>Pantau progres turnamen, hasil pertandingan, klasemen grup, dan perubahan peluang juara dalam satu dashboard.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if page == "Overview":
    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("Progres turnamen", f"{progress:.0%}", f"{len(finished)} / 104 laga")
    col2.metric("Gol tercipta", goals, f"{goals / max(len(finished), 1):.2f} per laga")
    col3.metric("Tim peserta", 48, "3 negara tuan rumah")
    outcome_rate = finished_predictions["outcome_match"].mean() if not finished_predictions.empty else 0
    col4.metric("Akurasi outcome", f"{outcome_rate:.0%}", f"{len(finished_predictions)} laga dinilai")
    col5.metric("Favorit model", predictions.iloc[0]["team"], f"{predictions.iloc[0]['champion_probability']:.1f}%")
    st.progress(progress, text="Progres pertandingan selesai")

    left, right = st.columns([1.55, 1])
    with left:
        st.subheader("Pertandingan terbaru")
        live_matches = matches[matches["status"] == "live"].sort_values("date")
        latest_results = matches[matches["status"] == "finished"].sort_values("date", ascending=False)
        next_matches = matches[matches["status"] == "upcoming"].sort_values("date")
        overview_matches = pd.concat([live_matches, latest_results, next_matches]).head(5)
        for _, match in overview_matches.iterrows():
            score = "–" if pd.isna(match["home_score"]) else f"{int(match['home_score'])} – {int(match['away_score'])}"
            live_class = " live" if match["status"] == "live" else ""
            status_text = match_status_text(match)
            st.markdown(
                f"""<div class="match-card"><div class="status{live_class}">{status_text}</div>
                <div class="team">{match['home_team']}</div><div class="score">{score}</div>
                <div class="team away">{match['away_team']}</div><div class="group">Grup {match['group']}</div></div>""",
                unsafe_allow_html=True,
            )
    with right:
        st.subheader("Top 5 peluang juara")
        chart_data = predictions.head(5).sort_values("champion_probability")
        fig = px.bar(
            chart_data,
            x="champion_probability",
            y="team",
            orientation="h",
            text=chart_data["champion_probability"].map(lambda value: f"{value:.1f}%"),
            color="champion_probability",
            color_continuous_scale=["#9ea6b4", "#c8f33d"],
        )
        fig.update_layout(height=350, margin=dict(l=0, r=5, t=5, b=0), coloraxis_showscale=False, xaxis_visible=False, yaxis_title=None, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        fig.update_traces(textposition="outside", marker_line_width=0)
        st.plotly_chart(fig, width="stretch")

elif page == "Pertandingan":
    st.subheader("Pusat Pertandingan")
    statuses = st.segmented_control("Status", ["Semua", "Live", "Selesai", "Akan datang"], default="Semua")
    status_map = {"Live": "live", "Selesai": "finished", "Akan datang": "upcoming"}
    displayed = filtered_matches if statuses == "Semua" else filtered_matches[filtered_matches["status"] == status_map[statuses]]
    displayed = displayed.sort_values("date", ascending=statuses == "Selesai")
    for _, match in displayed.iterrows():
        score = "–" if pd.isna(match["home_score"]) else f"{int(match['home_score'])} – {int(match['away_score'])}"
        live_class = " live" if match["status"] == "live" else ""
        status_text = match_status_text(match, include_date=True)
        st.markdown(
            f"""<div class="match-card"><div class="status{live_class}">{status_text}</div>
            <div class="team">{match['home_team']}</div><div class="score">{score}</div>
            <div class="team away">{match['away_team']}</div><div class="group">Grup {match['group']}</div></div>""",
            unsafe_allow_html=True,
        )

elif page == "Klasemen":
    st.subheader("Klasemen Fase Grup")
    selected_table_group = st.selectbox("Tampilkan grup", group_options)
    table = standings[standings["group"] == selected_table_group][["team", "played", "won", "drawn", "lost", "goal_difference", "points"]].copy()
    table.columns = ["Tim", "Main", "M", "S", "K", "SG", "Poin"]
    table = table.sort_values(["Poin", "SG"], ascending=False).reset_index(drop=True)
    table.index += 1
    st.dataframe(table, width="stretch")
    fig = px.scatter(
        teams,
        x="rating",
        y="recent_form",
        size="squad_depth",
        color="confederation",
        hover_name="team",
        title="Peta kekuatan peserta",
    )
    fig.update_layout(plot_bgcolor="rgba(255,255,255,.45)", paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, width="stretch")

elif page == "Prediksi Skor":
    st.subheader("Prediksi Skor & Evaluasi")
    st.write(
        "Prediksi skor dibuat deterministik dari rating kekuatan tim dan metadata fixture. "
        "Begitu ESPN menandai laga selesai, dashboard membandingkan prediksi dengan skor aktual."
    )
    evaluated = filtered_score_predictions[
        (filtered_score_predictions["status"] == "finished")
        & filtered_score_predictions["goal_error"].notna()
    ]
    exact_rate = evaluated["exact_score"].mean() if not evaluated.empty else 0
    outcome_rate = evaluated["outcome_match"].mean() if not evaluated.empty else 0
    avg_error = evaluated["goal_error"].mean() if not evaluated.empty else 0

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Laga dievaluasi", len(evaluated), "skor aktual tersedia")
    m2.metric("Tepat skor", f"{exact_rate:.0%}", f"{int(evaluated['exact_score'].sum()) if not evaluated.empty else 0} laga")
    m3.metric("Tepat outcome", f"{outcome_rate:.0%}", f"{int(evaluated['outcome_match'].sum()) if not evaluated.empty else 0} laga")
    m4.metric("Rata-rata error gol", f"{avg_error:.2f}", "total selisih gol")

    prediction_status = st.segmented_control(
        "Tampilan",
        ["Semua", "Belum main", "Selesai", "Outcome tepat", "Skor tepat"],
        default="Semua",
    )
    table_source = filtered_score_predictions.copy()
    if prediction_status == "Belum main":
        table_source = table_source[table_source["status"] == "upcoming"]
    elif prediction_status == "Selesai":
        table_source = table_source[table_source["status"] == "finished"]
    elif prediction_status == "Outcome tepat":
        table_source = table_source[table_source["outcome_match"]]
    elif prediction_status == "Skor tepat":
        table_source = table_source[table_source["exact_score"]]

    display_table = table_source.sort_values("date").copy()
    display_table["Tanggal"] = display_table["date"].dt.strftime("%d %b %H:%M UTC")
    display_table["Pertandingan"] = display_table["home_team"] + " vs " + display_table["away_team"]
    display_table["Status"] = display_table["status"].map(status_label)
    display_table["Evaluasi"] = np.select(
        [
            display_table["exact_score"],
            display_table["outcome_match"],
            (display_table["status"] == "finished") & display_table["goal_error"].notna(),
        ],
        ["Tepat skor", "Tepat outcome", "Meleset"],
        default="Menunggu hasil",
    )
    st.dataframe(
        display_table[
            [
                "Tanggal",
                "group",
                "Pertandingan",
                "predicted_score",
                "actual_score",
                "Status",
                "Evaluasi",
                "goal_error",
            ]
        ].rename(
            columns={
                "group": "Grup/Fase",
                "predicted_score": "Prediksi",
                "actual_score": "Aktual",
                "goal_error": "Error Gol",
            }
        ),
        hide_index=True,
        width="stretch",
        column_config={"Error Gol": st.column_config.NumberColumn(format="%.0f")},
    )

    if not evaluated.empty:
        summary = pd.DataFrame(
            {
                "Kategori": ["Tepat skor", "Tepat outcome saja", "Meleset outcome"],
                "Jumlah": [
                    int(evaluated["exact_score"].sum()),
                    int((evaluated["outcome_match"] & ~evaluated["exact_score"]).sum()),
                    int((~evaluated["outcome_match"]).sum()),
                ],
            }
        )
        fig = px.pie(
            summary,
            values="Jumlah",
            names="Kategori",
            hole=0.52,
            color_discrete_sequence=["#c8f33d", "#101b31", "#ff7247"],
        )
        fig.update_layout(height=360, paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch")
    st.info("Catatan: model skor memakai rating statis agar prediksi tetap dapat dibandingkan secara konsisten setelah laga selesai.")

elif page == "Prediksi Juara":
    leader = predictions.iloc[0]
    st.markdown(f"<div class='leader'><small>Favorit model saat ini</small><strong>{leader['team']} · <b>{leader['champion_probability']:.1f}%</b></strong></div>", unsafe_allow_html=True)
    c1, c2 = st.columns([1.5, 1])
    with c1:
        fig = go.Figure(go.Bar(
            x=predictions.head(12)["champion_probability"],
            y=predictions.head(12)["team"],
            orientation="h",
            marker_color=["#c8f33d"] + ["#17243c"] * 11,
            text=predictions.head(12)["champion_probability"].map(lambda value: f"{value:.1f}%"),
            textposition="outside",
        ))
        fig.update_layout(height=560, yaxis={"autorange": "reversed"}, xaxis_title="Probabilitas juara (%)", yaxis_title=None, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", margin=dict(l=0, r=20, t=10, b=40))
        st.plotly_chart(fig, width="stretch")
    with c2:
        st.subheader("Kontrol simulasi")
        st.write("Jalankan ulang model untuk melihat variasi hasil Monte Carlo sederhana.")
        if st.button("Jalankan simulasi baru", width="stretch"):
            st.session_state.simulation_seed += 1
            st.rerun()
        st.dataframe(
            predictions.head(10)[["team", "rating", "recent_form", "champion_probability"]].rename(columns={"team": "Tim", "rating": "Rating", "recent_form": "Form", "champion_probability": "Peluang (%)"}),
            hide_index=True,
            width="stretch",
            column_config={"Peluang (%)": st.column_config.NumberColumn(format="%.2f%%")},
        )
        st.caption(f"Seed simulasi: {st.session_state.simulation_seed}")

else:
    st.subheader("Metodologi Prediksi")
    st.write("Model prototipe ini menghasilkan skor kekuatan komposit, lalu mengubahnya menjadi distribusi probabilitas dengan fungsi softmax.")
    methodology = pd.DataFrame({
        "Faktor": ["Rating tim", "Performa terkini", "Kedalaman skuad", "Keuntungan jalur"],
        "Bobot": [40, 25, 20, 15],
        "Penjelasan": ["Kekuatan dasar tim", "Form lima pertandingan", "Kualitas pemain pelapis", "Kesulitan proyeksi lawan"],
    })
    fig = px.pie(methodology, values="Bobot", names="Faktor", hole=.58, color_discrete_sequence=["#101b31", "#ff7247", "#c8f33d", "#8b95a7"])
    fig.update_layout(height=400, paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, width="stretch")
    st.dataframe(methodology, hide_index=True, width="stretch")
    st.warning("Prediksi bukan kepastian. Gunakan data aktual dan validasi model sebelum dipakai untuk keputusan serius.")

if data_is_live:
    refresh_note = "Saat ada laga live, halaman otomatis refresh setiap 60 detik." if has_live_matches else "Skor memiliki cache 60 detik; klasemen tetap cache satu jam."
    st.markdown(f"<div class='demo-note'><b>Sumber data:</b> Jadwal, skor, status pertandingan, dan klasemen diambil dari feed publik ESPN. {refresh_note} Prediksi skor dan prediksi juara tetap merupakan hasil model ilustratif, bukan prediksi resmi FIFA atau ESPN.</div>", unsafe_allow_html=True)
else:
    st.markdown(f"<div class='demo-note'><b>Mode fallback:</b> Feed eksternal tidak tersedia, sehingga dashboard memakai data lokal demonstrasi. Detail: {source_message}</div>", unsafe_allow_html=True)
st.caption(f"Dashboard diperbarui {datetime.now(timezone.utc).strftime('%d %B %Y · %H:%M UTC')}")
