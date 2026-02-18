"""
scraper.py
----------
Scraper module for Missed Government Benefits Finder.

Strategy (in order of preference):
  1. Playwright headless browser  → scrapes myscheme.gov.in properly (JS rendered)
  2. requests + BeautifulSoup     → fallback for static HTML pages
  3. Seed data                    → always loaded as guaranteed baseline

Install Playwright:
    pip install playwright
    python -m playwright install chromium
"""

import time
import random
import logging
import json
import requests
from bs4 import BeautifulSoup
from database import insert_scheme, log_scrape

logger = logging.getLogger(__name__)

# ── Try importing Playwright (optional) ──────────────────────────────────────
try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
    PLAYWRIGHT_AVAILABLE = True
    logger.info("Playwright is available — will use headless browser for JS sites.")
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    logger.warning(
        "Playwright not installed. Install with:\n"
        "  pip install playwright\n"
        "  python -m playwright install chromium\n"
        "Falling back to requests-based scraping."
    )

# ── Constants ─────────────────────────────────────────────────────────────────

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36",

    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.0 Safari/605.1.15",

    "Mozilla/5.0 (X11; Linux x86_64; rv:109.0) "
    "Gecko/20100101 Firefox/121.0",
]

REQUEST_DELAY_MIN = 1.5
REQUEST_DELAY_MAX = 3.5
REQUEST_TIMEOUT   = 20

# MyScheme.gov.in — the real internal API endpoint used by the React frontend
# Discovered by inspecting Network tab in browser DevTools
MYSCHEME_API_URL = (
    "https://api.myscheme.gov.in/search/v4/schemes"
    "?lang=en&q={query}&from={offset}&size={size}&sort=&filters="
)

MYSCHEME_SEARCH_URL = "https://www.myscheme.gov.in/search"

# ── HTTP Helper ───────────────────────────────────────────────────────────────

def _get_headers() -> dict:
    """Return browser-like headers with a random User-Agent."""
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,hi;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Referer": "https://www.myscheme.gov.in/",
    }


def _polite_delay():
    """Sleep a random duration between requests."""
    delay = random.uniform(REQUEST_DELAY_MIN, REQUEST_DELAY_MAX)
    logger.debug(f"Sleeping {delay:.2f}s...")
    time.sleep(delay)


# ── Strategy 1: Playwright Headless Browser ───────────────────────────────────

