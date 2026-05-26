from __future__ import annotations

import io
import json
import os
import re
import time
from html import unescape
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from math import ceil
from typing import Any, Iterable
from urllib.parse import parse_qs, unquote, urlsplit, urlunsplit

import requests
from pypdf import PdfReader


GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
SERPAPI_ENDPOINT = "https://serpapi.com/search.json"
SERPER_ENDPOINT = "https://google.serper.dev/search"
DDG_HTML_ENDPOINT = "https://html.duckduckgo.com/html/"
BING_WEB_ENDPOINT = "https://www.bing.com/search"
APOLLO_PEOPLE_MATCH_ENDPOINT = "https://api.apollo.io/api/v1/people/match"

DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

SEARCH_PROVIDER_LABELS = {
    "direct_web": "Direct Web Scraping",
    "serpapi": "SerpApi",
    "serper": "Serper",
}

KEYLESS_SEARCH_PROVIDERS = {"direct_web"}

DEFAULT_BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Cache-Control": "no-cache",
}

EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{4,5}(?!\w)"
)

COMMON_TECH_SKILLS = [
    "python",
    "java",
    "javascript",
    "typescript",
    "react",
    "angular",
    "node",
    "django",
    "flask",
    "fastapi",
    "aws",
    "azure",
    "gcp",
    "kubernetes",
    "docker",
    "sql",
    "postgres",
    "mysql",
    "mongodb",
    "spark",
    "airflow",
    "machine learning",
    "data science",
    "devops",
    "salesforce",
    "sap",
    "qa",
    "selenium",
]

COMMON_TITLES = [
    "software engineer",
    "senior software engineer",
    "frontend engineer",
    "backend engineer",
    "full stack engineer",
    "data engineer",
    "data scientist",
    "machine learning engineer",
    "devops engineer",
    "cloud engineer",
    "qa engineer",
    "product manager",
    "project manager",
    "business analyst",
    "sales manager",
    "account executive",
    "recruiter",
]

SOURCE_DEFINITIONS = {
    "linkedin": {
        "label": "LinkedIn",
        "site": "site:in.linkedin.com/in/",
        "allowed_domains": ["in.linkedin.com"],
        "profile_markers": ["/in/"],
        "blocked_markers": ["/pulse/", "/posts/", "/company/", "/jobs/", "/learning/", "/school/"],
        "query_terms": [],
        "negative_terms": ["jobs", "hiring", "resume", "cv", "recruiting"],
    },
    "naukri": {
        "label": "Naukri",
        "site": "site:naukri.com",
        "allowed_domains": ["naukri.com"],
        "profile_markers": ["profile", "resume", "mnjuser", "candidate", "cv", "~"],
        "blocked_markers": [
            "/job-listings",
            "/jobs",
            "/jobsearch",
            "/jobs-in-",
            "/blog",
            "/recruiter",
            "/recruiters",
            "/company",
            "/companies",
            "/campus",
            "/learning",
            "/mailers",
            "/jobspeak",
            "/fastforward",
            "/salary",
            "/reviews",
            "/profile-summary",
            "/resume-writing",
            "/career-advice",
        ],
        "query_terms": ["profile", "resume", "candidate", "mnjuser"],
        "negative_terms": ["job opening", "job listing", "hiring", "apply", "sample", "template", "examples"],
    },
    "shine": {
        "label": "Shine",
        "site": "site:shine.com",
        "allowed_domains": ["shine.com"],
        "profile_markers": ["profile", "profiles", "resume", "candidate"],
        "blocked_markers": [
            "/jobs",
            "/job-search",
            "/blog",
            "/learning",
            "/courses",
            "/career-advice",
            "/product",
            "/services",
            "/resume-builder",
        ],
        "query_terms": ["profile", "resume", "candidate", "profiles"],
        "negative_terms": ["job opening", "job listing", "hiring", "apply", "sample", "template", "services"],
    },
}

INDIA_COUNTRY_TERMS = [
    "india",
    "bharat",
    "karnataka",
    "maharashtra",
    "telangana",
    "tamil nadu",
    "delhi",
    "haryana",
    "uttar pradesh",
    "gujarat",
]

FOREIGN_LOCATION_TERMS = [
    "dubai",
    "uae",
    "united arab emirates",
    "abu dhabi",
    "sharjah",
    "singapore",
    "malaysia",
    "qatar",
    "doha",
    "saudi",
    "oman",
    "kuwait",
    "bahrain",
    "usa",
    "united states",
    "canada",
    "germany",
    "sweden",
    "netherlands",
    "china",
    "hong kong",
    "australia",
    "united kingdom",
    "london",
]

INDIA_LOCATION_PRESETS = {
    "bengaluru": [
        "bengaluru",
        "bangalore",
        "bangalore urban",
        "blr",
        "whitefield",
        "electronic city",
        "electronics city",
        "manyata tech park",
        "marathahalli",
        "koramangala",
        "indiranagar",
        "hsr layout",
        "bellandur",
        "sarjapur",
        "sarjapur road",
        "hebbal",
        "kr puram",
        "mahadevapura",
        "yelahanka",
        "btm layout",
        "jayanagar",
        "rajajinagar",
        "malleshwaram",
        "bommasandra",
        "hosur road",
        "devanahalli",
        "bengaluru east",
        "bengaluru north",
        "bengaluru south",
    ],
    "bangalore": [
        "bengaluru",
        "bangalore",
        "bangalore urban",
        "blr",
        "whitefield",
        "electronic city",
        "electronics city",
        "manyata tech park",
        "marathahalli",
        "koramangala",
        "indiranagar",
        "hsr layout",
        "bellandur",
        "sarjapur",
        "sarjapur road",
        "hebbal",
        "kr puram",
        "mahadevapura",
        "yelahanka",
        "btm layout",
        "jayanagar",
        "rajajinagar",
        "malleshwaram",
        "bommasandra",
        "hosur road",
        "devanahalli",
        "bengaluru east",
        "bengaluru north",
        "bengaluru south",
    ],
    "gurgaon": ["gurgaon", "gurugram", "udyog vihar", "cyber city", "golf course road", "sohna road"],
    "gurugram": ["gurgaon", "gurugram", "udyog vihar", "cyber city", "golf course road", "sohna road"],
    "noida": ["noida", "greater noida", "noida extension", "sector 62 noida", "sector 63 noida"],
    "delhi ncr": ["delhi ncr", "ncr", "new delhi", "delhi", "gurgaon", "gurugram", "noida"],
    "delhi": ["delhi", "new delhi", "south delhi", "north delhi", "west delhi", "east delhi"],
    "hyderabad": ["hyderabad", "secunderabad", "hitec city", "gachibowli", "madhapur", "kokapet"],
    "pune": ["pune", "hinjewadi", "wakad", "baner", "kharadi", "magarpatta", "viman nagar"],
    "mumbai": ["mumbai", "navi mumbai", "thane", "andheri", "powai", "airoli", "bkc"],
    "chennai": ["chennai", "omr", "siruseri", "guindy", "tambaram", "porur"],
    "ahmedabad": ["ahmedabad", "ahemdabad", "gandhinagar", "sg highway"],
    "kolkata": ["kolkata", "calcutta", "salt lake", "sector v kolkata", "new town kolkata"],
    "coimbatore": ["coimbatore", "kovai"],
}

