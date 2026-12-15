"""Turn the model's per-feature contributions into short human-readable reasons for the review UI."""
from __future__ import annotations

import math

from . import features as F


def _pct(v: float) -> str:
    return f"{v * 100:.0f}%"


def _phrase(feature: str, value: float) -> str:
    """Describe one feature value in words. NaN means one side is missing."""
    if math.isnan(value):
        missing = {
            "dob": "a date of birth is missing", "sex": "a sex value is missing", "phone": "a phone number is missing",
            "address": "an address is missing", "member": "a member number is missing",
        }
        group = F.GROUP_OF[feature]
        return missing.get(group, "a value is missing")
    yes = value >= 0.5
    table = {
        "given_exact": ("same given name", "different given names"),
        "given_canon_eq": ("given names are the same after folding nicknames", "given names differ even after folding nicknames"),
        "given_nick_rel": ("given names are nickname or spelling variants", "no nickname relation between given names"),
        "given_first_letter_eq": ("given names start with the same letter", "given names start with different letters"),
        "given_is_initial": ("one given name is only an initial", "both given names are complete"),
        "given_prefix": ("one given name is a truncation of the other", "no truncation between given names"),
        "given_dm_eq": ("given names sound alike", "given names do not sound alike"),
        "family_exact": ("same family name", "different family names"),
        "family_prefix": ("one family name is a truncation of the other", "no truncation between family names"),
        "family_dm_eq": ("family names sound alike", "family names do not sound alike"),
        "middle_state": ("same middle initial", "different middle initials"),
        "dob_eq": ("same date of birth", "different dates of birth"),
        "dob_year_eq": ("same birth year", "different birth years"),
        "dob_month_eq": ("same birth month", "different birth months"),
        "dob_day_eq": ("same birth day", "different birth days"),
        "dob_swapped": ("day and month look swapped", "day and month are not swapped"),
        "sex_match": ("same sex", "different sex"),
        "phone_eq": ("same phone number", "different phone numbers"),
        "phone_last4_eq": ("phone numbers end the same", "phone numbers end differently"),
        "house_number_eq": ("same house number", "different house numbers"),
        "postal_eq": ("same postal code", "different postal codes"),
        "city_eq": ("same city", "different cities"),
        "state_eq": ("same state", "different states"),
        "member_prefix_eq": ("member numbers start the same", "member numbers start differently"),
        "member_suffix_eq": ("member numbers end the same", "member numbers end differently"),
        "same_source": ("both records are from the same source system", "records are from different source systems"),
    }
    if feature in table:
        return table[feature][0 if yes else 1]
    if feature == "given_jw":
        return f"given names are {_pct(value)} similar"
    if feature == "given_lev":
        return f"given names are {_pct(value)} similar (edit distance)"
    if feature == "family_jw":
        return f"family names are {_pct(value)} similar"
    if feature == "family_lev":
        return f"family names are {_pct(value)} similar (edit distance)"
    if feature == "names_swap_sim":
        return "given and family names look swapped" if value > 0.9 else "names are not swapped"
    if feature == "given_logfreq":
        return "given name is rare" if value < 4 else "given name is common"
    if feature == "family_logfreq":
        return "family name is rare" if value < 4 else "family name is common"
    if feature == "dob_year_diff":
        return "birth years are equal" if value == 0 else f"birth years differ by {value:.0f}"
    if feature == "dob_lev":
        return "birth dates are identical" if value == 0 else f"birth dates differ by {value:.0f} digit(s)"
    if feature == "phone_lev":
        return "phone numbers are identical" if value == 0 else f"phone numbers differ by {value:.0f} digit(s)"
    if feature == "street_sim":
        return f"street addresses are {_pct(value)} similar"
    if feature == "date_gap_years":
        return f"records are {value:.1f} years apart"
    if feature == "block_passes":
        return f"found by {value:.0f} of 4 blocking rules"
    if feature == "source_pair":
        return "source-system combination"
    return feature.replace("_", " ")


TOPIC_OF = {}
for _f in F.FEATURE_NAMES:
    if _f.startswith("given_"):
        TOPIC_OF[_f] = "given name"
    elif _f.startswith("family_"):
        TOPIC_OF[_f] = "family name"
    elif _f in ("names_swap_sim", "middle_state"):
        TOPIC_OF[_f] = "name order / middle initial"
    elif _f.startswith("dob_"):
        TOPIC_OF[_f] = "date of birth"
    elif _f == "sex_match":
        TOPIC_OF[_f] = "sex"
    elif _f.startswith("phone_"):
        TOPIC_OF[_f] = "phone"
    elif F.GROUP_OF[_f] == "address":
        TOPIC_OF[_f] = "address"
    elif _f.startswith("member_"):
        TOPIC_OF[_f] = "member number"
# context features (blocking rules found, source pair, date gap) are bookkeeping, not reasons a person can act on

