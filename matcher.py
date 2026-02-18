"""
matcher.py
----------
Matching Engine for Missed Government Benefits Finder.

Accepts a user profile and compares it against all structured scheme rules
stored in the database. Returns a list of eligible schemes with reasons.
"""

import logging
from database import get_all_scheme_rules

logger = logging.getLogger(__name__)


# ── Explanation Generator ─────────────────────────────────────────────────────

def generate_explanation(user: dict, scheme: dict, matched_fields: list[str]) -> str:
    """
    Generate a human-readable explanation of why a user is eligible
    for a given scheme.

    Args:
        user:           User profile dict (age, income, gender, state, etc.)
        scheme:         Scheme rule dict from the database.
        matched_fields: List of field names that matched.

    Returns:
        A natural-language explanation string.
    """
    name = scheme.get("scheme_name", "this scheme")
    parts = [f"✅ You are eligible for **{name}** because:"]

    # Helper to format values safely
    def format_income(income):
        return f"₹{income:,.0f}" if income is not None else "not specified"
    
    def safe_str(val):
        return val if val is not None else "not specified"
    
    field_explanations = {
        "age": (
            f"• Your age ({safe_str(user.get('age'))}) falls within the required range "
            f"({scheme.get('min_age') or 'any'} – {scheme.get('max_age') or 'any'} years)."
        ),
        "income": (
            f"• Your annual income ({format_income(user.get('income'))}) is within the "
            f"maximum limit of ₹{scheme.get('max_income'):,.0f}."
            if scheme.get("max_income") else
            f"• Your annual income ({format_income(user.get('income'))}) meets the scheme's income criteria."
        ),
        "gender": (
            f"• Your gender ({safe_str(user.get('gender'))}) matches the scheme's target group."
        ),
        "state": (
            f"• You are a resident of {safe_str(user.get('state'))}, which is covered by this scheme."
        ),
        "category": (
            f"• Your social category ({safe_str(user.get('category'))}) qualifies for this scheme."
        ),
        "occupation": (
            f"• Your occupation ({safe_str(user.get('occupation'))}) is among the eligible groups."
        ),
    }

    for field in matched_fields:
        if field in field_explanations:
            parts.append(field_explanations[field])

    # Add scheme-specific details
    if scheme.get("scheme_description"):
        parts.append(f"\n📋 **About the scheme:** {scheme['scheme_description']}")

    if scheme.get("scheme_deadline") and scheme["scheme_deadline"] != "Ongoing":
        parts.append(f"⏰ **Application deadline:** {scheme['scheme_deadline']}")

    if scheme.get("scheme_url"):
        parts.append(f"🔗 **Apply here:** {scheme['scheme_url']}")

    return "\n".join(parts)


# ── Field-Level Matchers ──────────────────────────────────────────────────────

def _match_age(user_age: int | None, min_age: int | None, max_age: int | None) -> bool:
    """Check if user's age satisfies the scheme's age range."""
    if user_age is None:
        return True  # No age provided → assume eligible (lenient)
    if min_age is not None and user_age < min_age:
        return False
    if max_age is not None and user_age > max_age:
        return False
    return True


def _match_income(user_income: float | None, max_income: float | None) -> bool:
    """Check if user's income is within the scheme's maximum limit."""
    if max_income is None:
        return True  # No income limit → all eligible
    if user_income is None:
        return True  # Income not provided → assume eligible (lenient)
    return user_income <= max_income


def _match_gender(user_gender: str | None, scheme_gender: str | None) -> bool:
    """Check if user's gender matches the scheme's gender requirement."""
    # If user didn't specify gender, match all schemes
    if not user_gender:
        return True
    
    # If scheme doesn't specify gender, it's for everyone
    if not scheme_gender or scheme_gender.lower() in ("any", "all", ""):
        return True
    
    # Strict matching: user's gender must match scheme requirement
    return user_gender.lower() == scheme_gender.lower()


def _match_state(user_state: str | None, scheme_state: str | None) -> bool:
    """
    Check if user's state matches the scheme's target state.
    'Central', 'all', or empty → available everywhere.
    """
    # If user didn't specify state, match all schemes
    if not user_state:
        return True
    
    # Central schemes are available to all states
    if not scheme_state or scheme_state.lower() in ("all", "central", ""):
        return True
    
    # Strict matching: user's state must match scheme's state
    return user_state.strip().lower() == scheme_state.strip().lower()