def scrape_myscheme_playwright(max_schemes: int = 500) -> list[dict]:
    """
    Scrape ALL schemes from myscheme.gov.in using Playwright + header capture.

    Strategy:
      1. Open myscheme.gov.in in headless Chromium
      2. Use page.route() to intercept the first API request and capture its
         EXACT headers (including any auth tokens the React app generates)
      3. Use those captured headers with requests.get() to paginate through
         all 4,628+ schemes — no CORS issues, no auth problems
      4. Fetch in batches of 50 with polite delays

    Args:
        max_schemes: Max schemes to fetch (default 500, set to 0 for ALL ~4628)

    Returns:
        List of scheme dicts ready for DB insertion.
    """
    if not PLAYWRIGHT_AVAILABLE:
        logger.warning("Playwright not available — skipping headless scrape.")
        return []

    schemes = []
    captured_headers = {}   # Will hold the exact headers the React app sends
    first_api_url = None
    first_data = None

    logger.info(f"Starting Playwright scrape (max={max_schemes or 'ALL'} schemes)...")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
            ]
        )

        context = browser.new_context(
            user_agent=random.choice(USER_AGENTS),
            viewport={"width": 1280, "height": 800},
            locale="en-IN",
            timezone_id="Asia/Kolkata",
        )

        page = context.new_page()

        # Block heavy assets to speed up page load
        page.route(
            "**/*.{png,jpg,jpeg,gif,svg,woff,woff2,ttf,mp4,webp}",
            lambda r: r.abort()
        )

        # ── Intercept the API request to capture headers ─────────────────────
        # page.route() intercepts BEFORE the request fires, giving us access
        # to the exact headers the React app is sending (including auth tokens)
        def capture_and_continue(route):
            """Capture headers from the API request, then let it proceed."""
            nonlocal captured_headers, first_api_url
            req = route.request
            if "api.myscheme.gov.in" in req.url and "schemes" in req.url:
                captured_headers = dict(req.headers)
                first_api_url = req.url
                logger.info(f"Captured {len(captured_headers)} request headers from: {req.url}")
                logger.debug(f"Header keys: {list(captured_headers.keys())}")
            route.continue_()

        page.route("**/api.myscheme.gov.in/**", capture_and_continue)

        try:
            # ── Step 1: Load page and capture first API response ─────────────
            logger.info("Loading MyScheme.gov.in to capture API headers...")

            with page.expect_response(
                lambda r: "api.myscheme.gov.in" in r.url and "schemes" in r.url,
                timeout=30000
            ) as first_response_info:
                page.goto(MYSCHEME_SEARCH_URL, wait_until="domcontentloaded", timeout=30000)

            first_resp = first_response_info.value
            if not first_api_url:
                first_api_url = first_resp.url

            logger.info(f"API URL: {first_api_url}")
            logger.info(f"Captured headers: {list(captured_headers.keys())}")

            # Parse first page
            first_data = first_resp.json()
            total_available = (
                (first_data.get("data") or {})
                .get("summary", {})
                .get("total", 0)
            )
            logger.info(f"MyScheme.gov.in: {total_available} total schemes available.")

            first_hits = (first_data.get("data") or {}).get("hits", {}).get("items", [])
            for item in first_hits:
                scheme = _parse_api_scheme(item)
                if scheme:
                    schemes.append(scheme)
            logger.info(f"Page 1: {len(first_hits)} hits → {len(schemes)} valid schemes.")

        except PlaywrightTimeout as e:
            logger.error(f"Playwright timeout on initial load: {e}")
        except Exception as e:
            logger.error(f"Playwright initial load error: {e}", exc_info=True)
        finally:
            context.close()
            browser.close()

    # ── Step 2: Paginate using captured headers with requests.get() ──────────
    # Now we have the exact auth headers — use plain requests for speed
    if not captured_headers or not first_api_url or not first_data:
        logger.warning("Could not capture API headers — returning first page only.")
        return schemes

    base_url = first_api_url.split("?")[0]
    fetch_limit = max_schemes if max_schemes > 0 else total_available
    page_size = 50
    offset = len(first_hits) if first_hits else 10

    # Build a clean session with the captured headers
    session = requests.Session()
    session.headers.update(captured_headers)
    # Override headers that must change per-request
    session.headers.update({
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.myscheme.gov.in/",
    })

    logger.info(
        f"Paginating with requests.Session (captured headers): "
        f"fetching up to {fetch_limit} schemes in batches of {page_size}..."
    )

    consecutive_errors = 0
    MAX_ERRORS = 3

    while offset < fetch_limit and offset < total_available:
        batch_size = min(page_size, fetch_limit - offset)
        api_url = (
            f"{base_url}?lang=en&q=%5B%5D&keyword=&sort="
            f"&from={offset}&size={batch_size}"
        )

        logger.info(f"Fetching batch: offset={offset}, size={batch_size}...")

        try:
            resp = session.get(api_url, timeout=15)

            if resp.status_code == 401:
                logger.warning(
                    "API returned 401 — auth token may have expired. "
                    "Stopping pagination. (Restart app to refresh token.)"
                )
                break
            elif resp.status_code == 429:
                logger.warning("Rate limited (429). Waiting 10s...")
                time.sleep(10)
                continue
            elif not resp.ok:
                logger.warning(f"HTTP {resp.status_code} at offset {offset}. Skipping batch.")
                consecutive_errors += 1
                if consecutive_errors >= MAX_ERRORS:
                    logger.error("Too many consecutive errors. Stopping.")
                    break
                offset += batch_size
                continue

            result = resp.json()
            consecutive_errors = 0  # Reset on success

            hits = (
                (result.get("data") or {}).get("hits", {}).get("items", [])
                or (result.get("data") or {}).get("hits", {}).get("hits", [])
                or []
            )

            if not hits:
                logger.info(f"No more results at offset {offset}. Done.")
                break

            batch_valid = 0
            for item in hits:
                scheme = _parse_api_scheme(item)
                if scheme:
                    schemes.append(scheme)
                    batch_valid += 1

            logger.info(
                f"  offset={offset}: {len(hits)} hits, "
                f"{batch_valid} valid → {len(schemes)} total."
            )
            offset += len(hits)

            # Polite delay
            time.sleep(random.uniform(0.3, 0.8))

        except requests.RequestException as e:
            logger.warning(f"Request error at offset {offset}: {e}")
            consecutive_errors += 1
            if consecutive_errors >= MAX_ERRORS:
                break
            time.sleep(2)

    logger.info(f"Playwright scrape complete: {len(schemes)} schemes extracted.")
    # max_schemes=0 means "fetch all" — don't slice
    return schemes if max_schemes == 0 else schemes[:max_schemes]