INDIA_STATE_BY_LOCATION = {
    "bengaluru": "Karnataka",
    "bangalore": "Karnataka",
    "gurgaon": "Haryana",
    "gurugram": "Haryana",
    "noida": "Uttar Pradesh",
    "delhi": "Delhi",
    "delhi ncr": "Delhi NCR",
    "hyderabad": "Telangana",
    "pune": "Maharashtra",
    "mumbai": "Maharashtra",
    "chennai": "Tamil Nadu",
    "ahmedabad": "Gujarat",
    "kolkata": "West Bengal",
    "coimbatore": "Tamil Nadu",
}


class SourcingError(RuntimeError):
    """Raised when an upstream sourcing provider returns an unusable response."""


@dataclass
class SearchStrategy:
    job_titles: list[str] = field(default_factory=list)
    must_have_skills: list[str] = field(default_factory=list)
    location_terms: list[str] = field(default_factory=list)
    country_terms: list[str] = field(default_factory=lambda: ["India"])
    excluded_location_terms: list[str] = field(default_factory=lambda: FOREIGN_LOCATION_TERMS.copy())
    negative_terms: list[str] = field(default_factory=lambda: ["jobs", "hiring", "resume", "sample"])
    xray_query: str = ""
    search_queries: list[str] = field(default_factory=list)
    source_queries: dict[str, list[str]] = field(default_factory=dict)
    target_location: str = ""
    country: str = "India"
    radius_km: int = 30
    reasoning: str = ""

    def normalized(self, fallback_location: str) -> "SearchStrategy":
        self.job_titles = _unique_nonempty(self.job_titles)[:5]
        self.must_have_skills = _unique_nonempty(self.must_have_skills)[:8]
        requested_location_terms = list(self.location_terms or [])
        canonical_location = _canonical_search_location(fallback_location)
        self.target_location = canonical_location or self.target_location or fallback_location
        self.location_terms = build_target_location_terms(
            fallback_location=fallback_location,
            model_location_terms=requested_location_terms,
        )[:18]
        if not self.location_terms:
            self.location_terms = [canonical_location or fallback_location]
        self.country_terms = _unique_nonempty(
            [*infer_country_terms(fallback_location), *list(self.country_terms or [])]
        )[:12]
        self.excluded_location_terms = _unique_nonempty(
            self.excluded_location_terms or FOREIGN_LOCATION_TERMS
        )[:40]
        self.negative_terms = [
            term
            for term in _unique_nonempty(self.negative_terms)
            if term.lower() not in {item.lower() for item in FOREIGN_LOCATION_TERMS}
        ][:10]
        if not self.xray_query:
            self.xray_query = compose_xray_query(self)
        self.search_queries = _unique_nonempty(self.search_queries or [self.xray_query])
        return self


@dataclass
class Candidate:
    name: str
    linkedin_url: str
    source: str = "linkedin"
    profile_url: str = ""
    headline: str = ""
    source_title: str = ""
    source_snippet: str = ""
    source_position: int | None = None
    source_query: str = ""
    public_email: str = ""
    public_phone: str = ""
    apollo_email: str = ""
    apollo_phone: str = ""
    apollo_title: str = ""
    apollo_organization: str = ""
    apollo_city: str = ""
    apollo_country: str = ""
    apollo_status: str = "not_enriched"
    match_score: int = 0
    match_reason: str = ""
    location_evidence: str = ""
    location_status: str = "unchecked"

    def __post_init__(self) -> None:
        if not self.profile_url:
            self.profile_url = self.linkedin_url
        if self.source != "linkedin":
            self.linkedin_url = ""

    def to_row(self) -> dict[str, Any]:
        return asdict(self)


def extract_pdf_text(file_bytes: bytes) -> str:
    """Extract readable text from a PDF upload."""
    if not file_bytes:
        raise ValueError("The uploaded PDF is empty.")

    reader = PdfReader(io.BytesIO(file_bytes))
    text_parts: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            text_parts.append(text.strip())

    text = "\n\n".join(text_parts).strip()
    if not text:
        raise ValueError("No selectable text was found in the PDF. Try a text-based JD PDF.")
    return text


def generate_search_strategy(
    jd_text: str,
    location: str,
    gemini_api_key: str | None,
    model: str = DEFAULT_GEMINI_MODEL,
    radius_km: int = 30,
) -> SearchStrategy:
    if not jd_text.strip():
        raise ValueError("JD text is required.")
    if not location.strip():
        raise ValueError("Location is required.")

    if not gemini_api_key:
        return fallback_strategy(jd_text, location)

    prompt = f"""
You are a technical sourcing analyst. Analyze the job description and location, then produce search inputs.

Return valid JSON only, matching this shape:
{{
  "job_titles": ["Title 1", "Title 2"],
  "must_have_skills": ["skill 1", "skill 2", "skill 3"],
  "location_terms": ["exact target city/locality and common same-city aliases only"],
  "country": "India",
  "country_terms": ["India", "state or region"],
  "negative_terms": ["jobs", "hiring", "resume"],
  "reasoning": "short explanation"
}}

Rules:
- Pick 2 to 4 role titles a recruiter would actually search for.
- Pick 3 to 6 hard skills or domain terms that matter most.
- Use only the exact target city/locality and same-city aliases for search location.
- Do not add nearby non-target hubs, radius towns, states, countries, or foreign places as location terms.
- If the location is in India, keep the country as India and include Indian state/city terms.
- Do not add foreign place names to negative_terms.
- Do not invent contact details.
- Do not include markdown.

Location: {location}

Job description:
{jd_text[:12000]}
""".strip()

    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.15,
            "response_mime_type": "application/json",
        },
    }
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": gemini_api_key,
    }

    url = GEMINI_ENDPOINT.format(model=model)
    response = requests.post(url, headers=headers, json=payload, timeout=45)
    if response.status_code >= 400:
        raise SourcingError(f"Gemini returned {response.status_code}: {_short_response(response)}")

    data = response.json()
    text = _extract_gemini_text(data)
    strategy_data = _loads_json_object(text)
    strategy = SearchStrategy(
        job_titles=strategy_data.get("job_titles", []),
        must_have_skills=strategy_data.get("must_have_skills", []),
        location_terms=strategy_data.get("location_terms", []),
        country_terms=strategy_data.get("country_terms", []),
        excluded_location_terms=strategy_data.get("excluded_location_terms", []),
        negative_terms=strategy_data.get("negative_terms", []),
        target_location=location,
        country=strategy_data.get("country", "India"),
        radius_km=radius_km,
        reasoning=strategy_data.get("reasoning", ""),
    ).normalized(location)
    strategy.xray_query = compose_xray_query(strategy)
    strategy.search_queries = build_query_variants(strategy)
    strategy.source_queries = build_all_source_queries(strategy)
    return strategy