def _match_category(user_category: str | None, scheme_category: str | None) -> bool:
    """
    Check if user's social category is in the scheme's allowed categories.
    scheme_category may be comma-separated (e.g., "SC,ST,OBC").
    STRICT MATCHING: If user specifies category, only match schemes for that category.
    """
    # If user didn't specify category, match all schemes
    if not user_category:
        return True
    
    # If scheme doesn't specify category, it's for all categories
    if not scheme_category or scheme_category.lower() in ("all", "any", ""):
        return True
    
    # Strict matching: user's category must be in scheme's allowed list
    allowed = [c.strip().upper() for c in scheme_category.split(",")]
    return user_category.strip().upper() in allowed


def _match_occupation(user_occupation: str | None, scheme_occupation: str | None) -> bool:
    """
    Check if user's occupation is in the scheme's allowed occupations.
    scheme_occupation may be comma-separated.
    SMART MATCHING: 
    - If user specifies occupation:
      ✅ Match schemes specifically for that occupation
      ✅ Match generic "any/all" schemes (available to everyone)
      ❌ Exclude schemes for OTHER specific occupations
    - This gives targeted results while not being too restrictive
    """
    # If user didn't specify occupation, match all schemes
    if not user_occupation:
        return True
    
    # Generic schemes ("any"/"all") are available to everyone
    if not scheme_occupation or scheme_occupation.strip() == "":
        return True
    
    if scheme_occupation.lower() in ("any", "all"):
        return True
    
    # Check if user's occupation is explicitly listed
    allowed = [o.strip().lower() for o in scheme_occupation.split(",")]
    user_occ = user_occupation.strip().lower()
    
    # Match if user's occupation is in the list
    return user_occ in allowed


# ── Main Matching Engine ──────────────────────────────────────────────────────