def _intercept_api_calls(page) -> list[dict]:
    """
    Intercept the MyScheme.gov.in internal API calls using Playwright's
    expect_response() context manager.

    IMPORTANT: In Playwright's sync Python API, response.body() CANNOT be
    called inside an event handler (it would deadlock). Instead, we use
    page.expect_response() which properly awaits the response body from
    the main thread.

    MyScheme uses: https://api.myscheme.gov.in/search/v6/schemes
    The browser automatically sends the required auth cookies/headers.
    """
    captured_schemes = []

    # Pattern to match the MyScheme API endpoint (any version: v4, v5, v6...)
    api_pattern = "**/api.myscheme.gov.in/**schemes**"

    logger.info("Using expect_response() to intercept MyScheme API calls...")

    try:
        # expect_response() waits for a matching response and lets us read the body
        with page.expect_response(
            lambda r: "api.myscheme.gov.in" in r.url and "schemes" in r.url,
            timeout=30000
        ) as response_info:
            # Navigate to trigger the API call
            page.goto(MYSCHEME_SEARCH_URL, wait_until="domcontentloaded", timeout=30000)

        # Now we can safely read the response body from the main thread
        response = response_info.value
        logger.info(f"Captured API response from: {response.url}")

        try:
            data = response.json()
        except Exception:
            raw = response.body()
            data = json.loads(raw)

        logger.debug(f"Response top-level keys: {list(data.keys()) if isinstance(data, dict) else type(data)}")

        # Real v6 API structure:
        # {
        #   "status": "Success",
        #   "data": {
        #     "summary": {"total": 4628, ...},
        #     "facets": [...],
        #     "hits": {
        #       "items": [
        #         {"id": "...", "fields": {...}, "highlight": {...}},
        #         ...
        #       ]
        #     }
        #   }
        # }
        hits = (
            # Real v6 structure: data.hits.items
            (data.get("data") or {}).get("hits", {}).get("items", [])
            # Fallback: data.hits.hits (Elasticsearch style)
            or (data.get("data") or {}).get("hits", {}).get("hits", [])
            # Fallback: data.hits (flat list)
            or (data.get("data") or {}).get("hits", [])
            # Direct hits
            or data.get("hits", {}).get("items", [])
            or data.get("hits", [])
            or data.get("schemes", [])
            or data.get("results", [])
            or (data if isinstance(data, list) else [])
        )

        total = (data.get("data") or {}).get("summary", {}).get("total", "?")
        logger.info(f"Total schemes on MyScheme.gov.in: {total}")
        logger.info(f"Found {len(hits)} scheme hits in this page.")

        for item in hits:
            scheme = _parse_api_scheme(item)
            if scheme:
                captured_schemes.append(scheme)

        # Try to load more by waiting for additional API calls (pagination)
        try:
            page.wait_for_timeout(3000)  # Let the page settle
            # Scroll to trigger lazy loading / pagination
            for _ in range(3):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(2000)
        except Exception:
            pass

    except PlaywrightTimeout:
        logger.warning("Timed out waiting for MyScheme API response.")
    except Exception as e:
        logger.warning(f"expect_response interception failed: {e}")

    logger.info(f"API interception captured {len(captured_schemes)} schemes.")
    return captured_schemes