def fallback_strategy(jd_text: str, location: str) -> SearchStrategy:
    text_lower = jd_text.lower()
    titles = [title.title() for title in COMMON_TITLES if title in text_lower]
    skills = [skill for skill in COMMON_TECH_SKILLS if skill in text_lower]

    if not titles:
        titles = _titles_from_first_lines(jd_text)
    if not titles:
        titles = ["Software Engineer"]

    strategy = SearchStrategy(
        job_titles=titles[:4],
        must_have_skills=skills[:6],
        location_terms=[location],
        country_terms=infer_country_terms(location),
        target_location=location,
        radius_km=30,
        reasoning="Built with local heuristics because no Gemini key was provided.",
    ).normalized(location)
    strategy.xray_query = compose_xray_query(strategy)
    strategy.search_queries = build_query_variants(strategy)
    strategy.source_queries = build_all_source_queries(strategy)
    return strategy


def compose_xray_query(strategy: SearchStrategy) -> str:
    title_part = _or_group(strategy.job_titles)
    location_part = _or_group(strategy.location_terms[:6])
    skill_part = _or_group(strategy.must_have_skills[:4])
    negative_part = _negative_query(strategy.negative_terms)

    parts = [SOURCE_DEFINITIONS["linkedin"]["site"]]
    if title_part:
        parts.append(title_part)
    if location_part:
        parts.append(location_part)
    if skill_part:
        parts.append(skill_part)
    if negative_part:
        parts.append(negative_part)
    return " ".join(parts)


def build_query_variants(strategy: SearchStrategy, max_variants: int = 12) -> list[str]:
    """Create diversified LinkedIn X-Ray searches for backward compatibility."""
    return build_source_query_variants(strategy, "linkedin", max_variants)


def build_all_source_queries(
    strategy: SearchStrategy,
    selected_sources: Iterable[str] | None = None,
    max_variants_per_source: int = 12,
) -> dict[str, list[str]]:
    sources = list(selected_sources or SOURCE_DEFINITIONS.keys())
    return {
        source: build_source_query_variants(strategy, source, max_variants_per_source)
        for source in sources
        if source in SOURCE_DEFINITIONS
    }


def build_source_query_variants(
    strategy: SearchStrategy,
    source: str = "linkedin",
    max_variants: int = 12,
) -> list[str]:
    """Create diversified source-specific Google X-Ray searches."""
    source_config = SOURCE_DEFINITIONS.get(source, SOURCE_DEFINITIONS["linkedin"])
    titles = _unique_nonempty(strategy.job_titles) or ["Software Engineer"]
    skills = _unique_nonempty(strategy.must_have_skills)
    locations = _unique_nonempty(strategy.location_terms) or [_canonical_search_location(strategy.target_location)]
    query_terms = _unique_nonempty(source_config.get("query_terms", []))
    negative_terms = _unique_nonempty(source_config.get("negative_terms", []))
    negative_part = _negative_query(negative_terms)
    site = str(source_config["site"])

    queries: list[str] = []

    title_group = _or_group(titles[:5])
    location_group = _or_group(locations[:6])
    skill_group = _or_group(skills[:4])
    query_term_group = _or_group(query_terms)
    country_group = _or_group(term for term in strategy.country_terms if len(term.strip()) > 2)

    if title_group and location_group:
        queries.append(
            _join_query_parts([site, title_group, location_group, query_term_group, negative_part])
        )
    if title_group and skill_group:
        queries.append(
            _join_query_parts([site, title_group, skill_group, location_group, query_term_group, negative_part])
        )

    if source != "linkedin" and title_group and location_group:
        queries.append(
            _join_query_parts([site, title_group, location_group, country_group, query_term_group, negative_part])
        )

    for title in titles[:5]:
        for location in locations[:8]:
            queries.append(
                _join_query_parts(
                    [
                        site,
                        _quoted(title),
                        _quoted(location),
                        _or_group(skills[:3]),
                        query_term_group,
                        negative_part,
                    ]
                )
            )

    for title in titles[:5]:
        queries.append(
            _join_query_parts(
                [
                    site,
                    _quoted(title),
                    location_group,
                    query_term_group,
                    negative_part,
                ]
            )
        )

    for title in titles[:4]:
        for skill in skills[:6]:
            queries.append(
                _join_query_parts(
                    [
                        site,
                        _quoted(title),
                        _quoted(skill),
                        location_group,
                        query_term_group,
                        negative_part,
                    ]
                )
            )

    for skill in skills[:6]:
        queries.append(
            _join_query_parts(
                [
                    site,
                    title_group,
                    _quoted(skill),
                    location_group,
                    query_term_group,
                    negative_part,
                ]
            )
        )

    for location in locations[:8]:
        queries.append(
            _join_query_parts(
                [
                    site,
                    title_group,
                    _quoted(location),
                    query_term_group,
                    negative_part,
                ]
            )
        )

    if source == "linkedin":
        for title in titles[:4]:
            queries.append(
                _join_query_parts(
                    [
                        site,
                        f'intitle:{_quoted(title)}',
                        location_group,
                        skill_group,
                        negative_part,
                    ]
                )
            )

    cleaned_queries = [
        query
        for query in _unique_nonempty(queries)
        if _query_mentions_any_location(query, locations) and len(query) <= 650
    ]
    return cleaned_queries[: max(1, max_variants)]


def search_linkedin_profile_pool(
    strategy: SearchStrategy,
    serpapi_key: str,
    target_count: int = 60,
    max_queries: int = 12,
    pages_per_query: int = 1,
    results_per_page: int = 50,
    search_provider: str = "serpapi",
) -> list[Candidate]:
    """Run multiple X-Ray variants and return a deduped LinkedIn profile pool."""
    return search_profile_pool(
        strategy=strategy,
        search_api_key=serpapi_key,
        queries_by_source={"linkedin": build_query_variants(strategy, max_queries)},
        target_count=target_count,
        pages_per_query=pages_per_query,
        results_per_page=results_per_page,
        strict_location=True,
        search_provider=search_provider,
    )


