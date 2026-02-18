"""
ai_extractor.py
---------------
AI Eligibility Extraction Module for Missed Government Benefits Finder.

Takes raw eligibility text from scraped schemes and converts it into
structured JSON rules using an LLM-style extraction pipeline.

The `call_llm()` function is a placeholder — swap it with a real
OpenAI / Gemini / HuggingFace call in production.
"""

import re
import json
import logging
from database import get_schemes_without_rules, insert_scheme_rules

logger = logging.getLogger(__name__)


# ── LLM Placeholder ──────────────────────────────────────────────────────────

def call_llm(prompt: str) -> str:
    """
    Placeholder for an LLM API call.

    In production, replace this body with:
        import openai
        response = openai.ChatCompletion.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}]
        )
        return response.choices[0].message.content

    For now, we return a sentinel so the rule-based extractor takes over.
    """
    logger.debug("LLM call placeholder invoked (no real API configured).")
    # Return empty string to signal fallback to rule-based extraction
    return ""


# ── Rule-Based Extraction (Fallback / Primary) ───────────────────────────────

def _extract_age(text: str) -> tuple[int | None, int | None]:
    """
    Extract min/max age from eligibility text using regex patterns.

    Handles patterns like:
      - "Age 18-60"
      - "aged between 21 and 45"
      - "minimum age 18"
      - "below 35 years"
      - "above 60"
    """
    text_lower = text.lower()
    min_age, max_age = None, None

    # Pattern: "age X-Y" or "aged X to Y" or "between X and Y years"
    range_match = re.search(
        r"(?:age[d]?\s+)?(?:between\s+)?(\d{1,3})\s*[-–to and]+\s*(\d{1,3})\s*(?:years?)?",
        text_lower
    )
    if range_match:
        min_age = int(range_match.group(1))
        max_age = int(range_match.group(2))
        return min_age, max_age

    # Pattern: "minimum age X" / "age X+" / "above X"
    min_match = re.search(
        r"(?:minimum\s+age|age\s+above|above\s+age|aged?\s+above|age\s*\+|at\s+least)\s*(\d{1,3})",
        text_lower
    )
    if min_match:
        min_age = int(min_match.group(1))

    # Pattern: "below X years" / "under X" / "maximum age X" / "up to X years"
    max_match = re.search(
        r"(?:below|under|maximum\s+age|max\s+age|up\s+to|not\s+more\s+than)\s*(\d{1,3})\s*(?:years?)?",
        text_lower
    )
    if max_match:
        max_age = int(max_match.group(1))

    # Pattern: standalone "Age X" (single age mention → treat as min)
    if min_age is None and max_age is None:
        single_match = re.search(r"\bage\s+(\d{1,3})\b", text_lower)
        if single_match:
            min_age = int(single_match.group(1))

    return min_age, max_age


def _extract_income(text: str) -> float | None:
    """
    Extract maximum annual income threshold from eligibility text.

    Handles:
      - "₹1,00,000" / "Rs. 1 lakh" / "1 lakh" / "2.5 lakh"
      - "income below 3 lakh" / "annual income up to ₹6,00,000"
    """
    text_lower = text.lower()

    # Pattern: numeric value followed by 'lakh'
    lakh_match = re.search(
        r"(?:₹|rs\.?\s*)?(\d+(?:\.\d+)?)\s*(?:lakh|lac)",
        text_lower
    )
    if lakh_match:
        return float(lakh_match.group(1)) * 100_000

    # Pattern: ₹X,XX,XXX style
    rupee_match = re.search(
        r"(?:₹|rs\.?\s*)(\d[\d,]+)",
        text_lower
    )
    if rupee_match:
        value_str = rupee_match.group(1).replace(",", "")
        return float(value_str)

    return None


def _extract_gender(text: str) -> str:
    """
    Detect gender restriction from eligibility text.
    Returns 'female', 'male', or 'any'.
    """
    text_lower = text.lower()
    if any(kw in text_lower for kw in ["women", "woman", "female", "girl", "widow", "mother"]):
        return "female"
    if any(kw in text_lower for kw in ["men only", "male only", "for men"]):
        return "male"
    return "any"


def _extract_category(text: str) -> str:
    """
    Detect social category from eligibility text.
    Returns comma-separated categories or 'all'.
    """
    text_lower = text.lower()
    found = []
    category_map = {
        "sc": ["scheduled caste", " sc ", "sc/"],
        "st": ["scheduled tribe", " st ", "st/"],
        "obc": ["other backward", " obc"],
        "general": ["general category", "open category"],
        "ews": ["economically weaker", " ews"],
        "bpl": ["below poverty", " bpl"],
        "minority": ["minority", "muslim", "christian", "sikh"],
    }
    for cat, keywords in category_map.items():
        if any(kw in text_lower for kw in keywords):
            found.append(cat.upper())

    return ",".join(found) if found else "all"


def _extract_occupation(text: str) -> str:
    """
    Detect target occupation from eligibility text.
    Returns comma-separated occupations or 'any'.
    """
    text_lower = text.lower()
    found = []
    occupation_map = {
        "farmer": ["farmer", "agricultural", "cultivat", "kisan"],
        "student": ["student", "scholar", "enrolled in"],
        "unemployed": ["unemployed", "job seeker"],
        "self_employed": ["self-employed", "entrepreneur", "business owner", "artisan", "trader"],
        "government_employee": ["government employee", "govt employee"],
        "daily_wage": ["daily wage", "unorganized sector", "laborer", "labour"],
        "disabled": ["disabled", "differently abled", "handicap"],
    }
    for occ, keywords in occupation_map.items():
        if any(kw in text_lower for kw in keywords):
            found.append(occ)

    return ",".join(found) if found else "any"