def _parse_api_scheme(item: dict) -> dict | None:
    """
    Parse a single scheme item from the MyScheme API v6 JSON response.

    Real v6 API structure (discovered via Playwright interception):
    {
      "id": "scheme-slug-id",
      "fields": {
        "schemeName": "...",
        "schemeShortTitle": "...",
        "briefDescription": "...",
        "eligibility": [{"description": "..."}],
        "beneficiaryState": ["Gujarat", "All"],
        "level": "Central" | "State",
        "closingDate": "...",
        "tags": [...]
      },
      "highlight": {...}
    }
    """
    try:
        # v6 structure: scheme data is in item['fields']
        # Fall back to item itself if 'fields' key is missing
        source = item.get("fields") or item.get("_source") or item

        # ── Name ─────────────────────────────────────────────────────────────
        name = (
            source.get("schemeName")
            or source.get("name")
            or source.get("title")
            or source.get("schemeShortTitle")
            or ""
        )
        if not name or len(str(name).strip()) < 3:
            return None

        # Only skip entries that are clearly NOT schemes (exact matches only)
        # We avoid substring matching because words like "register", "home",
        # "search", "filter" appear inside real scheme names.
        name_lower = str(name).strip().lower()
        exact_nav_names = {"home", "about", "contact", "faq", "login", "logout",
                           "sign in", "sign out", "register", "search", "filter",
                           "quick links", "useful links", "back", "next", "previous"}
        if name_lower in exact_nav_names:
            return None

        # ── Description ──────────────────────────────────────────────────────
        description = (
            source.get("briefDescription")
            or source.get("schemeShortTitle")
            or source.get("description")
            or source.get("schemeDescription")
            or ""
        )

        # ── Eligibility ───────────────────────────────────────────────────────
        eligibility_raw = source.get("eligibility", "")
        if isinstance(eligibility_raw, list):
            # List of {"description": "..."} objects (v6 format)
            parts = []
            for e in eligibility_raw:
                if isinstance(e, dict):
                    parts.append(e.get("description", ""))
                elif isinstance(e, str):
                    parts.append(e)
            eligibility = " ".join(p for p in parts if p)
        elif isinstance(eligibility_raw, dict):
            eligibility = eligibility_raw.get("description", str(eligibility_raw))
        else:
            eligibility = str(eligibility_raw)

        # ── State ─────────────────────────────────────────────────────────────
        # v6 uses "beneficiaryState": ["Gujarat", "All"] or level: "Central"
        state_raw = (
            source.get("beneficiaryState")
            or source.get("state")
            or source.get("stateName")
        )
        if isinstance(state_raw, list):
            # Filter out "All" and use first real state, or "Central"
            real_states = [s for s in state_raw if s and s.lower() != "all"]
            state = real_states[0] if real_states else "Central"
        elif state_raw:
            state = str(state_raw)
        else:
            level = source.get("level", "")
            state = "Central" if level == "Central" else "Central"

        # ── Deadline ──────────────────────────────────────────────────────────
        deadline = (
            source.get("closingDate")
            or source.get("deadline")
            or source.get("lastDate")
            or "Ongoing"
        )

        # ── URL ───────────────────────────────────────────────────────────────
        # v6 uses item['id'] as the slug
        scheme_id = (
            item.get("id")                    # Top-level id in v6
            or source.get("schemeId")
            or source.get("slug")
            or source.get("id")
            or ""
        )
        source_url = (
            f"https://www.myscheme.gov.in/schemes/{scheme_id}"
            if scheme_id else "https://www.myscheme.gov.in/search"
        )

        return {
            "name": str(name).strip(),
            "description": str(description).strip(),
            "eligibility_text": eligibility.strip(),
            "state": str(state).strip(),
            "deadline": str(deadline).strip(),
            "source_url": source_url,
        }
    except Exception as e:
        logger.debug(f"Error parsing API scheme item: {e}")
        return None