def search_profile_pool(
    strategy: SearchStrategy,
    queries_by_source: dict[str, list[str]],
    search_api_key: str | None = None,
    serpapi_key: str | None = None,
    target_count: int = 60,
    pages_per_query: int = 1,
    results_per_page: int = 50,
    strict_location: bool = True,
    concurrent_searches: int = 6,
    search_provider: str = "serpapi",
) -> list[Candidate]:
    """Run source-specific X-Ray searches and return a deduped, location-filtered pool."""
    provider = normalize_search_provider(search_provider)
    api_key = (search_api_key or serpapi_key or "").strip()
    if provider not in KEYLESS_SEARCH_PROVIDERS and not api_key:
        raise ValueError(f"{SEARCH_PROVIDER_LABELS[provider]} key is required for profile discovery.")

    target_count = max(1, min(target_count, 500))
    pages_per_query = max(1, min(pages_per_query, 8))
    results_per_page = max(10, min(results_per_page, 100))
    concurrent_searches = max(1, min(concurrent_searches, 10))
    pool_target = min(1200, max(target_count + 150, int(target_count * 2.5)))

    pool: list[Candidate] = []
    seen: set[str] = set()
    strategy.source_queries = {
        source: _unique_nonempty(queries)
        for source, queries in queries_by_source.items()
        if source in SOURCE_DEFINITIONS
    }
    strategy.search_queries = [
        query for queries in strategy.source_queries.values() for query in queries
    ]

    source_names = list(strategy.source_queries)
    max_query_count = max((len(queries) for queries in strategy.source_queries.values()), default=0)
    source_targets = _source_pool_targets(source_names, target_count)
    jobs: list[tuple[str, str]] = []

    for query_index in range(max_query_count):
        for source in source_names:
            queries = strategy.source_queries[source]
            if query_index >= len(queries):
                continue
            jobs.append((source, queries[query_index]))

    chunk_size = max(concurrent_searches, concurrent_searches * 3)
    for chunk in _chunks(jobs, chunk_size):
        with ThreadPoolExecutor(max_workers=min(concurrent_searches, len(chunk))) as executor:
            future_to_job = {
                executor.submit(
                    search_profiles_from_query,
                    source,
                    query,
                    api_key,
                    pages_per_query,
                    results_per_page,
                    provider,
                ): (source, query)
                for source, query in chunk
            }
            for future in as_completed(future_to_job):
                _, query = future_to_job[future]
                candidates = future.result()
                for candidate in candidates:
                    candidate.source_query = query
                    key = _candidate_dedupe_key(candidate)
                    if not key or key in seen:
                        continue
                    if strict_location and not passes_location_filter(candidate, strategy):
                        continue
                    seen.add(key)
                    pool.append(candidate)

        if len(pool) >= pool_target or _source_targets_met(pool, source_targets, target_count):
            return pool

    return pool


def search_linkedin_profiles(
    search_query: str,
    serpapi_key: str,
    pages: int = 2,
    results_per_page: int = 50,
    search_provider: str = "serpapi",
) -> list[Candidate]:
    return search_profiles_from_query(
        "linkedin",
        search_query,
        serpapi_key,
        pages,
        results_per_page,
        search_provider,
    )


def search_profiles_from_query(
    source: str,
    search_query: str,
    search_api_key: str,
    pages: int = 2,
    results_per_page: int = 50,
    search_provider: str = "serpapi",
) -> list[Candidate]:
    provider = normalize_search_provider(search_provider)
    if provider not in KEYLESS_SEARCH_PROVIDERS and not search_api_key:
        raise ValueError(f"{SEARCH_PROVIDER_LABELS[provider]} key is required for profile discovery.")
    if source not in SOURCE_DEFINITIONS:
        raise ValueError(f"Unknown source: {source}")

    candidates: list[Candidate] = []
    pages = max(1, min(pages, 8))
    results_per_page = max(10, min(results_per_page, 100))

    for page in range(pages):
        organic_results = _search_provider_organic_results(
            provider=provider,
            api_key=search_api_key,
            search_query=search_query,
            page=page,
            results_per_page=results_per_page,
        )
        if not organic_results:
            break

        for result in organic_results:
            link = result.get("link") or ""
            if not _looks_like_source_profile(link, source):
                continue

            title = result.get("title") or ""
            snippet = result.get("snippet") or ""
            if not _is_probably_profile_result(source, link, title, snippet):
                continue

            public_emails, public_phones = extract_contacts(f"{title}\n{snippet}")
            profile_url = clean_profile_url(link)
            candidates.append(
                Candidate(
                    name=clean_name_from_title(title),
                    linkedin_url=profile_url if source == "linkedin" else "",
                    source=source,
                    profile_url=profile_url,
                    headline=snippet,
                    source_title=title,
                    source_snippet=snippet,
                    source_position=result.get("position"),
                    source_query=search_query,
                    public_email=", ".join(public_emails),
                    public_phone=", ".join(public_phones),
                )
            )

    return dedupe_candidates(candidates)


def normalize_search_provider(provider: str | None) -> str:
    aliases = {
        "direct_web": "direct_web",
        "direct": "direct_web",
        "web": "direct_web",
        "scrape": "direct_web",
        "scraping": "direct_web",
        "no_api": "direct_web",
        "noapi": "direct_web",
        "no-key": "direct_web",
        "nokey": "direct_web",
        "serpapi": "serpapi",
        "serp api": "serpapi",
        "serp": "serpapi",
        "serper": "serper",
        "serperapi": "serper",
        "serper api": "serper",
        "serper.dev": "serper",
    }
    key = str(provider or "serpapi").strip().lower()
    normalized = aliases.get(key)
    if not normalized:
        allowed = ", ".join(SEARCH_PROVIDER_LABELS.values())
        raise ValueError(f"Unknown search provider '{provider}'. Choose one of: {allowed}.")
    return normalized


def _search_provider_organic_results(
    provider: str,
    api_key: str,
    search_query: str,
    page: int,
    results_per_page: int,
) -> list[dict[str, Any]]:
    if provider == "direct_web":
        return _direct_web_organic_results(search_query, page, results_per_page)
    if provider == "serper":
        return _serper_organic_results(api_key, search_query, page, results_per_page)
    return _serpapi_organic_results(api_key, search_query, page, results_per_page)


def _serpapi_organic_results(
    api_key: str,
    search_query: str,
    page: int,
    results_per_page: int,
) -> list[dict[str, Any]]:
    params = {
        "engine": "google",
        "q": search_query,
        "num": results_per_page,
        "start": page * results_per_page,
        "api_key": api_key,
        "gl": "in",
        "hl": "en",
    }
    response = requests.get(SERPAPI_ENDPOINT, params=params, timeout=45)
    if response.status_code >= 400:
        raise SourcingError(f"SerpApi returned {response.status_code}: {_short_response(response)}")

    try:
        data = response.json()
    except ValueError as exc:
        raise SourcingError("SerpApi returned invalid JSON.") from exc
    return data.get("organic_results") or []