def _v(vals: dict[str, float], name: str) -> float | None:
    x = vals.get(name)
    return None if x is None or math.isnan(x) else x


def _topic_text(topic: str, vals: dict[str, float]) -> str | None:
    """One plain-English phrase for a topic, from the feature values of the pair."""
    if topic == "date of birth":
        if _v(vals, "dob_eq") == 1:
            return "same date of birth"
        if _v(vals, "dob_swapped") == 1:
            return "day and month look swapped"
        if _v(vals, "dob_eq") is None:
            return "a date of birth is missing"
        if _v(vals, "dob_year_eq") == 1:
            return "same birth year, different day or month"
        return f"different dates of birth ({_v(vals, 'dob_lev'):.0f} digit(s) differ)"
    if topic == "given name":
        if _v(vals, "given_exact") == 1:
            return "same given name"
        if _v(vals, "given_nick_rel") == 1:
            return "given names are nickname or spelling variants"
        if _v(vals, "given_is_initial") == 1:
            return "one given name is only an initial"
        if _v(vals, "given_prefix") == 1:
            return "one given name is a truncation of the other"
        if _v(vals, "given_dm_eq") == 1:
            return "given names sound alike"
        jw = _v(vals, "given_jw")
        return f"given names are {_pct(jw)} similar" if jw is not None else "a given name is missing"
    if topic == "family name":
        if _v(vals, "family_exact") == 1:
            return "same family name"
        if _v(vals, "family_prefix") == 1:
            return "one family name is a truncation of the other"
        if _v(vals, "family_dm_eq") == 1:
            return "family names sound alike"
        jw = _v(vals, "family_jw")
        return f"family names are {_pct(jw)} similar" if jw is not None else "a family name is missing"
    if topic == "name order / middle initial":
        sw = _v(vals, "names_swap_sim")
        if sw is not None and sw > 0.9:
            return "given and family names look swapped"
        mid = _v(vals, "middle_state")
        if mid == 1:
            return "same middle initial"
        if mid == 0:
            return "different middle initials"
        return None                               # nothing to say: the topic is left out
    if topic == "sex":
        sm = _v(vals, "sex_match")
        return "same sex" if sm == 1 else ("different sex" if sm == 0 else "a sex value is missing")
    if topic == "phone":
        if _v(vals, "phone_eq") == 1:
            return "same phone number"
        lev = _v(vals, "phone_lev")
        if lev is None:
            return "no phone number on one side"
        return f"phone numbers differ by {lev:.0f} digit(s)" if lev <= 2 else "different phone numbers"
    if topic == "address":
        pe, he, ss = _v(vals, "postal_eq"), _v(vals, "house_number_eq"), _v(vals, "street_sim")
        if pe == 1 and he == 1:
            return "same house number and postal code"
        if pe == 1:
            return "same postal code"
        if ss is not None and ss >= 0.8:
            return "similar street address"
        if any(x is not None for x in (pe, he, ss, _v(vals, "city_eq"))):
            return "different addresses"
        return "an address is missing"
    if topic == "member number":
        eqs = [_v(vals, "member_prefix_eq"), _v(vals, "member_suffix_eq")]
        eqs = [e for e in eqs if e is not None]
        if not eqs:
            return "no comparable member number"
        return "member numbers agree where they can be compared" if all(e == 1 for e in eqs) else "member numbers differ"
    return topic


# A reason that only says "there is nothing to compare" is not evidence either way, even when the model's
# interactions give it a non-zero effect, so it is reported as neutral rather than as for or against.
_NO_DATA_MARKERS = ("is missing", "are missing", "no phone number", "no comparable")


def is_neutral(text: str) -> bool:
    return any(m in text for m in _NO_DATA_MARKERS)


def top_reasons(feature_names: list[str], x_row, contrib_row, k: int = 5, min_effect: float = 0.15) -> list[dict]:
    """Contributions summed per topic (given name, date of birth, phone, ...), strongest first.

    contrib_row has len(feature_names)+1 log-odds values (bias last). Positive effects push toward
    "same person", negative toward "different people".
    """
    vals = {n: float(x_row[F.FEATURE_NAMES.index(n)]) for n in F.FEATURE_NAMES}
    totals: dict[str, float] = {}
    for i, name in enumerate(feature_names):
        topic = TOPIC_OF.get(name)
        if topic is not None:
            totals[topic] = totals.get(topic, 0.0) + float(contrib_row[i])
    out = []
    for topic, v in totals.items():
        if abs(v) < min_effect:
            continue
        text = _topic_text(topic, vals)
        if text is None:
            continue
        direction = "neutral" if is_neutral(text) else ("match" if v > 0 else "no_match")
        out.append({"feature": topic, "effect": round(v, 3), "direction": direction, "text": text})
    out.sort(key=lambda r: (r["direction"] == "neutral", -abs(r["effect"])))      # evidence first, "no data" last
    return out[:k]