def _extract_from_playwright_dom(page, card_selector: str) -> list[dict]:
    """
    Extract scheme data directly from the rendered DOM using Playwright's
    JavaScript evaluation.
    """
    schemes = []

    # Use JavaScript to extract text from all scheme cards
    raw_data = page.evaluate(f"""
        () => {{
            const cards = document.querySelectorAll('{card_selector}');
            const results = [];
            cards.forEach(card => {{
                const nameEl = card.querySelector('h2, h3, h4, [class*="title"], [class*="name"]');
                const descEls = card.querySelectorAll('p');
                const linkEl = card.querySelector('a[href]');

                const name = nameEl ? nameEl.innerText.trim() : '';
                const desc = Array.from(descEls).slice(0, 2).map(p => p.innerText.trim()).join(' ');
                const href = linkEl ? linkEl.href : '';

                if (name && name.length > 5) {{
                    results.push({{ name, desc, href }});
                }}
            }});
            return results;
        }}
    """)

    for item in raw_data:
        name = item.get("name", "").strip()
        if not name or len(name) < 5:
            continue

        # Filter out navigation/footer items
        skip_keywords = [
            "quick links", "useful links", "sign out", "home", "about",
            "contact", "help", "faq", "login", "register", "footer",
            "navigation", "menu", "search", "filter"
        ]
        if any(kw in name.lower() for kw in skip_keywords):
            continue

        href = item.get("href", "")
        # Only keep links that look like scheme pages
        if href and "/schemes/" not in href and "myscheme.gov.in" not in href:
            href = "https://www.myscheme.gov.in/search"

        schemes.append({
            "name": name,
            "description": item.get("desc", "").strip(),
            "eligibility_text": "",  # Will be enriched by visiting detail page
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": href or "https://www.myscheme.gov.in/search",
        })

    return schemes


def _enrich_scheme_details_playwright(scheme: dict) -> dict:
    """
    Visit a scheme's detail page to extract full eligibility text.
    Called optionally for deeper data extraction.
    """
    if not PLAYWRIGHT_AVAILABLE or not scheme.get("source_url"):
        return scheme

    if "/schemes/" not in scheme["source_url"]:
        return scheme

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            page.goto(scheme["source_url"], wait_until="networkidle", timeout=15000)

            # Try to find eligibility section
            eligibility_selectors = [
                "[class*='eligibility']",
                "[id*='eligibility']",
                "section:has(h2:text('Eligibility'))",
                "div:has(h3:text('Who Can Apply'))",
            ]
            for sel in eligibility_selectors:
                try:
                    el = page.locator(sel).first
                    if el.count() > 0:
                        scheme["eligibility_text"] = el.inner_text()[:1000]
                        break
                except Exception:
                    continue

        except Exception as e:
            logger.debug(f"Could not enrich scheme {scheme['name']}: {e}")
        finally:
            browser.close()

    return scheme


# ── Strategy 2: requests + BeautifulSoup (Static HTML fallback) ───────────────