def match_schemes(user_profile: dict) -> list[dict]:
    """
    Compare a user profile against all scheme rules in the database.

    Args:
        user_profile: dict with keys:
            name (optional), age (int), income (float),
            gender (str), state (str), category (str), occupation (str)

    Returns:
        List of dicts, each containing:
            - scheme_id, scheme_name, scheme_description
            - scheme_deadline, scheme_url
            - matched_fields (list of matched criteria)
            - explanation (human-readable eligibility reason)
            - match_score (int: number of criteria matched, for ranking)
    """
    # Validate and normalize user profile
    user = _normalize_user(user_profile)
    logger.info(f"Matching schemes for user: {user}")

    all_rules = get_all_scheme_rules()
    if not all_rules:
        logger.warning("No scheme rules found in database. Run scraper and extractor first.")
        return []

    eligible = []

    for rule in all_rules:
        matched_fields = []
        failed_fields = []

        # ── Age check ────────────────────────────────────────────────────────
        if _match_age(user.get("age"), rule.get("min_age"), rule.get("max_age")):
            matched_fields.append("age")
        else:
            failed_fields.append("age")

        # ── Income check ─────────────────────────────────────────────────────
        if _match_income(user.get("income"), rule.get("max_income")):
            matched_fields.append("income")
        else:
            failed_fields.append("income")

        # ── Gender check ─────────────────────────────────────────────────────
        if _match_gender(user.get("gender"), rule.get("gender")):
            matched_fields.append("gender")
        else:
            failed_fields.append("gender")

        # ── State check ──────────────────────────────────────────────────────
        if _match_state(user.get("state"), rule.get("state")):
            matched_fields.append("state")
        else:
            failed_fields.append("state")

        # ── Category check ───────────────────────────────────────────────────
        if _match_category(user.get("category"), rule.get("category")):
            matched_fields.append("category")
        else:
            failed_fields.append("category")

        # ── Occupation check ─────────────────────────────────────────────────
        if _match_occupation(user.get("occupation"), rule.get("occupation")):
            matched_fields.append("occupation")
        else:
            failed_fields.append("occupation")

        # ── Eligibility decision ─────────────────────────────────────────────
        # User is eligible only if NO hard criteria failed
        if not failed_fields:
            explanation = generate_explanation(user, rule, matched_fields)
            eligible.append({
                "scheme_id": rule["scheme_id"],
                "scheme_name": rule["scheme_name"],
                "scheme_description": rule.get("scheme_description", ""),
                "scheme_deadline": rule.get("scheme_deadline", ""),
                "scheme_url": rule.get("scheme_url", ""),
                "matched_fields": matched_fields,
                "failed_fields": failed_fields,
                "explanation": explanation,
                "match_score": len(matched_fields),
                "rules": {
                    "min_age": rule.get("min_age"),
                    "max_age": rule.get("max_age"),
                    "max_income": rule.get("max_income"),
                    "gender": rule.get("gender"),
                    "state": rule.get("state"),
                    "category": rule.get("category"),
                    "occupation": rule.get("occupation"),
                }
            })
        else:
            logger.debug(
                f"Scheme '{rule.get('scheme_name')}' not eligible. "
                f"Failed: {failed_fields}"
            )

    # Filter out invalid/junk scheme names (scraped UI elements)
    invalid_keywords = [
        "error", "try again", "sign out", "log out", "sign in", "log in",
        "quick links", "useful links", "get in touch", "contact us", 
        "follow us", "privacy policy", "terms and conditions", "cookie",
        "loading", "please wait", "click here", "read more", "view",
        "home", "about", "help", "faq", "back", "next", "previous"
    ]
    
    filtered_eligible = []
    for scheme in eligible:
        scheme_name = scheme["scheme_name"].lower()
        # Skip if scheme name is too short or contains invalid keywords
        if len(scheme_name) < 10 or any(kw in scheme_name for kw in invalid_keywords):
            logger.debug(f"Filtered out invalid scheme: {scheme['scheme_name']}")
            continue
        filtered_eligible.append(scheme)
    
    # Sort by occupation specificity first, then state specificity, then by match score
    def sort_key(scheme):
        # Priority scoring system
        score = 0
        
        # 1. Occupation-specific schemes get highest priority (100 points)
        scheme_occ = scheme["rules"].get("occupation", "any").lower()
        user_occ = user.get("occupation", "").lower() if user.get("occupation") else ""
        
        if user_occ and scheme_occ not in ("any", "all", ""):
            if user_occ == scheme_occ:
                score += 100  # Exact occupation match
        
        # 2. State-specific schemes get medium priority (50 points)
        scheme_state = scheme["rules"].get("state", "any").lower()
        user_state = user.get("state", "").lower() if user.get("state") else ""
        
        if user_state and scheme_state not in ("any", "all", "central", ""):
            if user_state in scheme_state or scheme_state in user_state:
                score += 50  # State-specific match
        
        # 3. Match score (0-6 base points)
        score += scheme["match_score"]
        
        return score
    
    filtered_eligible.sort(key=sort_key, reverse=True)

    logger.info(f"Found {len(filtered_eligible)} eligible schemes out of {len(all_rules)} total (filtered from {len(eligible)}).")
    return filtered_eligible


def _normalize_user(profile: dict) -> dict:
    """
    Normalize and type-cast user profile fields.
    Handles missing/invalid values gracefully.
    """
    def safe_int(val):
        try:
            return int(val) if val not in (None, "", "None") else None
        except (ValueError, TypeError):
            return None

    def safe_float(val):
        try:
            return float(val) if val not in (None, "", "None") else None
        except (ValueError, TypeError):
            return None

    def safe_str(val):
        return str(val).strip() if val not in (None, "", "None") else None

    return {
        "name": safe_str(profile.get("name")),
        "age": safe_int(profile.get("age")),
        "income": safe_float(profile.get("income")),
        "gender": safe_str(profile.get("gender")),
        "state": safe_str(profile.get("state")),
        "category": safe_str(profile.get("category")),
        "occupation": safe_str(profile.get("occupation")),
    }


# ── Summary Stats ─────────────────────────────────────────────────────────────

def get_match_summary(eligible_schemes: list[dict]) -> dict:
    """
    Generate a summary of the matching results.

    Returns:
        dict with total count, top scheme, and category breakdown.
    """
    if not eligible_schemes:
        return {
            "total": 0,
            "top_scheme": None,
            "categories": {},
        }

    # Count by state
    state_counts = {}
    for s in eligible_schemes:
        state = s["rules"].get("state", "all")
        state_counts[state] = state_counts.get(state, 0) + 1

    return {
        "total": len(eligible_schemes),
        "top_scheme": eligible_schemes[0]["scheme_name"],
        "state_breakdown": state_counts,
        "avg_match_score": sum(s["match_score"] for s in eligible_schemes) / len(eligible_schemes),
    }
