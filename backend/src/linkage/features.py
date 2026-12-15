"""Pair features: what the model sees about two records.

A missing value is NaN, never 0: "we do not know" must stay different from "they disagree".
LightGBM routes NaN down its own branch, so it can learn how much a missing phone matters.

Feature groups (used by the ablation study): names, dob, sex, phone, address, member, context.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

import numpy as np
import psycopg
from rapidfuzz import fuzz
from rapidfuzz.distance import JaroWinkler, Levenshtein

from . import lexicon

NAN = math.nan

FEATURE_GROUPS: dict[str, list[str]] = {
    "names": [
        "given_jw", "given_lev", "given_exact", "given_canon_eq", "given_nick_rel", "given_first_letter_eq",
        "given_is_initial", "given_prefix", "given_dm_eq",
        "family_jw", "family_lev", "family_exact", "family_prefix", "family_dm_eq",
        "names_swap_sim", "middle_state", "given_logfreq", "family_logfreq",
    ],
    "dob": ["dob_eq", "dob_year_eq", "dob_month_eq", "dob_day_eq", "dob_swapped", "dob_year_diff", "dob_lev"],
    "sex": ["sex_match"],
    "phone": ["phone_eq", "phone_lev", "phone_last4_eq"],
    "address": ["street_sim", "house_number_eq", "postal_eq", "city_eq", "state_eq"],
    "member": ["member_prefix_eq", "member_suffix_eq"],
    "context": ["same_source", "source_pair", "date_gap_years", "block_passes"],
}
FEATURE_NAMES: list[str] = [f for names in FEATURE_GROUPS.values() for f in names]
GROUP_OF = {f: g for g, names in FEATURE_GROUPS.items() for f in names}
CATEGORICAL = ["source_pair"]

# +1: the model may only get more confident as this feature increases (-1: less confident).
MONOTONE: dict[str, int] = {
    "given_jw": 1, "given_lev": 1, "family_jw": 1, "family_lev": 1, "dob_eq": 1, "dob_year_eq": 1,
    "phone_eq": 1, "street_sim": 1, "postal_eq": 1, "member_suffix_eq": 1, "member_prefix_eq": 1,
    "dob_lev": -1, "dob_year_diff": -1, "phone_lev": -1,
}


@dataclass
class NameStats:
    """Frozen name frequencies (counts over all records at training time); rarer names are better evidence."""
    given: dict[str, int] = field(default_factory=dict)
    family: dict[str, int] = field(default_factory=dict)

    def given_log(self, name: str | None) -> float:
        return math.log1p(self.given.get(name, 0)) if name else NAN

    def family_log(self, name: str | None) -> float:
        return math.log1p(self.family.get(name, 0)) if name else NAN

    @classmethod
    def from_db(cls, conn: psycopg.Connection) -> NameStats:
        g = dict(conn.execute("SELECT given_norm, count(*) FROM source_record WHERE given_norm IS NOT NULL GROUP BY 1").fetchall())
        f = dict(conn.execute("SELECT family_norm, count(*) FROM source_record WHERE family_norm IS NOT NULL GROUP BY 1").fetchall())
        return cls(g, f)

    def to_json(self) -> dict:
        return {"given": self.given, "family": self.family}

    @classmethod
    def from_json(cls, d: dict) -> NameStats:
        return cls(d["given"], d["family"])


_LOAD_COLUMNS = ("record_id, source_system_id, given_norm, given_canon, family_norm, middle_initial, dob, sex, phone10, "
                 "street_norm, city_norm, state_norm, postal, member_prefix, member_suffix, record_date, "
                 "family_dm, given_dm")


def fetch_rows(conn: psycopg.Connection, partition: str | None = None, ids: list[int] | None = None) -> list[tuple]:
    """source_record rows in the column order Records expects."""
    if ids is not None:
        return conn.execute(f"SELECT {_LOAD_COLUMNS} FROM source_record WHERE record_id = ANY(%s) ORDER BY record_id",
                            (ids,)).fetchall()
    return conn.execute(f"SELECT {_LOAD_COLUMNS} FROM source_record "
                        "WHERE (%(p)s::text IS NULL OR partition = %(p)s) ORDER BY record_id", {"p": partition}).fetchall()


class Records:
    """Columnar copy of source_record rows (one Python list per column) for fast pair loops."""

    def __init__(self, rows: list[tuple]):
        cols = list(zip(*rows)) if rows else [()] * 18
        (self.ids, self.source, self.given, self.given_canon, self.family, self.middle, dob, self.sex, self.phone,
         self.street, self.city, self.state, self.postal, self.m_prefix, self.m_suffix, rdate, self.family_dm,
         self.given_dm) = [list(c) for c in cols]
        self.dob = [(d.year, d.month, d.day) if d else None for d in dob]
        self.rdate = [d.toordinal() if d else None for d in rdate]
        self.index = {rid: i for i, rid in enumerate(self.ids)}
        self.house = [self._house(s) for s in self.street]
        self.canon_sets = [lexicon.canon_set(g) for g in self.given]

    @staticmethod
    def _house(street: str | None) -> str | None:
        if not street:
            return None
        tok = street.split(" ", 1)[0]
        return tok if tok[:1].isdigit() else None

    def __len__(self) -> int:
        return len(self.ids)

    @classmethod
    def load(cls, conn: psycopg.Connection, partition: str | None = None, ids: list[int] | None = None) -> Records:
        return cls(fetch_rows(conn, partition, ids))


def _eq(a, b) -> float:
    return NAN if a is None or b is None else (1.0 if a == b else 0.0)


def _pair(R: Records, i: int, j: int, stats: NameStats) -> list[float]:
    ga, gb, fa, fb = R.given[i], R.given[j], R.family[i], R.family[j]
    both_g = ga is not None and gb is not None
    both_f = fa is not None and fb is not None

    # --- names ---------------------------------------------------------------------------------
    if both_g:
        g_jw = JaroWinkler.similarity(ga, gb)
        g_lev = Levenshtein.normalized_similarity(ga, gb)
        g_exact = 1.0 if ga == gb else 0.0
        ca, cb = R.given_canon[i], R.given_canon[j]
        g_canon = 1.0 if ca == cb else 0.0
        g_nick = 1.0 if (ga != gb and (R.canon_sets[i] & R.canon_sets[j])) else 0.0
        g_first = 1.0 if ga[0] == gb[0] else 0.0
        g_init = 1.0 if (len(ga) == 1 or len(gb) == 1) else 0.0
        short, long_ = (ga, gb) if len(ga) <= len(gb) else (gb, ga)
        g_prefix = 1.0 if (short != long_ and len(short) >= 2 and long_.startswith(short)) else 0.0
    else:
        g_jw = g_lev = g_exact = g_canon = g_nick = g_first = g_init = g_prefix = NAN
    g_dm = _eq(R.given_dm[i], R.given_dm[j])

    if both_f:
        f_jw = JaroWinkler.similarity(fa, fb)
        f_lev = Levenshtein.normalized_similarity(fa, fb)
        f_exact = 1.0 if fa == fb else 0.0
        short, long_ = (fa, fb) if len(fa) <= len(fb) else (fb, fa)
        f_prefix = 1.0 if (short != long_ and len(short) >= 4 and long_.startswith(short)) else 0.0
    else:
        f_jw = f_lev = f_exact = f_prefix = NAN
    f_dm = _eq(R.family_dm[i], R.family_dm[j])

    if both_g and both_f:
        swap = min(JaroWinkler.similarity(ga, fb), JaroWinkler.similarity(fa, gb))
    else:
        swap = NAN
    ma, mb = R.middle[i], R.middle[j]
    middle = NAN if (not ma or not mb) else (1.0 if ma == mb else 0.0)
    # frequency of the rarer of the two names: agreeing on a rare name is stronger evidence
    g_freq = min(stats.given_log(ga), stats.given_log(gb)) if both_g else NAN
    f_freq = min(stats.family_log(fa), stats.family_log(fb)) if both_f else NAN

    # --- dob -------------------------------------------------------------------------------------
    da, db_ = R.dob[i], R.dob[j]
    if da is not None and db_ is not None:
        d_eq = 1.0 if da == db_ else 0.0
        d_y = 1.0 if da[0] == db_[0] else 0.0
        d_m = 1.0 if da[1] == db_[1] else 0.0
        d_d = 1.0 if da[2] == db_[2] else 0.0
        d_swap = 1.0 if (da[0] == db_[0] and da[1] == db_[2] and da[2] == db_[1] and da[1] != da[2]) else 0.0
        d_ydiff = float(abs(da[0] - db_[0]))
        d_lev = float(Levenshtein.distance(f"{da[0]:04d}{da[1]:02d}{da[2]:02d}", f"{db_[0]:04d}{db_[1]:02d}{db_[2]:02d}"))
    else:
        d_eq = d_y = d_m = d_d = d_swap = d_ydiff = d_lev = NAN

    # --- phone -----------------------------------------------------------------------------------
    pa, pb = R.phone[i], R.phone[j]
    if pa and pb:
        p_eq = 1.0 if pa == pb else 0.0
        p_lev = float(Levenshtein.distance(pa, pb))
        p_last4 = 1.0 if pa[-4:] == pb[-4:] else 0.0
    else:
        p_eq = p_lev = p_last4 = NAN

    # --- address ---------------------------------------------------------------------------------
    sa, sb = R.street[i], R.street[j]
    s_sim = fuzz.token_set_ratio(sa, sb) / 100.0 if sa and sb else NAN
    h_eq = _eq(R.house[i], R.house[j])
    zip_eq = _eq(R.postal[i], R.postal[j])
    city_eq = _eq(R.city[i], R.city[j])
    state_eq = _eq(R.state[i], R.state[j])

    # --- member number fragments (each source keeps a different end of the number) ------------------
    xa, xb = R.m_prefix[i], R.m_prefix[j]
    if xa and xb:
        n = min(len(xa), len(xb))
        m_pre = 1.0 if (n >= 3 and xa[:n] == xb[:n]) else (0.0 if n >= 3 else NAN)
    else:
        m_pre = NAN
    xa, xb = R.m_suffix[i], R.m_suffix[j]
    if xa and xb:
        n = min(len(xa), len(xb))
        m_suf = 1.0 if (n >= 2 and xa[-n:] == xb[-n:]) else (0.0 if n >= 2 else NAN)
    else:
        m_suf = NAN

    # --- context ---------------------------------------------------------------------------------
    sra, srb = R.source[i], R.source[j]
    lo, hi = (sra, srb) if sra <= srb else (srb, sra)
    lo, hi = min(lo, 5), min(hi, 5)          # ids above 4 (API, new sources) share one bucket
    ra, rb = R.rdate[i], R.rdate[j]
    gap = abs(ra - rb) / 365.25 if ra is not None and rb is not None else NAN
    # how many of blocking passes B1-B4 would propose this pair (computed here, not read from the DB,
    # so a pair rescored inside a cluster or scored by the API gets the same value as a training pair)
    tail_a, tail_b = R.m_suffix[i], R.m_suffix[j]
    tail_eq = bool(tail_a and tail_b and len(tail_a) >= 4 and len(tail_b) >= 4 and tail_a[-4:] == tail_b[-4:])
    fam_or_year = f_dm == 1.0 or d_y == 1.0
    n_passes = ((f_dm == 1.0 and d_y == 1.0) + (g_dm == 1.0 and d_eq == 1.0) + (p_eq == 1.0)
                + (tail_eq and fam_or_year))

    return [
        g_jw, g_lev, g_exact, g_canon, g_nick, g_first, g_init, g_prefix, g_dm,
        f_jw, f_lev, f_exact, f_prefix, f_dm,
        swap, middle, g_freq, f_freq,
        d_eq, d_y, d_m, d_d, d_swap, d_ydiff, d_lev,
        _eq(R.sex[i], R.sex[j]),
        p_eq, p_lev, p_last4,
        s_sim, h_eq, zip_eq, city_eq, state_eq,
        m_pre, m_suf,
        1.0 if sra == srb else 0.0, float((lo - 1) * 5 + (hi - 1)), gap, float(n_passes),
    ]


def pair_features(R: Records, a_ids, b_ids, stats: NameStats) -> np.ndarray:
    """Feature matrix (n_pairs, n_features) for record-id pairs that all exist in R."""
    idx = R.index
    out = np.empty((len(a_ids), len(FEATURE_NAMES)), dtype=np.float32)
    for k, (a, b) in enumerate(zip(a_ids, b_ids)):
        out[k] = _pair(R, idx[a], idx[b], stats)
    return out


def feature_columns(names: list[str]) -> list[int]:
    return [FEATURE_NAMES.index(n) for n in names]


def drop_group_columns(group: str) -> list[int]:
    """Column indices that remain when one feature group is removed (for ablations)."""
    return [k for k, n in enumerate(FEATURE_NAMES) if GROUP_OF[n] != group]
