"""
Name Matching Engine for Police Records
----------------------------------------
Combines three layers of evidence to score how likely two records refer
to the same person, even when names are misspelled, transliterated, or
recorded inconsistently across regional languages/scripts:

1. Phonetic layer   - Soundex & Metaphone codes catch names that *sound*
                       alike even when spelled very differently
                       (e.g. "Mohammed" vs "Muhamad").
2. Fuzzy layer      - Edit-distance based scores (Levenshtein ratio,
                       Jaro-Winkler, token-sort) catch typos, partial
                       names, and word-order swaps.
3. Probabilistic     - A simplified Fellegi-Sunter record-linkage model
   layer               combines per-field evidence (name, DOB, gender,
                       address, ID number) into a single match
                       probability using learned-style weights, rather
                       than a flat average.

This mirrors how real police/CCTNS-style record-linkage systems reduce
false negatives caused by spelling variation while still controlling
false positives via multi-field corroboration.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import jellyfish
from rapidfuzz import fuzz


# ---------------------------------------------------------------------------
# 1. Phonetic layer
# ---------------------------------------------------------------------------

def phonetic_codes(name: str) -> dict:
    """Return Soundex and Metaphone codes for a name."""
    if not name:
        return {"soundex": "", "metaphone": ""}
    cleaned = name.strip().upper()
    return {
        "soundex": jellyfish.soundex(cleaned),
        "metaphone": jellyfish.metaphone(cleaned),
    }


def phonetic_similarity(name_a: str, name_b: str) -> float:
    """1.0 if Soundex AND Metaphone both agree, 0.5 if one agrees, else 0."""
    a, b = phonetic_codes(name_a), phonetic_codes(name_b)
    soundex_match = a["soundex"] != "" and a["soundex"] == b["soundex"]
    metaphone_match = a["metaphone"] != "" and a["metaphone"] == b["metaphone"]
    if soundex_match and metaphone_match:
        return 1.0
    if soundex_match or metaphone_match:
        return 0.5
    return 0.0


# ---------------------------------------------------------------------------
# 2. Fuzzy layer
# ---------------------------------------------------------------------------

def fuzzy_similarity(name_a: str, name_b: str) -> dict:
    a = (name_a or "").strip().lower()
    b = (name_b or "").strip().lower()
    if not a or not b:
        return {"ratio": 0.0, "jaro_winkler": 0.0, "token_sort": 0.0}
    return {
        "ratio": fuzz.ratio(a, b) / 100.0,
        "jaro_winkler": jellyfish.jaro_winkler_similarity(a, b),
        "token_sort": fuzz.token_sort_ratio(a, b) / 100.0,
    }


# ---------------------------------------------------------------------------
# 3. Probabilistic record-linkage layer (simplified Fellegi-Sunter)
# ---------------------------------------------------------------------------
# Each field gets an "m-probability" (chance it agrees given a TRUE match)
# and a "u-probability" (chance it agrees by pure coincidence given a
# NON-match). log2(m/u) is the weight added on agreement; log2((1-m)/(1-u))
# is the (negative) weight added on disagreement. This is the same logic
# used in classical record-linkage systems (e.g. Fellegi & Sunter, 1969).

FIELD_WEIGHTS = {
    "name": {"m": 0.94, "u": 0.06},
    "dob": {"m": 0.97, "u": 0.01},
    "gender": {"m": 0.99, "u": 0.50},
    "address": {"m": 0.85, "u": 0.10},
    "id_number": {"m": 0.99, "u": 0.001},
}


def _field_weight(field_name: str, agreement_score: float) -> float:
    """agreement_score in [0,1] is treated as a soft agreement probability."""
    m = FIELD_WEIGHTS[field_name]["m"]
    u = FIELD_WEIGHTS[field_name]["u"]
    agree_w = math.log2(m / u)
    disagree_w = math.log2((1 - m) / (1 - u))
    # Linearly blend between full-agree and full-disagree weight
    return agreement_score * agree_w + (1 - agreement_score) * disagree_w


@dataclass
class MatchResult:
    query_name: str
    candidate_name: str
    candidate_id: Optional[str] = None
    soundex: str = ""
    metaphone: str = ""
    fuzzy_ratio: float = 0.0
    jaro_winkler: float = 0.0
    token_sort: float = 0.0
    phonetic_score: float = 0.0
    name_score: float = 0.0
    field_scores: dict = field(default_factory=dict)
    total_weight: float = 0.0
    match_probability: float = 0.0
    verdict: str = ""
    extra: dict = field(default_factory=dict)


def score_pair(
    query: dict,
    candidate: dict,
) -> MatchResult:
    """
    query / candidate: dicts that may contain keys
    'name', 'dob', 'gender', 'address', 'id_number'
    Only 'name' is required.
    """
    name_a, name_b = query.get("name", ""), candidate.get("name", "")

    phon = phonetic_similarity(name_a, name_b)
    fz = fuzzy_similarity(name_a, name_b)

    # Blended name-agreement score used both for display and as the
    # "name" field's agreement probability in the Fellegi-Sunter sum.
    name_agreement = max(
        phon * 0.9,                     # phonetic alone is strong evidence
        fz["ratio"] * 0.95,
        fz["jaro_winkler"] * 0.95,
        fz["token_sort"] * 0.9,
    )

    total_weight = _field_weight("name", name_agreement)
    field_scores = {"name": round(name_agreement, 4)}

    for f, weight_key in [
        ("dob", "dob"),
        ("gender", "gender"),
        ("address", "address"),
        ("id_number", "id_number"),
    ]:
        if query.get(f) and candidate.get(f):
            qa, ca = str(query[f]).strip().lower(), str(candidate[f]).strip().lower()
            if f == "address":
                agreement = fuzz.token_set_ratio(qa, ca) / 100.0
            else:
                agreement = 1.0 if qa == ca else 0.0
            total_weight += _field_weight(weight_key, agreement)
            field_scores[f] = round(agreement, 4)

    # Convert summed log-weight to a 0-1 probability via logistic function
    match_probability = 1 / (1 + math.exp(-total_weight))

    if match_probability >= 0.85:
        verdict = "STRONG MATCH"
    elif match_probability >= 0.6:
        verdict = "POSSIBLE MATCH"
    elif match_probability >= 0.35:
        verdict = "WEAK MATCH"
    else:
        verdict = "NO MATCH"

    codes_a = phonetic_codes(name_a)

    return MatchResult(
        query_name=name_a,
        candidate_name=name_b,
        candidate_id=candidate.get("id_number") or candidate.get("id"),
        soundex=codes_a["soundex"],
        metaphone=codes_a["metaphone"],
        fuzzy_ratio=round(fz["ratio"], 4),
        jaro_winkler=round(fz["jaro_winkler"], 4),
        token_sort=round(fz["token_sort"], 4),
        phonetic_score=round(phon, 4),
        name_score=round(name_agreement, 4),
        field_scores=field_scores,
        total_weight=round(total_weight, 4),
        match_probability=round(match_probability, 4),
        verdict=verdict,
    )


def rank_candidates(query: dict, candidates: list[dict], top_n: int = 25) -> list[MatchResult]:
    results = [score_pair(query, c) for c in candidates]
    results.sort(key=lambda r: r.match_probability, reverse=True)
    return results[:top_n]
