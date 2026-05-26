from __future__ import annotations

import os
from datetime import datetime

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from sourcing_engine import (
    DEFAULT_GEMINI_MODEL,
    SEARCH_PROVIDER_LABELS,
    SOURCE_DEFINITIONS,
    build_all_source_queries,
    candidates_to_rows,
    enrich_candidates_with_apollo,
    extract_pdf_text,
    filter_candidates_by_location,
    generate_search_strategy,
    normalize_search_provider,
    score_candidates,
    search_profile_pool,
    select_balanced_candidates,
)


load_dotenv()

st.set_page_config(
    page_title="Scooter Recruiter",
    layout="wide",
    initial_sidebar_state="expanded",
)


SOURCE_LABELS = {key: value["label"] for key, value in SOURCE_DEFINITIONS.items()}


def get_secret(name: str, default: str = "") -> str:
    try:
        return st.secrets.get(name, os.getenv(name, default))
    except Exception:
        return os.getenv(name, default)


def inject_theme() -> None:
    st.markdown(
        """
<style>
    :root {
        --black: #1c160a;
        --black-2: #2f250d;
        --yellow: #f4b400;
        --yellow-2: #ff9f1a;
        --paper: #fffaf0;
        --line: rgba(186, 132, 0, 0.35);
        --muted: #6c5113;
    }

    .stApp {
        background:
            radial-gradient(circle at 10% 0%, rgba(255, 213, 79, 0.33), transparent 36%),
            linear-gradient(130deg, #fff8df 0%, #fff3cb 52%, #ffe9b5 100%);
        color: #231b08;
    }

    .stApp,
    .stApp p,
    .stApp span,
    .stApp label,
    .stApp div {
        color: #231b08;
    }

    .stMarkdown,
    .stMarkdown p,
    .stCaptionContainer,
    [data-testid="stWidgetLabel"],
    [data-testid="stWidgetLabel"] label {
        color: #2a2008 !important;
    }

    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 2rem;
        max-width: 1360px;
    }

    section[data-testid="stSidebar"] {
        background: #fff1bf;
        border-right: 1px solid var(--line);
    }

    section[data-testid="stSidebar"] * {
        color: #211805;
    }

    section[data-testid="stSidebar"] input,
    section[data-testid="stSidebar"] textarea,
    section[data-testid="stSidebar"] [data-baseweb="select"] * {
        color: #111111 !important;
    }

    h1, h2, h3 {
        letter-spacing: 0;
    }

    .scooter-hero {
        position: relative;
        min-height: 190px;
        overflow: hidden;
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 1.3rem 1.4rem;
        margin-bottom: 1rem;
        background:
            linear-gradient(120deg, rgba(255, 185, 0, 0.2), rgba(255, 245, 214, 0.9) 42%),
            linear-gradient(180deg, rgba(255,255,255,0.9), rgba(255,255,255,0.65));
    }

    .scooter-hero:before {
        content: "";
        position: absolute;
        inset: auto -12% 0 -12%;
        height: 56px;
        background:
            repeating-linear-gradient(90deg, rgba(196, 139, 0, 0.22) 0 18px, transparent 18px 38px);
        animation: road 1.8s linear infinite;
        opacity: 0.9;
    }

    .scooter-hero:after {
        content: "";
        position: absolute;
        right: 28px;
        bottom: 34px;
        width: 96px;
        height: 32px;
        border-radius: 999px;
        background: var(--yellow);
        box-shadow:
            -22px 20px 0 -9px #4a3a12,
            22px 20px 0 -9px #4a3a12,
            -22px 20px 0 -5px var(--yellow),
            22px 20px 0 -5px var(--yellow);
        animation: scooter 2.4s ease-in-out infinite;
    }

    @keyframes road {
        from { transform: translateX(0); }
        to { transform: translateX(38px); }
    }

    @keyframes scooter {
        0%, 100% { transform: translateY(0); }
        50% { transform: translateY(-5px); }
    }

    .scooter-hero h1 {
        position: relative;
        z-index: 2;
        color: var(--yellow);
        font-size: clamp(2.4rem, 5vw, 5.6rem);
        line-height: 0.9;
        font-weight: 900;
        margin: 0 0 0.6rem;
        animation: glowText 3s ease-in-out infinite;
    }

    .scooter-hero p {
        position: relative;
        z-index: 2;
        max-width: 760px;
        color: #4a3607;
        font-size: 1rem;
        margin: 0;
    }

    .stage-strip {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 0.75rem;
        margin-bottom: 1rem;
    }

    .stage {
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 0.85rem;
        background: rgba(255, 255, 255, 0.72);
        transition: transform 140ms ease, background 140ms ease, border-color 140ms ease;
    }

    .stage:hover {
        transform: translateY(-2px);
        background: rgba(255, 223, 142, 0.74);
        border-color: rgba(186, 132, 0, 0.7);
    }

    .stage b {
        color: var(--yellow);
    }

    .query-card {
        border: 1px solid var(--line);
        background: rgba(255, 255, 255, 0.8);
        border-radius: 8px;
        padding: 0.8rem;
        margin-bottom: 0.7rem;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
    }

    @keyframes glowText {
        0%, 100% { text-shadow: 0 0 0 rgba(255, 210, 31, 0); }
        50% { text-shadow: 0 0 22px rgba(255, 210, 31, 0.35); }
    }

    div[data-testid="stMetric"] {
        background: rgba(255, 215, 111, 0.34);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 0.85rem 0.95rem;
    }

    div[data-testid="stMetric"] label {
        color: #5b430c !important;
    }

    div[data-testid="stMetricValue"],
    div[data-testid="stMetricValue"] > div,
    div[data-testid="stMetricValue"] span {
        color: var(--yellow) !important;
    }

    div[data-testid="stMetricDelta"],
    div[data-testid="stMetricDelta"] * {
        color: #47350a !important;
    }

    div[data-testid="stButton"] > button,
    div[data-testid="stDownloadButton"] > button {
        border-radius: 8px;
        border: 1px solid var(--yellow);
        background: var(--yellow);
        color: #070707;
        font-weight: 800;
        transition: transform 120ms ease, box-shadow 120ms ease;
    }

    div[data-testid="stButton"] > button:hover,
    div[data-testid="stDownloadButton"] > button:hover {
        border-color: var(--yellow-2);
        background: var(--yellow-2);
        color: #070707;
        transform: translateY(-1px);
        box-shadow: 0 10px 24px rgba(255, 210, 31, 0.18);
    }

    div[data-testid="stButton"] > button:disabled,
    div[data-testid="stDownloadButton"] > button:disabled {
        background: rgba(255, 244, 213, 0.95) !important;
        border-color: rgba(255, 210, 31, 0.3) !important;
        color: #5f4811 !important;
        box-shadow: none !important;
    }

    div[data-testid="stButton"] > button:disabled *,
    div[data-testid="stDownloadButton"] > button:disabled * {
        color: #5f4811 !important;
    }

    div[data-testid="stFileUploader"] section,
    div[data-testid="stTextInput"] input,
    div[data-testid="stNumberInput"] input,
    div[data-baseweb="select"] input,
    textarea {
        border-radius: 8px !important;
    }

    div[data-testid="stTextInput"] input,
    div[data-testid="stNumberInput"] input,
    textarea,
    div[data-baseweb="select"] > div {
        background: #fffdf0 !important;
        color: #070707 !important;
        caret-color: #070707 !important;
    }

    div[data-testid="stTextArea"] textarea {
        min-height: 170px;
        font-family: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", monospace;
        line-height: 1.35;
    }

    div[data-testid="stCheckbox"] label,
    div[data-testid="stToggle"] label,
    [data-testid="stMarkdownContainer"] a {
        color: #3c2c08 !important;
    }

    div[data-testid="stCheckbox"] svg,
    div[data-testid="stToggle"] [role="checkbox"] {
        color: #070707 !important;
    }

    button p,
    div[data-testid="stButton"] button *,
    div[data-testid="stDownloadButton"] button * {
        color: #070707 !important;
    }

    textarea::placeholder,
    input::placeholder {
        color: #655b26 !important;
    }

    div[data-testid="stFileUploader"] section {
        background: rgba(255, 241, 191, 0.85);
        border: 1px dashed var(--yellow);
    }

    div[data-testid="stFileUploader"] small,
    div[data-testid="stFileUploader"] [data-testid="stMarkdownContainer"] p {
        color: #4d3a0c !important;
    }

    div[data-testid="stFileUploaderFile"],
    div[data-testid="stFileUploaderFile"] * {
        color: #070707 !important;
    }

    div[data-baseweb="tag"] span,
    div[data-baseweb="tag"] svg {
        color: #070707 !important;
    }

    .stAlert,
    .stAlert * {
        color: #111111 !important;
    }

    [data-testid="stDataFrame"] {
        border: 1px solid var(--line);
        border-radius: 8px;
        overflow: hidden;
    }

    button[data-baseweb="tab"] p {
        color: #4d3a0c !important;
        font-weight: 800;
    }

    button[data-baseweb="tab"][aria-selected="true"] p {
        color: var(--yellow) !important;
    }

    .stAlert {
        border-radius: 8px;
    }

    @media (max-width: 800px) {
        .stage-strip {
            grid-template-columns: 1fr;
        }
        .scooter-hero:after {
            opacity: 0.35;
        }
    }
</style>
        """,
        unsafe_allow_html=True,
    )


