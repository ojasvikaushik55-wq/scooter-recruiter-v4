# Scooter Recruiter

A Streamlit sourcing app for India-first recruiter searches across LinkedIn, Naukri, and Shine.

## What It Does

1. Reads a JD PDF.
2. Uses Gemini to extract titles, skills, and target-location terms.
3. Generates editable Google X-Ray searches for LinkedIn, Naukri, and Shine.
4. Runs Google-style X-Ray discovery using direct web scraping (no key) or optional Serper/SerpApi.
5. Rejects final rows that do not show target-city evidence when strict mode is on.
6. Rejects non-India LinkedIn domains such as `ae.linkedin.com`, `se.linkedin.com`, or `nl.linkedin.com`.
7. Dedupes profile links.
8. Uses Apollo only for LinkedIn profile enrichment.
9. Exports the final shortlist as CSV.

The app does not log in to LinkedIn, Naukri, or Shine. It works from public search-result pages and optional provider APIs.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env`:

```env
GEMINI_API_KEY=your_key
SEARCH_PROVIDER=direct_web
SERPER_API_KEY=your_serper_key
SERPAPI_KEY=your_key
APOLLO_API_KEY=your_key
GEMINI_MODEL=gemini-2.5-flash
APOLLO_WEBHOOK_URL=
```

Set `SEARCH_PROVIDER=direct_web` for no-key mode. You can also set `SEARCH_PROVIDER=serper` or `SEARCH_PROVIDER=serpapi` if you want paid API fallback. You can switch this inside the sidebar.
Optional: install `duckduckgo-search` for stronger direct mode discovery coverage.

Run:

```powershell
streamlit run app.py
```

On Windows, you can also run:

```powershell
.\run_app.ps1
```

## Recommended Bengaluru Search Settings

```text
Target location: Bengaluru
Sources: LinkedIn, Naukri, Shine
Target profiles: 200
X-Ray variants per source: 24
Pages per X-Ray: 2
Results per page: 100
Strict location evidence: on
LinkedIn Apollo enrich limit: 120
```

Increase `X-Ray variants per source` and `Pages per X-Ray` when you need more links. In direct mode this sends more public search requests and can take longer.

## Editable X-Ray Stage

The app has two stages:

1. Click `Analyze JD`.
2. Review or edit the generated X-Ray queries for each source.
3. Click `Run Scooter Recruiter`.

This lets you add/remove terms before the app runs public scraping requests and Apollo enrichment.

## Location Rules

Strict mode requires visible evidence in the result title/snippet or Apollo location fields.

The generated X-Ray stays inside the requested Indian target location. If you type `Bengaluru,Karnataka,India`, the app searches Bengaluru/Bangalore/BLR and same-city locality evidence, but it does not accept broad state-only evidence such as just `Karnataka`.

For LinkedIn, the app only accepts `in.linkedin.com/in/...` profile URLs.

Foreign terms like Dubai or UAE are not added into the X-Ray. Country rejection happens inside the app filter.

The app never fabricates fallback rows. If public Google search results do not expose enough profile links for a source, the CSV will contain the genuine rows found and show the per-source counts in the UI.

## Streamlit Secrets

Use this in Streamlit Cloud:

```toml
GEMINI_API_KEY = "your_gemini_key"
SEARCH_PROVIDER = "direct_web"
SERPER_API_KEY = "your_serper_key"
SERPAPI_KEY = "your_serpapi_key"
APOLLO_API_KEY = "your_apollo_key"
GEMINI_MODEL = "gemini-2.5-flash"
APOLLO_WEBHOOK_URL = ""
```

Never upload `.env` to GitHub.
