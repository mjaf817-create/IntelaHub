import json
import time
import uuid
from datetime import datetime

import requests
import streamlit as st

#  Constants 
API_BASE   = "http://localhost:8000/api/v1"
HEALTH_URL = "http://localhost:8000/health"

GENRES = [
    "", "action", "adventure", "animation", "comedy", "crime",
    "documentary", "drama", "family", "fantasy", "history",
    "horror", "music", "mystery", "romance", "science fiction",
    "thriller", "war", "western",
]

YEARS = ["Any"] + [str(y) for y in range(2026, 1899, -1)]

DEFAULT_USERS = {
    "VMLAdmin": {"password": "VML@Admin2026", "role": "admin"},
    "Marian":   {"password": "Movies@Marian", "role": "user"},
}


#  Page config 
st.set_page_config(
    page_title="IntelaHub",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
.movie-card {
    background: #1e1e2e;
    border: 1px solid #313244;
    border-radius: 10px;
    padding: 14px 18px;
    margin-bottom: 10px;
}
.movie-title { font-size: 1.05rem; font-weight: 700; color: #cdd6f4; }
.movie-meta  { font-size: 0.82rem; color: #a6adc8; margin-top: 4px; }
.score-badge {
    display: inline-block;
    background: #313244; color: #a6e3a1;
    font-size: 0.75rem; border-radius: 6px;
    padding: 2px 8px; margin-top: 6px;
}
.filter-tag {
    background: #313244; color: #89b4fa;
    font-size: 0.78rem; border-radius: 5px;
    padding: 2px 7px; margin-right: 5px;
}
.impact-high   { color: #a6e3a1; font-size: 0.75rem; font-weight: 700; }
.impact-medium { color: #fab387; font-size: 0.75rem; font-weight: 700; }
.impact-low    { color: #89b4fa; font-size: 0.75rem; font-weight: 700; }
.badge-admin { background:#f38ba8; color:#1e1e2e; padding:2px 8px; border-radius:4px; font-size:0.72rem; font-weight:700; }
.badge-user  { background:#89b4fa; color:#1e1e2e; padding:2px 8px; border-radius:4px; font-size:0.72rem; font-weight:700; }
.tmdb-link {
    display: inline-block;
    background: #313244; color: #89dceb;
    font-size: 0.72rem; border-radius: 6px;
    padding: 2px 8px; text-decoration: none;
}
.tmdb-link:hover { background: #45475a; color: #cdd6f4; }
</style>
""", unsafe_allow_html=True)


#  State init ─
def _init():
    if "users_db" not in st.session_state:
        st.session_state.users_db = {k: dict(v) for k, v in DEFAULT_USERS.items()}
    for key, val in [
        ("logged_in",    False),
        ("current_user", None),
        ("user_role",    None),
        ("monitoring", {
            "total_queries": 0,
            "genre_counts":  {},
            "recent_queries": [],
            "query_times":   [],
            "start_time":    time.time(),
        }),
    ]:
        if key not in st.session_state:
            st.session_state[key] = val

_init()


#  Auth helpers ─
def do_login(username: str, password: str) -> bool:
    db = st.session_state.users_db
    if username in db and db[username]["password"] == password:
        st.session_state.logged_in    = True
        st.session_state.current_user = username
        st.session_state.user_role    = db[username]["role"]
        _init_user(username)
        return True
    return False


def do_signup(username: str, password: str, confirm: str):
    if not username or not password:
        return False, "Username and password are required."
    if username in st.session_state.users_db:
        return False, "Username already taken."
    if password != confirm:
        return False, "Passwords do not match."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."
    st.session_state.users_db[username] = {"password": password, "role": "user"}
    return True, "Account created — please sign in."


def do_logout():
    st.session_state.logged_in    = False
    st.session_state.current_user = None
    st.session_state.user_role    = None
    st.rerun()


def _init_user(username: str):
    sk = f"{username}_sessions"
    if sk not in st.session_state:
        sid = str(uuid.uuid4())
        st.session_state[sk] = {
            sid: {"name": "Session 1", "history": [], "api_sid": str(uuid.uuid4())}
        }
        st.session_state[f"{username}_active"] = sid
    if f"{username}_prefs" not in st.session_state:
        st.session_state[f"{username}_prefs"] = {
            "preferred_genres": [],
            "preferred_actors": "",
            "min_rating":       0.0,
        }


#  Per-user accessors ─
def _u(suffix: str) -> str:
    return f"{st.session_state.current_user}_{suffix}"

def get_sessions() -> dict:
    return st.session_state[_u("sessions")]

def get_active_sid() -> str:
    return st.session_state[_u("active")]

def get_active_session() -> dict:
    return get_sessions()[get_active_sid()]

def get_history() -> list:
    return get_active_session()["history"]

def get_prefs() -> dict:
    return st.session_state[_u("prefs")]


#  API helpers 
def fetch_stats() -> dict | None:
    try:
        r = requests.get(f"{API_BASE}/stats", timeout=15)
        return r.json() if r.ok else None
    except requests.exceptions.ConnectionError:
        return None

def fetch_health() -> dict | None:
    try:
        r = requests.get(HEALTH_URL, timeout=5)
        return r.json() if r.ok else None
    except requests.exceptions.ConnectionError:
        return None


#  Rendering helpers 
def render_movie_card(movie: dict):
    genres   = ", ".join(g.title() for g in movie.get("genres", [])) or "N/A"
    cast     = ", ".join(c.title() for c in movie.get("cast", [])[:4]) or "N/A"
    rerank   = movie.get("rerank_score")
    score    = (
        f"Score {rerank:.3f}"
        if rerank is not None
        else f"Relevance {movie.get('relevance_score', 0):.3f}"
    )
    movie_id = movie.get("id", "")
    tmdb_url = f"https://www.themoviedb.org/movie/{movie_id}"
    tmdb_btn = (
        f'<a href="{tmdb_url}" target="_blank" class="tmdb-link">🔗 TMDB</a>'
        if movie_id else ""
    )
    st.markdown(f"""
    <div class="movie-card">
        <div class="movie-title">{movie.get("title", "Unknown")}</div>
        <div class="movie-meta">
            📅 {movie.get("release_year", "?")} &nbsp;·&nbsp;
            ⭐ {movie.get("rating", 0)}/10 &nbsp;·&nbsp;
            🎭 {genres}
        </div>
        <div class="movie-meta">🎬 {cast}</div>
        <div style="margin-top:8px; display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <span class="score-badge">{score}</span>
            {tmdb_btn}
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_filters_applied(filters: dict):
    if not filters:
        return
    tags = "".join(
        f'<span class="filter-tag">{k.replace("_", " ").title()}: {v}</span>'
        for k, v in filters.items()
    )
    st.markdown(f"<div style='margin-bottom:8px'>{tags}</div>", unsafe_allow_html=True)


#  Stream query ─
def stream_query(payload: dict, genre_label: str) -> tuple[list, dict, str]:
    results, filters_applied, narrative = [], {}, ""
    t0 = time.time()

    try:
        with requests.post(
            f"{API_BASE}/query/stream", json=payload, stream=True, timeout=60
        ) as resp:
            if not resp.ok:
                st.error(f"**{resp.status_code}**: {resp.json().get('detail', resp.text)}")
                return [], {}, ""

            results_ph   = st.empty()
            narrative_ph = st.empty()

            for raw in resp.iter_lines():
                if not raw:
                    continue
                line = raw.decode("utf-8") if isinstance(raw, bytes) else raw
                if not line.startswith("data: "):
                    continue
                try:
                    event = json.loads(line[6:])
                except json.JSONDecodeError:
                    continue

                if event.get("event") == "metadata":
                    results         = event.get("results", [])
                    filters_applied = event.get("filters_applied", {})
                    new_api_sid     = event.get("session_id")
                    if new_api_sid:
                        get_active_session()["api_sid"] = new_api_sid
                    with results_ph.container():
                        render_filters_applied(filters_applied)
                        if results:
                            cols = st.columns(min(len(results), 3))
                            for i, movie in enumerate(results):
                                with cols[i % 3]:
                                    render_movie_card(movie)
                        else:
                            st.info("No movies found — try broader filters or ingest first.")

                elif event.get("event") == "token":
                    narrative += event.get("text", "")
                    narrative_ph.markdown(f"**Why these match:**\n\n{narrative}")

                elif event.get("event") == "done":
                    break

    except requests.exceptions.ConnectionError:
        st.error("Cannot reach the backend at `localhost:8000`.")

    elapsed = round(time.time() - t0, 2)
    mon = st.session_state.monitoring
    mon["total_queries"] += 1
    mon["query_times"].append(elapsed)
    if genre_label:
        mon["genre_counts"][genre_label] = mon["genre_counts"].get(genre_label, 0) + 1
    mon["recent_queries"].insert(0, {
        "query":   payload.get("query", ""),
        "user":    st.session_state.current_user,
        "genre":   genre_label or "—",
        "results": len(results),
        "time_s":  elapsed,
        "at":      datetime.now().strftime("%H:%M:%S"),
    })
    mon["recent_queries"] = mon["recent_queries"][:50]

    return results, filters_applied, narrative


#  Sidebar sections ─
def render_movies_insights_sidebar():
    with st.expander("🎬 Movies Insights", expanded=False):
        if st.button("Refresh", key="refresh_insights", use_container_width=True):
            st.session_state.pop("sidebar_stats", None)
        if "sidebar_stats" not in st.session_state:
            with st.spinner("Loading…"):
                st.session_state.sidebar_stats = fetch_stats()
        stats = st.session_state.sidebar_stats
        if stats is None:
            st.error("Backend not reachable.")
        elif stats.get("total_movies", 0) == 0:
            st.warning("No movies indexed yet — run ingestion first.")
        else:
            c1, c2 = st.columns(2)
            c1.metric("Movies", stats["total_movies"])
            c2.metric("Avg ⭐", f"{stats['avg_rating']}/10")

            gd = stats.get("genre_distribution", {})
            if gd:
                st.caption("Genre distribution")
                st.bar_chart(dict(list(gd.items())[:10]), height=200)

            yd = stats.get("year_distribution", {})
            if yd:
                st.caption("Movies by decade")
                st.bar_chart(yd, height=160)

            rd = stats.get("rating_buckets", {})
            if rd:
                st.caption("Rating spread")
                st.bar_chart(rd, height=140)


def render_session_sidebar():
    st.subheader("Sessions")
    sessions = get_sessions()
    active   = get_active_sid()
    options  = {sid: s["name"] for sid, s in sessions.items()}
    keys     = list(options.keys())

    selected = st.selectbox(
        "Active session",
        options=keys,
        format_func=lambda x: options[x],
        index=keys.index(active) if active in keys else 0,
        key="session_selector",
    )
    if selected != active:
        st.session_state[_u("active")] = selected
        st.rerun()

    if st.button("+ New Session", use_container_width=True):
        sid = str(uuid.uuid4())
        n   = len(sessions) + 1
        sessions[sid] = {
            "name":    f"Session {n}",
            "history": [],
            "api_sid": str(uuid.uuid4()),
        }
        st.session_state[_u("active")] = sid
        st.rerun()

    if get_history():
        if st.button("Clear History", use_container_width=True):
            get_active_session()["history"] = []
            st.rerun()

    st.caption(
        f"{len(get_history())} turn(s) · "
        f"`{get_active_session()['api_sid'][:16]}…`"
    )


#  Filter form (top of search tab) ─
def render_filter_form() -> dict:
    with st.expander("🔍 Search Filters", expanded=True):
        c1, c2, c3, c4 = st.columns([2, 2, 2, 2])
        with c1:
            genre = st.selectbox("Genre", GENRES, key="f_genre")
        with c2:
            year_from = st.selectbox("Year from", YEARS, key="f_year_from")
        with c3:
            year_to = st.selectbox("Year to", YEARS, key="f_year_to")
        with c4:
            min_rating = st.slider("Min rating", 0.0, 10.0, 0.0, 0.5, key="f_rating")

    return {
        "genre":      genre or None,
        "min_year":   None if year_from == "Any" else int(year_from),
        "max_year":   None if year_to   == "Any" else int(year_to),
        "min_rating": min_rating if min_rating > 0 else None,
    }


#  Personalization tab 
def render_personalization_tab():
    st.subheader("⚙️ Personalization Settings")
    st.caption("These preferences are applied to every query in your account.")
    prefs = get_prefs()

    pref_genres = st.multiselect(
        "Preferred genres",
        ["action", "adventure", "animation", "comedy", "crime", "drama",
         "fantasy", "horror", "mystery", "romance", "science fiction", "thriller"],
        default=prefs.get("preferred_genres", []),
        key="pref_genres",
    )
    pref_actors = st.text_input(
        "Preferred actors (comma-separated)",
        value=prefs.get("preferred_actors", ""),
        key="pref_actors",
    )
    pref_rating = st.slider(
        "Minimum rating threshold", 0.0, 10.0,
        float(prefs.get("min_rating", 0.0)), 0.5,
        key="pref_rating",
    )

    if st.button("💾 Save Preferences", type="primary"):
        prefs["preferred_genres"] = pref_genres
        prefs["preferred_actors"] = pref_actors
        prefs["min_rating"]       = pref_rating
        st.success("Preferences saved — applied to your next query.")

    if any([pref_genres, pref_actors.strip(), pref_rating > 0]):
        st.divider()
        st.caption("**Currently saved:**")
        if pref_genres:
            st.write(f"Genres: {', '.join(pref_genres)}")
        if pref_actors.strip():
            st.write(f"Actors: {pref_actors}")
        if pref_rating > 0:
            st.write(f"Min rating: {pref_rating}/10")
    else:
        st.info("No preferences configured. Set them above and save.")


#  Monitoring tab (admin only) 
def render_monitoring_tab():
    st.subheader("📊 Search Engine Monitoring")
    mon = st.session_state.monitoring

    uptime_s   = int(time.time() - mon["start_time"])
    uptime_str = f"{uptime_s // 3600}h {(uptime_s % 3600) // 60}m {uptime_s % 60}s"
    avg_time   = (
        round(sum(mon["query_times"]) / len(mon["query_times"]), 2)
        if mon["query_times"] else 0.0
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Queries",    mon["total_queries"])
    c2.metric("Avg Response",     f"{avg_time}s")
    c3.metric("Uptime",           uptime_str)
    c4.metric("Registered Users", len(st.session_state.users_db))

    st.divider()

    left, right = st.columns(2)
    with left:
        st.subheader("Genre Filter Usage")
        if mon["genre_counts"]:
            st.bar_chart(mon["genre_counts"], height=260)
        else:
            st.info("No genre filters applied yet.")

    with right:
        st.subheader("Response Time Distribution")
        if mon["query_times"]:
            buckets = {"<1s": 0, "1–2s": 0, "2–5s": 0, ">5s": 0}
            for t in mon["query_times"]:
                if t < 1:   buckets["<1s"]  += 1
                elif t < 2: buckets["1–2s"] += 1
                elif t < 5: buckets["2–5s"] += 1
                else:       buckets[">5s"]  += 1
            st.bar_chart(buckets, height=260)
        else:
            st.info("No queries yet.")

    st.divider()

    st.subheader("Recent Queries")
    if mon["recent_queries"]:
        st.dataframe(mon["recent_queries"], use_container_width=True, hide_index=True)
    else:
        st.info("No queries recorded this session.")

    st.divider()

    st.subheader("System Health")
    health = fetch_health()
    if health:
        cache = health.get("cache", {})
        h1, h2, h3, h4 = st.columns(4)
        h1.metric("API Status",      health.get("status", "—").upper())
        h2.metric("Embedding Cache", cache.get("embedding_cache", 0))
        h3.metric("Query Cache",     cache.get("query_cache",     0))
        h4.metric("TMDB Cache",      cache.get("tmdb_cache",      0))
    else:
        st.error("Backend not reachable.")


#  Auth page 
def show_auth_page():
    _, col, _ = st.columns([1, 1.4, 1])
    with col:
        st.markdown("## 🎬 IntelaHub")
        st.markdown("*Intelligent Movie Retrieval*")
        st.divider()

        tab_in, tab_up = st.tabs(["Sign In", "Sign Up"])

        with tab_in:
            with st.form("login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                if st.form_submit_button(
                    "Sign In", type="primary", use_container_width=True
                ):
                    if do_login(username, password):
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")

        with tab_up:
            with st.form("signup_form"):
                new_user   = st.text_input("Choose a username")
                new_pw     = st.text_input("Password", type="password")
                confirm_pw = st.text_input("Confirm password", type="password")
                if st.form_submit_button("Create Account", use_container_width=True):
                    ok, msg = do_signup(new_user, new_pw, confirm_pw)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)


#  Main app (post-login) 
def show_app():
    is_admin = st.session_state.user_role == "admin"
    username = st.session_state.current_user

    #  Sidebar 
    with st.sidebar:
        badge_class = "badge-admin" if is_admin else "badge-user"
        badge_label = "ADMIN"       if is_admin else "USER"
        st.markdown(
            f"🎬 **IntelaHub** &nbsp;"
            f"<span class='{badge_class}'>{badge_label}</span>",
            unsafe_allow_html=True,
        )
        st.caption(f"Signed in as **{username}**")
        st.divider()

        render_movies_insights_sidebar()
        st.divider()

        if is_admin:
            st.subheader("Ingestion")
            total_movies = st.number_input(
                "Movies to ingest", min_value=20, max_value=500, value=220, step=20
            )
            ca, cb = st.columns(2)
            with ca:
                if st.button("Ingest", type="primary", use_container_width=True):
                    with st.spinner("Running ingestion…"):
                        try:
                            r = requests.post(
                                f"{API_BASE}/ingest/sync",
                                params={"total": int(total_movies)},
                                timeout=300,
                            )
                            if r.ok:
                                d = r.json()
                                st.success(
                                    f"✓ {d['ingested']} ingested\n"
                                    f"{d['skipped']} skipped · {d['failed']} failed"
                                )
                                st.session_state.pop("sidebar_stats", None)
                            else:
                                st.error(r.text)
                        except requests.exceptions.ConnectionError:
                            st.error("Backend not reachable.")
            with cb:
                if st.button("Health", use_container_width=True):
                    h = fetch_health()
                    if h:
                        cache = h.get("cache", {})
                        st.success(
                            f"✓ Online\n"
                            f"Emb: {cache.get('embedding_cache', 0)}\n"
                            f"Qry: {cache.get('query_cache', 0)}"
                        )
                    else:
                        st.error("Backend not reachable.")
            st.divider()

        render_session_sidebar()
        st.divider()

        if st.button("Sign Out", use_container_width=True):
            do_logout()

    # st.chat_input must live outside st.tabs — inside a tab it loses its widget
    # slot after the second rerun and disappears. Streamlit always renders it
    # pinned to the bottom of the page regardless of where it appears in code.
    query_input = st.chat_input(
        "Ask anything… e.g. 'best thriller movies after 2015 rated above 7'"
    )

    #  Tabs ─
    if is_admin:
        tab_search, tab_prefs, tab_monitor = st.tabs(
            ["Search", "Personalization", "Monitoring"]
        )
    else:
        tab_search, tab_prefs = st.tabs(["Search", "Personalization"])

    #  Search tab ─
    with tab_search:
        st.caption(
            "Hybrid semantic + metadata retrieval · "
            "Gemini embeddings + ChromaDB + Gemini 2.5 Flash"
        )

        filter_vals = render_filter_form()

        for turn in get_history():
            with st.chat_message("user"):
                st.write(turn["query"])
            with st.chat_message("assistant"):
                if turn.get("filters_applied"):
                    render_filters_applied(turn["filters_applied"])
                if turn.get("results"):
                    cols = st.columns(min(len(turn["results"]), 3))
                    for i, movie in enumerate(turn["results"]):
                        with cols[i % 3]:
                            render_movie_card(movie)
                if turn.get("narrative"):
                    st.markdown(f"**Why these match:**\n\n{turn['narrative']}")

        if query_input:
            payload: dict = {
                "query":      query_input,
                "session_id": get_active_session()["api_sid"],
            }

            filters: dict = {}
            if filter_vals["genre"]:
                filters["genre"] = filter_vals["genre"]
            if filter_vals["min_year"] is not None:
                filters["min_year"] = filter_vals["min_year"]
            if filter_vals["max_year"] is not None:
                filters["max_year"] = filter_vals["max_year"]
            if filter_vals["min_rating"] is not None:
                filters["min_rating"] = filter_vals["min_rating"]
            if filters:
                payload["filters"] = filters

            prefs       = get_prefs()
            pref_actors = [a.strip() for a in prefs["preferred_actors"].split(",") if a.strip()]
            if prefs["preferred_genres"] or pref_actors or prefs["min_rating"] > 0:
                payload["preferences"] = {
                    "preferred_genres": prefs["preferred_genres"],
                    "preferred_actors": pref_actors,
                    "min_rating": prefs["min_rating"] if prefs["min_rating"] > 0 else None,
                }

            with st.chat_message("user"):
                st.write(query_input)
            with st.chat_message("assistant"):
                results, filters_applied, narrative = stream_query(
                    payload, filter_vals["genre"] or ""
                )

            get_history().append({
                "query":           query_input,
                "results":         results,
                "filters_applied": filters_applied,
                "narrative":       narrative,
            })

    #  Personalization tab 
    with tab_prefs:
        render_personalization_tab()

    #  Admin-only tabs 
    if is_admin:
        with tab_monitor:
            render_monitoring_tab()


#  Entry point 
if st.session_state.logged_in:
    show_app()
else:
    show_auth_page()