def render_header() -> None:
    st.markdown(
        """
<div class="scooter-hero">
  <h1>Scooter Recruiter</h1>
  <p>India-first sourcing across LinkedIn, Naukri, and Shine with editable X-Ray control, strict location evidence, dedupe, and Apollo enrichment for LinkedIn.</p>
</div>
<div class="stage-strip">
  <div class="stage"><b>1</b><br>Analyze JD</div>
  <div class="stage"><b>2</b><br>Edit X-Ray</div>
  <div class="stage"><b>3</b><br>Source and enrich</div>
</div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar() -> dict[str, object]:
    st.sidebar.header("Keys")
    gemini_api_key = st.sidebar.text_input("Gemini API key", value=get_secret("GEMINI_API_KEY"), type="password")
    provider_options = list(SEARCH_PROVIDER_LABELS)
    try:
        default_provider = normalize_search_provider(get_secret("SEARCH_PROVIDER", "direct_web"))
    except ValueError:
        default_provider = "direct_web"
    search_provider = st.sidebar.selectbox(
        "Search provider",
        options=provider_options,
        index=provider_options.index(default_provider),
        format_func=lambda value: SEARCH_PROVIDER_LABELS[value],
    )
    serpapi_key = st.sidebar.text_input(
        "SerpApi key",
        value=get_secret("SERPAPI_KEY"),
        type="password",
        disabled=search_provider != "serpapi",
    )
    serper_api_key = st.sidebar.text_input(
        "Serper API key",
        value=get_secret("SERPER_API_KEY"),
        type="password",
        disabled=search_provider != "serper",
    )
    apollo_api_key = st.sidebar.text_input("Apollo API key", value=get_secret("APOLLO_API_KEY"), type="password")
    search_api_key = ""
    if search_provider == "serper":
        search_api_key = serper_api_key
    elif search_provider == "serpapi":
        search_api_key = serpapi_key
    if search_provider == "direct_web":
        st.sidebar.caption("Direct mode scrapes public search result pages and does not require SerpApi/Serper credits.")

    st.sidebar.divider()
    st.sidebar.header("Search")
    selected_labels = st.sidebar.multiselect(
        "Sources",
        options=[SOURCE_LABELS[key] for key in SOURCE_DEFINITIONS],
        default=[SOURCE_LABELS[key] for key in SOURCE_DEFINITIONS],
    )
    selected_sources = [key for key, label in SOURCE_LABELS.items() if label in selected_labels]

    model = st.sidebar.text_input("Gemini model", value=get_secret("GEMINI_MODEL", DEFAULT_GEMINI_MODEL))
    radius_km = 0
    target_count = st.sidebar.number_input("Target profiles", min_value=1, max_value=500, value=200, step=10)
    max_queries = st.sidebar.slider("X-Ray variants per source", min_value=4, max_value=40, value=24)
    pages = st.sidebar.slider("Pages per X-Ray", min_value=1, max_value=8, value=2)
    results_per_page = st.sidebar.slider("Results per page", min_value=10, max_value=100, value=100, step=10)
    strict_location = st.sidebar.toggle("Strict location evidence", value=True)
    st.sidebar.caption("When on, only rows with target-city evidence reach the CSV.")
    max_enrich = st.sidebar.number_input("LinkedIn Apollo enrich limit", min_value=0, max_value=500, value=120, step=10)

    st.sidebar.divider()
    st.sidebar.header("Apollo")
    reveal_personal_emails = st.sidebar.checkbox("Request personal emails", value=False)
    reveal_phone_number = st.sidebar.checkbox("Request phone reveal", value=False)
    webhook_url = st.sidebar.text_input("Phone webhook URL", value=get_secret("APOLLO_WEBHOOK_URL"))

    if reveal_phone_number and not webhook_url:
        st.sidebar.warning("Apollo phone reveal requires a public HTTPS webhook URL.")

    return {
        "gemini_api_key": gemini_api_key,
        "search_provider": search_provider,
        "search_api_key": search_api_key,
        "serpapi_key": serpapi_key,
        "serper_api_key": serper_api_key,
        "apollo_api_key": apollo_api_key,
        "selected_sources": selected_sources,
        "model": model,
        "radius_km": radius_km,
        "target_count": int(target_count),
        "max_queries": max_queries,
        "pages": pages,
        "results_per_page": results_per_page,
        "strict_location": strict_location,
        "max_enrich": int(max_enrich),
        "reveal_personal_emails": reveal_personal_emails,
        "reveal_phone_number": reveal_phone_number,
        "webhook_url": webhook_url,
    }


def analyze_jd(file_bytes: bytes, location: str, settings: dict[str, object]) -> None:
    with st.spinner("Analyzing JD and location intelligence"):
        jd_text = extract_pdf_text(file_bytes)
        strategy = generate_search_strategy(
            jd_text=jd_text,
            location=location,
            gemini_api_key=str(settings["gemini_api_key"]).strip(),
            model=str(settings["model"]).strip() or DEFAULT_GEMINI_MODEL,
            radius_km=int(settings["radius_km"]),
        )
        queries = build_all_source_queries(
            strategy,
            selected_sources=settings["selected_sources"],
            max_variants_per_source=int(settings["max_queries"]),
        )

    st.session_state["jd_text"] = jd_text
    st.session_state["strategy"] = strategy
    st.session_state["queries_by_source"] = queries
    for source, source_queries in queries.items():
        st.session_state[f"query_editor_{source}"] = "\n".join(source_queries)


def parse_query_editor(settings: dict[str, object]) -> dict[str, list[str]]:
    queries_by_source: dict[str, list[str]] = {}
    for source in settings["selected_sources"]:
        raw_text = st.session_state.get(f"query_editor_{source}", "")
        queries = [line.strip() for line in raw_text.splitlines() if line.strip() and not line.strip().startswith("#")]
        if queries:
            queries_by_source[source] = queries
    return queries_by_source


def run_sourcing(settings: dict[str, object]) -> tuple[pd.DataFrame, object]:
    strategy = st.session_state["strategy"]
    queries_by_source = parse_query_editor(settings)
    if not queries_by_source:
        raise ValueError("Add at least one X-Ray query before running sourcing.")

    progress = st.progress(0, text="Searching selected sources")
    candidates = search_profile_pool(
        strategy=strategy,
        queries_by_source=queries_by_source,
        search_api_key=str(settings["search_api_key"]).strip(),
        search_provider=str(settings["search_provider"]),
        target_count=int(settings["target_count"]),
        pages_per_query=int(settings["pages"]),
        results_per_page=int(settings["results_per_page"]),
        strict_location=bool(settings["strict_location"]),
    )
    progress.progress(45, text="Scoring source results")
    candidates = score_candidates(candidates, strategy)
    target_count = int(settings["target_count"])
    pre_enrich_limit = min(len(candidates), max(target_count + 150, target_count * 2))
    candidates = candidates[:pre_enrich_limit]

    progress.progress(65, text="Enriching LinkedIn profiles with Apollo")
    candidates = enrich_candidates_with_apollo(
        candidates,
        apollo_api_key=str(settings["apollo_api_key"]).strip(),
        reveal_personal_emails=bool(settings["reveal_personal_emails"]),
        reveal_phone_number=bool(settings["reveal_phone_number"]),
        webhook_url=str(settings["webhook_url"]).strip() or None,
        max_enrich=int(settings["max_enrich"]),
    )

    if settings["strict_location"]:
        candidates = filter_candidates_by_location(candidates, strategy, strict=True)

    candidates = score_candidates(candidates, strategy)
    candidates = select_balanced_candidates(
        candidates,
        selected_sources=settings["selected_sources"],
        target_count=target_count,
    )
    progress.progress(100, text="Complete")
    return pd.DataFrame(candidates_to_rows(candidates)), strategy


def render_query_editor(settings: dict[str, object]) -> None:
    strategy = st.session_state["strategy"]
    st.subheader("Editable Google X-Ray")
    st.caption("Review or edit these Google X-Ray queries before running. The app will not search until you click Run Scooter Recruiter.")

    col1, col2, col3 = st.columns(3)
    col1.metric("Role titles", len(strategy.job_titles))
    col2.metric("Location terms", len(strategy.location_terms))
    col3.metric("Country", strategy.country or "India")

    with st.expander("Location intelligence", expanded=False):
        st.write(
            {
                "target_location": strategy.target_location,
                "radius_km": strategy.radius_km,
                "allowed_location_terms": strategy.location_terms,
                "country_terms": strategy.country_terms,
                "reasoning": strategy.reasoning,
            }
        )

    for source in settings["selected_sources"]:
        editor_key = f"query_editor_{source}"
        if editor_key not in st.session_state:
            generated = build_all_source_queries(
                strategy,
                selected_sources=[source],
                max_variants_per_source=int(settings["max_queries"]),
            ).get(source, [])
            st.session_state[editor_key] = "\n".join(generated)
        st.markdown(f'<div class="query-card"><b>{SOURCE_LABELS[source]}</b></div>', unsafe_allow_html=True)
        st.text_area(
            f"{SOURCE_LABELS[source]} X-Ray queries",
            key=editor_key,
            height=180,
            label_visibility="collapsed",
        )


def render_results(df: pd.DataFrame, strategy: object) -> None:
    st.subheader("Final Shortlist")
    if df.empty:
        st.warning("No target-location profiles passed. Edit the X-Ray queries or turn off strict evidence for a wider review pool.")
        return

    source_counts = df["source"].value_counts().to_dict() if "source" in df else {}
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Profiles", len(df))
    col2.metric("LinkedIn", source_counts.get("linkedin", 0))
    col3.metric("Naukri", source_counts.get("naukri", 0))
    col4.metric("Shine", source_counts.get("shine", 0))

    email_count = 0
    if "apollo_email" in df:
        email_count += int(df["apollo_email"].astype(bool).sum())
    if "public_email" in df:
        email_count += int(df["public_email"].astype(bool).sum())
    st.metric("Email signals", email_count)

    preferred_columns = [
        "match_score",
        "match_reason",
        "source",
        "name",
        "profile_url",
        "headline",
        "location_status",
        "location_evidence",
        "public_email",
        "public_phone",
        "apollo_email",
        "apollo_phone",
        "apollo_title",
        "apollo_organization",
        "apollo_city",
        "apollo_country",
        "apollo_status",
        "source_query",
    ]
    display_df = df[[column for column in preferred_columns if column in df.columns]]
    st.dataframe(display_df, use_container_width=True, hide_index=True)

    available_sources = [
        source
        for source in SOURCE_DEFINITIONS
        if source in source_counts and source_counts[source] > 0
    ]
    if available_sources:
        tabs = st.tabs([f"{SOURCE_LABELS[source]} ({source_counts.get(source, 0)})" for source in available_sources])
        for tab, source in zip(tabs, available_sources):
            with tab:
                source_df = display_df[display_df["source"] == source]
                st.dataframe(source_df, use_container_width=True, hide_index=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    st.download_button(
        "Download shortlist CSV",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=f"scooter_recruiter_results_{timestamp}.csv",
        mime="text/csv",
    )

    with st.expander("Strategy used", expanded=False):
        st.write(
            {
                "job_titles": strategy.job_titles,
                "must_have_skills": strategy.must_have_skills,
                "location_terms": strategy.location_terms,
                "country_terms": strategy.country_terms,
                "source_queries": strategy.source_queries,
            }
        )


def main() -> None:
    inject_theme()
    render_header()
    settings = render_sidebar()

    left, right = st.columns([1.1, 0.9], gap="large")
    with left:
        uploaded_file = st.file_uploader("JD PDF", type=["pdf"], accept_multiple_files=False)
    with right:
        location = st.text_input("Target location", placeholder="Type exact location, e.g. Bengaluru")
        st.caption("Strict mode requires visible location evidence before a row reaches the final shortlist.")

    if not settings["selected_sources"]:
        st.warning("Select at least one source.")
    provider_label = SEARCH_PROVIDER_LABELS[str(settings["search_provider"])]
    if str(settings["search_provider"]) != "direct_web" and not str(settings["search_api_key"]).strip():
        st.warning(f"{provider_label} key is required for discovery.")

    can_analyze = uploaded_file is not None and bool(location.strip()) and bool(settings["selected_sources"])
    if st.button("Analyze JD", disabled=not can_analyze, use_container_width=True):
        try:
            analyze_jd(uploaded_file.getvalue(), location.strip(), settings)
            st.success("X-Ray queries are ready to review.")
        except Exception as exc:
            st.error(f"Analysis failed: {exc}")

    if "strategy" in st.session_state:
        render_query_editor(settings)
        can_run = str(settings["search_provider"]) == "direct_web" or bool(str(settings["search_api_key"]).strip())
        if st.button("Run Scooter Recruiter", disabled=not can_run, use_container_width=True):
            try:
                df, strategy = run_sourcing(settings)
                st.session_state["last_results"] = df
                st.session_state["last_strategy"] = strategy
            except Exception as exc:
                st.error(f"Sourcing failed: {exc}")

    if "last_results" in st.session_state:
        render_results(st.session_state["last_results"], st.session_state["last_strategy"])


if __name__ == "__main__":
    main()