def _fetch_page(url: str) -> str | None:
    """Fetch a URL with requests and return HTML text."""
    try:
        logger.info(f"Fetching (requests): {url}")
        response = requests.get(url, headers=_get_headers(), timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        return response.text
    except requests.exceptions.Timeout:
        logger.warning(f"Timeout: {url}")
    except requests.exceptions.HTTPError as e:
        logger.warning(f"HTTP {e.response.status_code}: {url}")
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed: {url} — {e}")
    return None


def scrape_myscheme_requests() -> list[dict]:
    """
    Fallback: scrape myscheme.gov.in with requests + BeautifulSoup.
    Limited because the site is JS-rendered, but may catch some static content.
    """
    html = _fetch_page(MYSCHEME_SEARCH_URL)
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    schemes = []

    # Try to find any scheme-like content in the static HTML
    # (usually just the shell — scheme cards are loaded by JS)
    for tag in soup.find_all(["h2", "h3", "h4"]):
        text = tag.get_text(strip=True)
        if len(text) < 10 or len(text) > 200:
            continue

        skip = ["quick links", "useful links", "sign out", "home", "about",
                "contact", "faq", "login", "search", "filter", "menu"]
        if any(kw in text.lower() for kw in skip):
            continue

        next_p = tag.find_next_sibling("p")
        desc = next_p.get_text(strip=True) if next_p else ""

        link = tag.find_parent("a") or tag.find("a")
        href = link["href"] if link and link.get("href") else MYSCHEME_SEARCH_URL
        if href.startswith("/"):
            href = "https://www.myscheme.gov.in" + href

        schemes.append({
            "name": text,
            "description": desc,
            "eligibility_text": "",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": href,
        })

    logger.info(f"requests scrape found {len(schemes)} potential schemes (may include nav items).")
    return schemes


# ── Strategy 3: Seed Data (Guaranteed Baseline) ───────────────────────────────

def get_seed_schemes() -> list[dict]:
    """
    Curated list of 20 real Indian government schemes.
    Sourced from official portals — always available offline.
    """
    return [
        # ── Central Schemes ──────────────────────────────────────────────────
        {
            "name": "PM Kisan Samman Nidhi",
            "description": "Direct income support of ₹6,000 per year in three equal installments to small and marginal farmers.",
            "eligibility_text": "Small and marginal farmers with cultivable land up to 2 hectares. Age 18+. Annual income below ₹1,20,000. Must have Aadhaar-linked bank account.",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": "https://pmkisan.gov.in/",
        },
        {
            "name": "Pradhan Mantri Awas Yojana (Urban)",
            "description": "Housing for All — subsidized home loans for EWS/LIG/MIG categories in urban areas.",
            "eligibility_text": "EWS: Annual income up to ₹3 lakh. LIG: ₹3–6 lakh. MIG-I: ₹6–12 lakh. MIG-II: ₹12–18 lakh. No existing pucca house in India.",
            "state": "Central",
            "deadline": "31 December 2024",
            "source_url": "https://pmaymis.gov.in/",
        },
        {
            "name": "Ayushman Bharat PM-JAY",
            "description": "Health coverage of ₹5 lakh per family per year for secondary and tertiary hospitalization at empanelled hospitals.",
            "eligibility_text": "Families listed in SECC 2011 database. BPL families. SC/ST households. Annual income below ₹1 lakh. No age limit.",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": "https://pmjay.gov.in/",
        },
        {
            "name": "PM Ujjwala Yojana 2.0",
            "description": "Free LPG connections to women from BPL households to provide clean cooking fuel.",
            "eligibility_text": "Women aged 18+. BPL household. No existing LPG connection in household. Annual income below ₹1,00,000. SC/ST/OBC/General all eligible.",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": "https://pmuy.gov.in/",
        },
        {
            "name": "National Scholarship Portal — Post-Matric",
            "description": "Scholarships for SC/ST/OBC students pursuing post-matric education at recognized institutions.",
            "eligibility_text": "SC/ST/OBC/Minority students. Age 17–35. Annual family income below ₹2,50,000. Enrolled in recognized institution for post-matric course.",
            "state": "Central",
            "deadline": "31 October 2024",
            "source_url": "https://scholarships.gov.in/",
        },
        {
            "name": "Pradhan Mantri Mudra Yojana (PMMY)",
            "description": "Collateral-free loans up to ₹10 lakh for micro and small enterprises under Shishu, Kishore, Tarun categories.",
            "eligibility_text": "Non-farm income generating activities. Age 18–65. Small business owners, artisans, traders, vendors. No income limit specified.",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": "https://mudra.org.in/",
        },
        {
            "name": "Sukanya Samriddhi Yojana",
            "description": "High-interest savings scheme for the girl child with tax benefits under Section 80C.",
            "eligibility_text": "Girl child below 10 years of age. Indian resident. One account per girl child, maximum 2 per family. Parents or legal guardian can open account.",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": "https://www.india.gov.in/sukanya-samriddhi-yojana",
        },
        {
            "name": "Atal Pension Yojana (APY)",
            "description": "Guaranteed pension of ₹1,000–₹5,000/month after age 60 for unorganized sector workers.",
            "eligibility_text": "Age 18–40. Indian citizen. Must have a savings bank account. Not an income tax payer. Not covered under any statutory social security scheme.",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": "https://npscra.nsdl.co.in/",
        },
        {
            "name": "PM SVANidhi — Street Vendor Loan",
            "description": "Micro-credit of ₹10,000–₹50,000 for street vendors to restart livelihoods post-COVID.",
            "eligibility_text": "Street vendors who were vending before March 24, 2020. Age 18+. Must have vending certificate or letter of recommendation from ULB. No income limit.",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": "https://pmsvanidhi.mohua.gov.in/",
        },
        {
            "name": "PM Vishwakarma Yojana",
            "description": "Support for traditional artisans and craftspeople with training, credit, and market access.",
            "eligibility_text": "Traditional artisans and craftspeople in 18 trades (carpenter, blacksmith, potter, weaver, etc.). Age 18+. Annual income below ₹3,00,000. SC/ST/OBC/General all eligible.",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": "https://pmvishwakarma.gov.in/",
        },
        {
            "name": "Pradhan Mantri Fasal Bima Yojana",
            "description": "Crop insurance scheme providing financial support to farmers suffering crop loss due to natural calamities.",
            "eligibility_text": "All farmers including sharecroppers and tenant farmers growing notified crops. Age 18+. Occupation: farmer. No income limit.",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": "https://pmfby.gov.in/",
        },
        {
            "name": "Beti Bachao Beti Padhao",
            "description": "Scheme to address declining child sex ratio and promote welfare and education of the girl child.",
            "eligibility_text": "Girl child from birth. Parents/guardians of girl children. No income limit. All categories eligible. Focus on districts with low sex ratio.",
            "state": "Central",
            "deadline": "Ongoing",
            "source_url": "https://wcd.nic.in/bbbp-schemes",
        },
        # ── State Schemes ────────────────────────────────────────────────────
        {
            "name": "Maharashtra Mahatma Jyotirao Phule Jan Arogya Yojana",
            "description": "Cashless medical treatment up to ₹1.5 lakh per year for BPL families in Maharashtra.",
            "eligibility_text": "Maharashtra residents only. Annual income below ₹1 lakh. BPL/Yellow/Orange ration card holders. SC/ST/OBC/General all eligible.",
            "state": "Maharashtra",
            "deadline": "Ongoing",
            "source_url": "https://www.jeevandayee.gov.in/",
        },
        {
            "name": "Tamil Nadu Chief Minister's Breakfast Scheme",
            "description": "Free nutritious breakfast for students in Tamil Nadu government schools to improve attendance and nutrition.",
            "eligibility_text": "Students enrolled in Tamil Nadu government schools. Age 5–14. Class 1 to 8. No income limit. All categories eligible.",
            "state": "Tamil Nadu",
            "deadline": "Ongoing",
            "source_url": "https://www.tn.gov.in/",
        },
        {
            "name": "Rajasthan Palanhar Yojana",
            "description": "Financial assistance for orphaned and destitute children in Rajasthan for food, clothing, and education.",
            "eligibility_text": "Orphaned children or children of widows, disabled parents, or imprisoned parents. Age 0–18. Rajasthan resident. SC/ST/OBC/General (destitute). Annual income below ₹1,20,000.",
            "state": "Rajasthan",
            "deadline": "Ongoing",
            "source_url": "https://sje.rajasthan.gov.in/",
        },
        {
            "name": "KALIA Scheme — Odisha",
            "description": "Comprehensive livelihood and income augmentation support for farmers and landless agricultural laborers in Odisha.",
            "eligibility_text": "Odisha farmers. Small/marginal landholding (up to 2 hectares) or landless agricultural laborer. Annual income below ₹1,00,000. Age 18+. Not a government employee.",
            "state": "Odisha",
            "deadline": "Ongoing",
            "source_url": "https://kalia.odisha.gov.in/",
        },
        {
            "name": "Kerala Karunya Health Scheme",
            "description": "Financial assistance for treatment of serious illnesses for BPL families in Kerala.",
            "eligibility_text": "Kerala BPL families. Annual income below ₹1 lakh. Serious illness requiring hospitalization. Age no limit. All categories eligible.",
            "state": "Kerala",
            "deadline": "Ongoing",
            "source_url": "https://karunyakerala.org/",
        },
        {
            "name": "Gujarat Mukhyamantri Mahila Utkarsh Yojana",
            "description": "Interest-free loans up to ₹1 lakh for women self-help groups in Gujarat.",
            "eligibility_text": "Women members of self-help groups in Gujarat. Age 18–60. Annual income below ₹1,20,000. SC/ST/OBC/General all eligible. Occupation: self-employed.",
            "state": "Gujarat",
            "deadline": "Ongoing",
            "source_url": "https://gujaratindia.gov.in/",
        },
        {
            "name": "West Bengal Kanyashree Prakalpa",
            "description": "Conditional cash transfer scheme to improve the status and well-being of girls in West Bengal.",
            "eligibility_text": "Girls aged 13–18 enrolled in school. West Bengal resident. Annual family income below ₹1,20,000. Unmarried. SC/ST/OBC/General all eligible.",
            "state": "West Bengal",
            "deadline": "Ongoing",
            "source_url": "https://wbkanyashree.gov.in/",
        },
        {
            "name": "Uttar Pradesh Kisan Uday Yojana",
            "description": "Free power pumps for farmers in Uttar Pradesh to reduce irrigation costs.",
            "eligibility_text": "Uttar Pradesh farmers. Small/marginal farmers with land up to 2 hectares. Age 18+. Annual income below ₹2,00,000. Occupation: farmer.",
            "state": "Uttar Pradesh",
            "deadline": "Ongoing",
            "source_url": "https://upagriculture.com/",
        },
    ]


# ── Main Scraper Orchestrator ─────────────────────────────────────────────────

def scrape_all_sources(
    use_seed: bool = True,
    use_playwright: bool = True,
    max_schemes: int = 500,
) -> int:
    """
    Main entry point: scrape all sources and store in DB.

    Pipeline:
      1. Load seed data (always, if use_seed=True)
      2. Playwright scrape of myscheme.gov.in (if available)
         - Fetches up to max_schemes from the live API (4,628 available)
         - Set max_schemes=0 to fetch ALL schemes
      3. requests fallback (if Playwright unavailable/fails)

    Args:
        use_seed:       Load the 20 hardcoded seed schemes.
        use_playwright: Use Playwright headless browser for live scraping.
        max_schemes:    Max schemes to fetch from MyScheme.gov.in.
                        Default 500. Set to 0 for all ~4,628.

    Returns:
        Total number of new schemes stored.
    """
    total_stored = 0

    # ── Step 1: Seed Data ────────────────────────────────────────────────────
    if use_seed:
        logger.info("Loading seed scheme data (20 real schemes)...")
        for s in get_seed_schemes():
            try:
                row_id = insert_scheme(
                    name=s["name"],
                    description=s["description"],
                    eligibility_text=s["eligibility_text"],
                    state=s["state"],
                    deadline=s["deadline"],
                    source_url=s["source_url"],
                )
                if row_id:
                    total_stored += 1
            except Exception as e:
                logger.error(f"Seed insert failed for '{s['name']}': {e}")
        logger.info(f"Seed data loaded. New schemes stored: {total_stored}")

    # ── Step 2: Playwright Scrape ────────────────────────────────────────────
    if use_playwright and PLAYWRIGHT_AVAILABLE:
        logger.info(f"Starting Playwright scrape (max={max_schemes or 'ALL'} schemes)...")
        try:
            playwright_schemes = scrape_myscheme_playwright(max_schemes=max_schemes)
            pw_count = 0
            for s in playwright_schemes:
                try:
                    row_id = insert_scheme(
                        name=s["name"],
                        description=s["description"],
                        eligibility_text=s["eligibility_text"],
                        state=s["state"],
                        deadline=s["deadline"],
                        source_url=s["source_url"],
                    )
                    if row_id:
                        pw_count += 1
                except Exception as e:
                    logger.warning(f"Failed to insert playwright scheme: {e}")

            log_scrape(MYSCHEME_SEARCH_URL, "success", pw_count)
            total_stored += pw_count
            logger.info(f"Playwright scrape: {pw_count} new schemes stored.")

        except Exception as e:
            logger.error(f"Playwright scrape failed: {e}", exc_info=True)
            log_scrape(MYSCHEME_SEARCH_URL, "failed", 0, str(e))

    # ── Step 3: requests Fallback ────────────────────────────────────────────
    elif not PLAYWRIGHT_AVAILABLE:
        logger.info("Playwright unavailable — using requests fallback...")
        try:
            req_schemes = scrape_myscheme_requests()
            req_count = 0
            for s in req_schemes:
                try:
                    row_id = insert_scheme(
                        name=s["name"],
                        description=s["description"],
                        eligibility_text=s["eligibility_text"],
                        state=s["state"],
                        deadline=s["deadline"],
                        source_url=s["source_url"],
                    )
                    if row_id:
                        req_count += 1
                except Exception as e:
                    logger.warning(f"Failed to insert requests scheme: {e}")

            log_scrape(MYSCHEME_SEARCH_URL, "success", req_count)
            total_stored += req_count
            logger.info(f"requests scrape: {req_count} new schemes stored.")

        except Exception as e:
            logger.error(f"requests scrape failed: {e}")
            log_scrape(MYSCHEME_SEARCH_URL, "failed", 0, str(e))

    logger.info(f"Scraping complete. Total new schemes stored: {total_stored}")
    return total_stored