def _serper_organic_results(
    api_key: str,
    search_query: str,
    page: int,
    results_per_page: int,
) -> list[dict[str, Any]]:
    headers = {
        "X-API-KEY": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "q": search_query,
        "num": results_per_page,
        "page": page + 1,
        "gl": "in",
        "hl": "en",
    }
    response = requests.post(SERPER_ENDPOINT, headers=headers, json=payload, timeout=45)
    if response.status_code >= 400:
        raise SourcingError(f"Serper returned {response.status_code}: {_short_response(response)}")

    try:
        data = response.json()
    except ValueError as exc:
        raise SourcingError("Serper returned invalid JSON.") from exc
    return data.get("organic") or []


def _direct_web_organic_results(
    search_query: str,
    page: int,
    results_per_page: int,
) -> list[dict[str, Any]]:
    combined: list[dict[str, Any]] = []
    combined.extend(_ddgs_text_results(search_query, page, results_per_page))
    combined.extend(_duckduckgo_html_results(search_query, page, results_per_page))

    # When DDG is sparse or blocked, backfill from Bing web search HTML.
    if len(combined) < max(8, results_per_page // 3):
        combined.extend(_bing_html_results(search_query, page, results_per_page))

    deduped: list[dict[str, Any]] = []
    seen_links: set[str] = set()
    for item in combined:
        raw_link = str(item.get("link") or "").strip()
        if not raw_link:
            continue
        link = _extract_real_target_url(raw_link)
        if not link:
            continue
        key = clean_profile_url(link).lower().rstrip("/")
        if key in seen_links:
            continue
        seen_links.add(key)
        deduped.append(
            {
                "title": item.get("title", ""),
                "link": link,
                "snippet": item.get("snippet", ""),
                "position": len(deduped) + 1,
            }
        )

    return deduped[:results_per_page]


def _ddgs_text_results(
    search_query: str,
    page: int,
    results_per_page: int,
) -> list[dict[str, Any]]:
    ddgs_cls = None
    try:
        from ddgs import DDGS as ddgs_cls  # type: ignore
    except Exception:
        try:
            from duckduckgo_search import DDGS as ddgs_cls  # type: ignore
        except Exception:
            ddgs_cls = None

    if not ddgs_cls:
        return []

    try:
        with ddgs_cls() as ddgs:
            try:
                rows = list(
                    ddgs.text(
                        search_query,
                        region="in-en",
                        safesearch="off",
                        max_results=results_per_page,
                        page=max(1, page + 1),
                    )
                )
            except TypeError:
                rows = list(
                    ddgs.text(
                        search_query,
                        region="in-en",
                        safesearch="off",
                        max_results=max(results_per_page * (page + 1), results_per_page),
                    )
                )
    except Exception:
        return []

    normalized: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        link = row.get("href") or row.get("url") or row.get("link") or ""
        title = row.get("title") or ""
        snippet = row.get("body") or row.get("snippet") or ""
        normalized.append(
            {
                "title": str(title),
                "link": str(link),
                "snippet": str(snippet),
            }
        )
    return normalized


def _duckduckgo_html_results(
    search_query: str,
    page: int,
    results_per_page: int,
) -> list[dict[str, Any]]:
    payload = {
        "q": search_query,
        "s": str(page * results_per_page),
    }
    try:
        response = requests.post(
            DDG_HTML_ENDPOINT,
            data=payload,
            headers=DEFAULT_BROWSER_HEADERS,
            timeout=35,
            allow_redirects=True,
        )
    except requests.RequestException:
        return []
    if response.status_code >= 400:
        return []

    html_text = response.text or ""
    results: list[dict[str, Any]] = []
    anchor_pattern = re.compile(
        r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
        flags=re.IGNORECASE | re.DOTALL,
    )
    snippet_pattern = re.compile(
        r'class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</',
        flags=re.IGNORECASE | re.DOTALL,
    )

    matches = list(anchor_pattern.finditer(html_text))
    for index, match in enumerate(matches):
        raw_href = unescape(match.group(1))
        title = _clean_html_text(match.group(2))
        block_end = matches[index + 1].start() if index + 1 < len(matches) else len(html_text)
        block = html_text[match.start() : block_end]
        snippet_match = snippet_pattern.search(block)
        snippet = _clean_html_text(snippet_match.group(1)) if snippet_match else ""
        results.append({"title": title, "link": raw_href, "snippet": snippet})

    if not results:
        return _extract_fallback_anchor_results(html_text)
    return results


def _bing_html_results(
    search_query: str,
    page: int,
    results_per_page: int,
) -> list[dict[str, Any]]:
    params = {
        "q": search_query,
        "first": page * results_per_page + 1,
        "count": results_per_page,
        "setlang": "en-in",
        "cc": "IN",
    }
    try:
        response = requests.get(
            BING_WEB_ENDPOINT,
            params=params,
            headers=DEFAULT_BROWSER_HEADERS,
            timeout=35,
        )
    except requests.RequestException:
        return []
    if response.status_code >= 400:
        return []

    html_text = response.text or ""
    results: list[dict[str, Any]] = []
    block_pattern = re.compile(r'<li[^>]*class="[^"]*\bb_algo\b[^"]*"[^>]*>(.*?)</li>', flags=re.IGNORECASE | re.DOTALL)
    anchor_pattern = re.compile(r'<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', flags=re.IGNORECASE | re.DOTALL)
    snippet_pattern = re.compile(r"<p>(.*?)</p>", flags=re.IGNORECASE | re.DOTALL)

    for block_match in block_pattern.finditer(html_text):
        block = block_match.group(1)
        anchor_match = anchor_pattern.search(block)
        if not anchor_match:
            continue
        raw_href = unescape(anchor_match.group(1))
        title = _clean_html_text(anchor_match.group(2))
        snippet_match = snippet_pattern.search(block)
        snippet = _clean_html_text(snippet_match.group(1)) if snippet_match else ""
        results.append({"title": title, "link": raw_href, "snippet": snippet})

    if not results:
        return _extract_fallback_anchor_results(html_text)
    return results


def _extract_real_target_url(url: str) -> str:
    raw = str(url or "").strip()
    if not raw:
        return ""
    if raw.startswith("//"):
        raw = f"https:{raw}"

    split = urlsplit(raw)
    query = parse_qs(split.query)
    if "uddg" in query:
        return unquote(query["uddg"][0])
    if "u" in query and "bing.com/aclick" in raw:
        return unquote(query["u"][0])
    return raw


def _extract_fallback_anchor_results(html_text: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for match in re.finditer(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html_text, flags=re.IGNORECASE | re.DOTALL):
        href = unescape(match.group(1))
        title = _clean_html_text(match.group(2))
        if not href or href.startswith("#"):
            continue
        results.append({"title": title, "link": href, "snippet": ""})
    return results


def _clean_html_text(value: str) -> str:
    text = unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    text = re.sub(r"\s+", " ", text).strip()
    return text


def enrich_candidates_with_apollo(
    candidates: list[Candidate],
    apollo_api_key: str | None,
    reveal_personal_emails: bool = False,
    reveal_phone_number: bool = False,
    webhook_url: str | None = None,
    max_enrich: int = 50,
    delay_seconds: float = 0.25,
) -> list[Candidate]:
    if not apollo_api_key:
        for candidate in candidates:
            candidate.apollo_status = "skipped_missing_key"
        return candidates

    if reveal_phone_number and not webhook_url:
        raise ValueError("Apollo phone reveal requires a public HTTPS webhook URL.")

    max_enrich = max(0, min(max_enrich, len(candidates)))
    enriched: list[Candidate] = []
    enriched_linkedin_count = 0

    for candidate in candidates:
        if candidate.source != "linkedin":
            candidate.apollo_status = "not_applicable"
            enriched.append(candidate)
            continue

        if enriched_linkedin_count >= max_enrich:
            candidate.apollo_status = "skipped_limit"
            enriched.append(candidate)
            continue
        enriched_linkedin_count += 1

        payload: dict[str, Any] = {
            "name": candidate.name,
            "linkedin_url": candidate.linkedin_url or candidate.profile_url,
        }
        if reveal_personal_emails:
            payload["reveal_personal_emails"] = "true"
        if reveal_phone_number:
            payload["reveal_phone_number"] = "true"
            payload["webhook_url"] = webhook_url

        try:
            response = _apollo_people_match(apollo_api_key, payload)
            candidate.apollo_status = f"http_{response.status_code}"
            if response.status_code == 200:
                _apply_apollo_response(candidate, response.json())
            elif response.status_code == 429:
                candidate.apollo_status = "rate_limited"
            elif response.status_code == 401:
                candidate.apollo_status = "unauthorized"
            else:
                candidate.apollo_status = f"error_{response.status_code}"
        except requests.RequestException as exc:
            candidate.apollo_status = f"request_error: {exc.__class__.__name__}"
        except ValueError:
            candidate.apollo_status = "invalid_json"

        enriched.append(candidate)
        time.sleep(delay_seconds)

    return enriched


def score_candidates(candidates: list[Candidate], strategy: SearchStrategy) -> list[Candidate]:
    title_terms = [term.lower() for term in strategy.job_titles]
    skill_terms = [term.lower() for term in strategy.must_have_skills]
    location_terms = [term.lower() for term in strategy.location_terms]
    country_terms = [term.lower() for term in strategy.country_terms if len(term.strip()) > 2]

    for candidate in candidates:
        haystack = " ".join(
            [
                candidate.name,
                candidate.source,
                candidate.profile_url,
                candidate.headline,
                candidate.source_title,
                candidate.source_snippet,
                candidate.apollo_title,
                candidate.apollo_organization,
                candidate.apollo_city,
                candidate.apollo_country,
            ]
        ).lower()

        score = 0
        reasons: list[str] = []
        if any(term and term in haystack for term in title_terms):
            score += 45
            reasons.append("title")
        matched_skills = [term for term in skill_terms if term and term in haystack]
        if matched_skills:
            score += min(35, 18 * len(matched_skills))
            reasons.append("skills")
        if any(_term_in_text(term, haystack) for term in location_terms):
            score += 20
            reasons.append("location")
        if any(_term_in_text(term, haystack) for term in country_terms):
            score += 10
            reasons.append("country")
        if candidate.location_status == "verified":
            score += 10
            reasons.append("verified location")

        candidate.match_score = min(score, 100)
        candidate.match_reason = ", ".join(reasons) or "weak text match"

    return sorted(candidates, key=lambda item: item.match_score, reverse=True)


def select_balanced_candidates(
    candidates: list[Candidate],
    selected_sources: Iterable[str],
    target_count: int,
) -> list[Candidate]:
    """Keep the shortlist source-balanced when enough source results exist."""
    target_count = max(1, min(int(target_count), 500))
    sources = [source for source in selected_sources if source in SOURCE_DEFINITIONS]
    if not sources:
        sources = _unique_nonempty(candidate.source for candidate in candidates)
    if len(sources) <= 1:
        return candidates[:target_count]

    grouped: dict[str, list[Candidate]] = {
        source: [candidate for candidate in candidates if candidate.source == source]
        for source in sources
    }
    base_quota = max(1, target_count // len(sources))
    selected: list[Candidate] = []
    seen: set[str] = set()

    for source in sources:
        for candidate in grouped.get(source, [])[:base_quota]:
            key = _candidate_dedupe_key(candidate)
            if key and key not in seen:
                seen.add(key)
                selected.append(candidate)

    for candidate in candidates:
        if len(selected) >= target_count:
            break
        key = _candidate_dedupe_key(candidate)
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        selected.append(candidate)

    return sorted(selected[:target_count], key=lambda item: item.match_score, reverse=True)


def filter_candidates_by_location(
    candidates: Iterable[Candidate],
    strategy: SearchStrategy,
    strict: bool = True,
) -> list[Candidate]:
    if not strict:
        return list(candidates)
    return [candidate for candidate in candidates if passes_location_filter(candidate, strategy)]


def passes_location_filter(candidate: Candidate, strategy: SearchStrategy) -> bool:
    if candidate.source == "linkedin" and not _is_india_linkedin_url(candidate.profile_url or candidate.linkedin_url):
        candidate.location_status = "rejected_non_india_linkedin_domain"
        return False

    haystack = _candidate_location_haystack(candidate)
    matched_terms = [term for term in strategy.location_terms if _term_in_text(term, haystack)]
    country_terms = [term for term in strategy.country_terms if _term_in_text(term, haystack)]
    foreign_terms = [term for term in strategy.excluded_location_terms if _term_in_text(term, haystack)]

    if candidate.apollo_country and candidate.apollo_country.strip().lower() not in {"india", "in"}:
        candidate.location_status = f"rejected_apollo_country_{candidate.apollo_country}"
        return False

    if matched_terms:
        candidate.location_status = "verified"
        country_part = f"; country: {', '.join(country_terms[:3])}" if country_terms else ""
        candidate.location_evidence = f"matched: {', '.join(matched_terms[:5])}{country_part}"
        return True

    if foreign_terms:
        candidate.location_status = f"rejected_foreign_terms_{', '.join(foreign_terms[:3])}"
    else:
        candidate.location_status = "rejected_no_location_evidence"
    return False


def extract_contacts(text: str) -> tuple[list[str], list[str]]:
    emails = sorted(set(match.group(0) for match in EMAIL_RE.finditer(text or "")))
    raw_phones = [match.group(0) for match in PHONE_RE.finditer(text or "")]
    phones = sorted(set(_normalize_phone(phone) for phone in raw_phones if _is_plausible_phone(phone)))
    return emails, phones


def dedupe_candidates(candidates: Iterable[Candidate]) -> list[Candidate]:
    seen: set[str] = set()
    deduped: list[Candidate] = []
    for candidate in candidates:
        key = _candidate_dedupe_key(candidate)
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append(candidate)
    return deduped


def candidates_to_rows(candidates: Iterable[Candidate]) -> list[dict[str, Any]]:
    return [candidate.to_row() for candidate in candidates]


def clean_linkedin_url(url: str) -> str:
    return clean_profile_url(url)


def clean_profile_url(url: str) -> str:
    raw_url = url.strip()
    if raw_url.startswith("www."):
        raw_url = f"https://{raw_url}"
    split = urlsplit(raw_url)
    if not split.netloc and split.path.startswith("linkedin.com/"):
        split = urlsplit(f"https://{split.path}")
    path = split.path.rstrip("/")
    return urlunsplit((split.scheme or "https", split.netloc.lower(), path, "", ""))


def clean_name_from_title(title: str) -> str:
    title = re.sub(r"\s*\|\s*(LinkedIn|Naukri|Shine).*$", "", title or "", flags=re.IGNORECASE)
    title = re.sub(r"\s*-\s*(LinkedIn|Naukri|Shine).*$", "", title, flags=re.IGNORECASE)
    title = re.sub(r"\s*\|\s*(Resume|Profile).*$", "", title, flags=re.IGNORECASE)
    title = re.split(r"\s[-|]\s", title)[0]
    cleaned = re.sub(r"\s+", " ", title).strip(" -|")
    return cleaned or "Unknown"


def _apply_apollo_response(candidate: Candidate, data: dict[str, Any]) -> None:
    person = data.get("person") or data.get("contact") or {}
    if not person:
        candidate.apollo_status = "not_found"
        return

    candidate.apollo_status = "matched"
    candidate.apollo_email = _first_present(
        person.get("email"),
        person.get("personal_email"),
        person.get("work_email"),
        _first_from_list(person.get("personal_emails")),
        _first_from_list(person.get("email_addresses")),
    )
    candidate.apollo_phone = _first_present(
        person.get("phone_number"),
        person.get("mobile_phone"),
        person.get("work_phone"),
        person.get("sanitized_phone"),
        _first_phone_from_list(person.get("phone_numbers")),
    )
    candidate.apollo_title = person.get("title") or ""
    organization = person.get("organization") or {}
    candidate.apollo_organization = (
        person.get("organization_name")
        or organization.get("name")
        or person.get("account", {}).get("name", "")
        or ""
    )
    candidate.apollo_city = person.get("city") or ""
    candidate.apollo_country = person.get("country") or ""


def _apollo_people_match(api_key: str, payload: dict[str, Any]) -> requests.Response:
    bearer_headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    response = requests.post(
        APOLLO_PEOPLE_MATCH_ENDPOINT,
        headers=bearer_headers,
        params=payload,
        timeout=35,
    )
    if response.status_code != 401:
        return response

    legacy_headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "x-api-key": api_key,
    }
    return requests.post(
        APOLLO_PEOPLE_MATCH_ENDPOINT,
        headers=legacy_headers,
        params=payload,
        timeout=35,
    )


def _extract_gemini_text(data: dict[str, Any]) -> str:
    candidates = data.get("candidates") or []
    if not candidates:
        raise SourcingError("Gemini returned no candidates.")

    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts).strip()
    if not text:
        raise SourcingError("Gemini returned an empty response.")
    return text


def _loads_json_object(text: str) -> dict[str, Any]:
    stripped = text.strip()
    stripped = re.sub(r"^```(?:json)?\s*", "", stripped, flags=re.IGNORECASE)
    stripped = re.sub(r"\s*```$", "", stripped)

    try:
        data = json.loads(stripped)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", stripped, flags=re.DOTALL)
        if not match:
            raise SourcingError("Gemini response was not JSON.")
        data = json.loads(match.group(0))

    if not isinstance(data, dict):
        raise SourcingError("Gemini response JSON was not an object.")
    return data


def _looks_like_linkedin_profile(url: str) -> bool:
    return _looks_like_source_profile(url, "linkedin")


def _looks_like_source_profile(url: str, source: str) -> bool:
    source_config = SOURCE_DEFINITIONS[source]
    cleaned = clean_profile_url(url)
    split = urlsplit(cleaned)
    netloc = split.netloc.lower()
    path = split.path.lower()

    allowed_domains = source_config.get("allowed_domains", [])
    if not any(netloc == domain or netloc.endswith(f".{domain}") for domain in allowed_domains):
        return False

    blocked_markers = source_config.get("blocked_markers", [])
    if any(marker in path for marker in blocked_markers):
        return False

    profile_markers = source_config.get("profile_markers", [])
    if source == "linkedin":
        return netloc == "in.linkedin.com" and "/in/" in path

    combined = f"{path} {cleaned.lower()}"
    if source == "naukri" and netloc.startswith("resume."):
        return bool(path.strip("/"))
    return bool(path.strip("/")) and any(marker in combined for marker in profile_markers)


def _is_probably_profile_result(source: str, url: str, title: str, snippet: str) -> bool:
    text = f"{title} {snippet}".lower()
    cleaned_url = clean_profile_url(url).lower()

    generic_reject_terms = [
        "job opening",
        "job openings",
        "job listing",
        "job listings",
        "apply now",
        "salary",
        "resume writing",
        "resume builder",
        "featured profile",
        "profile summary",
        "sample resume",
        "resume sample",
        "template",
        "course",
        "courses",
        "career advice",
    ]
    if any(term in text or term in cleaned_url for term in generic_reject_terms):
        return False

    if source == "linkedin":
        if re.search(r"\b(people named|jobs at|company profile)\b", text):
            return False
        return bool(clean_name_from_title(title))

    profile_clues = SOURCE_DEFINITIONS[source].get("profile_markers", [])
    return any(clue in cleaned_url or clue in text for clue in profile_clues)


def _is_india_linkedin_url(url: str) -> bool:
    return urlsplit(clean_profile_url(url)).netloc.lower() == "in.linkedin.com"


def _or_group(values: Iterable[str]) -> str:
    terms = _unique_nonempty(values)
    if not terms:
        return ""
    return "(" + " OR ".join(f'"{term}"' for term in terms) + ")"


def _quoted(value: str) -> str:
    value = str(value).strip()
    return f'"{value}"' if value else ""


def _negative_query(values: Iterable[str]) -> str:
    return " ".join(f"-{_quoted(term)}" if " " in term else f"-{term}" for term in _unique_nonempty(values))


def _join_query_parts(values: Iterable[str]) -> str:
    return " ".join(str(value).strip() for value in values if str(value).strip())


def expand_location_terms(values: Iterable[str], fallback_location: str) -> list[str]:
    return build_target_location_terms(fallback_location, values)


def build_target_location_terms(
    fallback_location: str,
    model_location_terms: Iterable[str] | None = None,
) -> list[str]:
    canonical_location = _canonical_search_location(fallback_location)
    seeds = _unique_nonempty([canonical_location, fallback_location.split(",")[0].strip()])
    model_terms = _unique_nonempty(model_location_terms or [])
    preset_key = _matching_location_preset_key([fallback_location, canonical_location, *model_terms])

    if preset_key:
        seeds.extend(INDIA_LOCATION_PRESETS[preset_key])
    else:
        seeds.extend(model_terms[:4])

    cleaned_terms: list[str] = []
    target_key = canonical_location.lower()
    for term in seeds:
        clean_term = re.sub(r"\s+", " ", str(term).strip(" ,"))
        if not clean_term:
            continue
        lowered = clean_term.lower()
        if lowered in {item.lower() for item in FOREIGN_LOCATION_TERMS}:
            continue
        if _is_broad_location_term(clean_term) and lowered != target_key:
            continue
        cleaned_terms.append(_display_location_term(clean_term))

    return _unique_nonempty(cleaned_terms)


def _matching_location_preset_key(values: Iterable[str]) -> str:
    lowered_values = [str(value or "").lower() for value in values]
    for key in sorted(INDIA_LOCATION_PRESETS, key=len, reverse=True):
        pattern = rf"\b{re.escape(key)}\b"
        if any(re.search(pattern, value) for value in lowered_values):
            return key
    return ""


def _canonical_search_location(location: str) -> str:
    raw = str(location or "").strip()
    if not raw:
        return ""

    first_segment = raw.split(",")[0].strip()
    if "," in raw and first_segment:
        return _display_location_term(first_segment)

    lowered = raw.lower()
    for key in sorted(INDIA_LOCATION_PRESETS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", lowered):
            return _display_location_term(raw[lowered.index(key) : lowered.index(key) + len(key)].strip())

    words = [
        word
        for word in re.split(r"\s+", raw)
        if word.lower().strip(",") not in {term.lower() for term in INDIA_COUNTRY_TERMS}
    ]
    return _display_location_term(" ".join(words).strip() or raw)


def infer_country_terms(location: str) -> list[str]:
    preset_key = _matching_location_preset_key([location])
    terms = ["India", "IN"]
    if preset_key and INDIA_STATE_BY_LOCATION.get(preset_key):
        terms.append(INDIA_STATE_BY_LOCATION[preset_key])
    return _unique_nonempty(terms)


def _display_location_term(term: str) -> str:
    replacements = {
        "ncr": "NCR",
        "blr": "BLR",
        "bkc": "BKC",
        "omr": "OMR",
        "hsr": "HSR",
        "kr": "KR",
        "btm": "BTM",
    }
    words = str(term or "").strip().split()
    titled = " ".join(replacements.get(word.lower(), word.capitalize()) for word in words)
    return titled.replace("And", "and")


def _query_mentions_any_location(query: str, locations: Iterable[str]) -> bool:
    lowered_query = query.lower()
    for location in locations:
        term = str(location or "").strip().lower()
        if term and re.search(rf"\b{re.escape(term)}\b", lowered_query):
            return True
    return False


def _chunks(values: list[tuple[str, str]], size: int) -> Iterable[list[tuple[str, str]]]:
    for index in range(0, len(values), max(1, size)):
        yield values[index : index + size]


def _source_pool_targets(sources: list[str], target_count: int) -> dict[str, int]:
    if not sources:
        return {}
    per_source = max(1, ceil(target_count / len(sources)))
    return {source: per_source for source in sources}


def _source_targets_met(
    candidates: list[Candidate],
    source_targets: dict[str, int],
    target_count: int,
) -> bool:
    if len(candidates) < target_count:
        return False
    counts = Counter(candidate.source for candidate in candidates)
    return all(counts.get(source, 0) >= target for source, target in source_targets.items())


def _candidate_dedupe_key(candidate: Candidate) -> str:
    url = (candidate.profile_url or candidate.linkedin_url).lower().rstrip("/")
    if url:
        return url
    text_key = re.sub(r"[^a-z0-9]+", " ", f"{candidate.source} {candidate.name} {candidate.headline}".lower())
    return " ".join(text_key.split())[:180]


def _candidate_location_haystack(candidate: Candidate) -> str:
    return " ".join(
        [
            candidate.name,
            candidate.profile_url,
            candidate.linkedin_url,
            candidate.headline,
            candidate.source_title,
            candidate.source_snippet,
            candidate.apollo_city,
            candidate.apollo_country,
            candidate.apollo_organization,
        ]
    ).lower()


def _term_in_text(term: str, text: str) -> bool:
    term = str(term).strip().lower()
    if not term:
        return False
    if len(term) <= 3:
        return re.search(rf"\b{re.escape(term)}\b", text) is not None
    return term in text


def _is_broad_location_term(term: str) -> bool:
    broad_terms = {
        "india",
        "bharat",
        "in",
        "karnataka",
        "maharashtra",
        "telangana",
        "tamil nadu",
        "haryana",
        "uttar pradesh",
        "gujarat",
        "west bengal",
    }
    return str(term).strip().lower() in broad_terms


def _unique_nonempty(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for value in values or []:
        item = str(value).strip()
        if not item:
            continue
        key = item.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(item)
    return cleaned


def _titles_from_first_lines(jd_text: str) -> list[str]:
    lines = [line.strip(" :-|") for line in jd_text.splitlines()[:12] if line.strip()]
    titles: list[str] = []
    for line in lines:
        if len(line) > 80:
            continue
        if re.search(r"\b(role|title|position|opening)\b", line, flags=re.IGNORECASE):
            possible = re.sub(r"(?i)\b(job\s*)?(role|title|position|opening)\b", "", line)
            possible = possible.strip(" :-|")
            if possible:
                titles.append(possible.title())
        elif any(word in line.lower() for word in ["engineer", "manager", "developer", "analyst", "scientist"]):
            titles.append(line.title())
    return _unique_nonempty(titles)


def _normalize_phone(phone: str) -> str:
    return re.sub(r"\s+", " ", phone.strip())


def _is_plausible_phone(phone: str) -> bool:
    digits = re.sub(r"\D", "", phone)
    return 8 <= len(digits) <= 15


def _first_present(*values: Any) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _first_from_list(values: Any) -> str:
    if not isinstance(values, list):
        return ""
    for item in values:
        if isinstance(item, str) and item.strip():
            return item.strip()
        if isinstance(item, dict):
            value = _first_present(item.get("email"), item.get("value"))
            if value:
                return value
    return ""


def _first_phone_from_list(values: Any) -> str:
    if not isinstance(values, list):
        return ""
    for item in values:
        if isinstance(item, str) and item.strip():
            return item.strip()
        if isinstance(item, dict):
            value = _first_present(
                item.get("raw_number"),
                item.get("sanitized_number"),
                item.get("number"),
                item.get("value"),
            )
            if value:
                return value
    return ""


def _short_response(response: requests.Response) -> str:
    return response.text[:350].replace("\n", " ")