def _extract_state(text: str, scheme_state: str) -> str:
    """
    Determine target state from eligibility text.
    Falls back to the scheme's own state field.
    """
    text_lower = text.lower()
    # If text explicitly says 'all states' or 'pan india'
    if any(kw in text_lower for kw in ["all states", "pan india", "across india"]):
        return "all"
    # Return the scheme's state (could be 'Central' or a specific state)
    return scheme_state if scheme_state else "all"


# ── Core Extraction Function ──────────────────────────────────────────────────

def extract_eligibility_rules(eligibility_text: str, scheme_state: str = "all") -> dict:
    """
    Convert raw eligibility text into a structured rules dict.

    Pipeline:
      1. Try LLM extraction (placeholder — returns empty in demo mode).
      2. Fall back to rule-based regex extraction.

    Returns a dict with keys:
        min_age, max_age, max_income, gender, state, category, occupation
    """
    if not eligibility_text or not eligibility_text.strip():
        logger.warning("Empty eligibility text — returning default rules.")
        return _default_rules(scheme_state)

    # ── Step 1: Attempt LLM extraction ──────────────────────────────────────
    prompt = f"""
Extract eligibility criteria from the following government scheme text.
Return ONLY a valid JSON object with these exact keys:
  min_age (integer or null),
  max_age (integer or null),
  max_income (float in INR or null),
  gender (one of: "male", "female", "any"),
  state (state name or "all"),
  category (comma-separated: SC, ST, OBC, EWS, BPL, General, or "all"),
  occupation (comma-separated: farmer, student, unemployed, self_employed, daily_wage, disabled, or "any")

Eligibility Text:
\"\"\"{eligibility_text}\"\"\"

JSON:
"""
    llm_response = call_llm(prompt)

    if llm_response.strip():
        try:
            # Try to parse LLM JSON response
            # Strip markdown code fences if present
            clean = re.sub(r"```(?:json)?", "", llm_response).strip().rstrip("`")
            rules = json.loads(clean)
            logger.info("LLM extraction successful.")
            return _validate_rules(rules, scheme_state)
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"LLM returned invalid JSON: {e}. Falling back to regex.")

    # ── Step 2: Rule-based regex extraction ─────────────────────────────────
    logger.debug("Using rule-based extraction.")
    min_age, max_age = _extract_age(eligibility_text)
    max_income = _extract_income(eligibility_text)
    gender = _extract_gender(eligibility_text)
    category = _extract_category(eligibility_text)
    occupation = _extract_occupation(eligibility_text)
    state = _extract_state(eligibility_text, scheme_state)

    rules = {
        "min_age": min_age,
        "max_age": max_age,
        "max_income": max_income,
        "gender": gender,
        "state": state,
        "category": category,
        "occupation": occupation,
    }
    logger.debug(f"Extracted rules: {rules}")
    return rules


def _default_rules(state: str) -> dict:
    """Return a permissive default rule set when extraction fails."""
    return {
        "min_age": None,
        "max_age": None,
        "max_income": None,
        "gender": "any",
        "state": state or "all",
        "category": "all",
        "occupation": "any",
    }


def _validate_rules(rules: dict, fallback_state: str) -> dict:
    """
    Validate and sanitize rules dict.
    Ensures all required keys exist with correct types.
    """
    validated = {
        "min_age": _safe_int(rules.get("min_age")),
        "max_age": _safe_int(rules.get("max_age")),
        "max_income": _safe_float(rules.get("max_income")),
        "gender": str(rules.get("gender", "any")).lower(),
        "state": str(rules.get("state", fallback_state or "all")),
        "category": str(rules.get("category", "all")),
        "occupation": str(rules.get("occupation", "any")),
    }
    # Ensure gender is valid
    if validated["gender"] not in ("male", "female", "any"):
        validated["gender"] = "any"
    return validated


def _safe_int(val) -> int | None:
    try:
        return int(val) if val is not None else None
    except (ValueError, TypeError):
        return None


def _safe_float(val) -> float | None:
    try:
        return float(val) if val is not None else None
    except (ValueError, TypeError):
        return None


# ── Batch Processing ─────────────────────────────────────────────────────────

def process_all_unextracted_schemes() -> int:
    """
    Find all schemes without structured rules and run extraction on them.
    Returns the number of schemes processed.
    """
    schemes = get_schemes_without_rules()
    if not schemes:
        logger.info("All schemes already have extracted rules.")
        return 0

    logger.info(f"Processing {len(schemes)} unextracted schemes...")
    processed = 0

    for scheme in schemes:
        try:
            rules = extract_eligibility_rules(
                eligibility_text=scheme.get("eligibility_text", ""),
                scheme_state=scheme.get("state", "all"),
            )
            insert_scheme_rules(scheme_id=scheme["id"], rules=rules)
            processed += 1
            logger.info(f"Extracted rules for scheme ID {scheme['id']}: {scheme['name']}")
        except Exception as e:
            logger.error(f"Failed to extract rules for scheme ID {scheme['id']}: {e}")

    logger.info(f"Extraction complete. Processed {processed} schemes.")
    return processed
