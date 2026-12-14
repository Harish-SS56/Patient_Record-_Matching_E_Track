"""Every tunable generation parameter lives here, so the other modules hold no magic numbers.

Change a value here, regenerate with the same seed, and the whole dataset changes
deterministically. Noise rates were calibrated on the dev split only (see check.py).
"""
from datetime import date

SEED = 20261214
N_RECORDS = 200_000

TODAY = date(2026, 12, 14)
WINDOW_START = date(2016, 1, 1)   # earliest record date
WINDOW_END = date(2026, 12, 1)    # latest record date

LOCALE_MIX = {"US": 0.70, "IN": 0.30}

# Four source systems. Weights are the share of records each one holds.
SOURCES = {"HOSP": 0.35, "CLINIC": 0.25, "PHARM": 0.25, "CLAIMS": 0.15}
SOURCES_PER_ENTITY = {1: 0.35, 2: 0.35, 3: 0.20, 4: 0.10}
RECORDS_PER_ENTITY = {1: 0.30, 2: 0.25, 3: 0.20, 4: 0.12, 5: 0.07, 6: 0.04, 7: 0.01, 8: 0.01}

# Household shapes. Anyone in a multi-person household shares an address, often a
# phone and an insurance policy number, which is where the lookalike negatives come from.
HOUSEHOLD_TYPES = {
    "single": 0.62,
    "couple": 0.15,
    "family": 0.12,          # two adults and one to three children
    "single_parent": 0.04,   # one adult and one or two children
    "jr_sr": 0.02,           # parent and adult child with the same full name
    "siblings": 0.03,        # two or three adult siblings at one address
    "twins": 0.02,           # twin pair, usually with a parent
}
TWIN_WITH_PARENT = 0.70
TWIN_SAME_GENDER = 0.70
TWIN_SIMILAR_NAME = 0.60     # second twin's given name starts with the same letter

# Locality pool sizes. Localities are drawn with a Zipf skew so many people share a zip.
N_LOCALITIES = {"US": 2500, "IN": 1200}
N_STREETS = {"US": 20000, "IN": 12000}
LOCALITY_ZIPF = 0.7
NAME_ZIPF = 0.9              # used for locales whose name lists carry no frequencies

# Life events
P_MIDDLE_NAME = {"US": 0.45, "IN": 0.25}
P_SHARE_SURNAME = {"US": 0.60, "IN": 0.75}   # a wife adopting her husband's family name
P_SECOND_PHONE = 0.20
P_NO_PHONE_ADULT = 0.03
P_CHILD_USES_PARENT_PHONE = 0.60
P_SPOUSE_SHARES_PHONE = 0.25
P_INSURED = 0.85
ADDRESS_COUNT = {1: 0.62, 2: 0.28, 3: 0.10}
P_MOVE_SAME_LOCALITY = 0.40

# Noise. A record's field is corrupted with probability BASE * source multiplier * locale
# multiplier. Corruptions to one name field are mutually exclusive. "nickname" is the chance
# of using a short form *given that the name has one* in lexicon.py.
NOISE_BASE = {
    "nickname": 0.22,
    "initial_given": 0.030,
    "short_form": 0.010,
    "given_phonetic": 0.020,
    "given_typo": 0.040,
    "family_phonetic": 0.020,
    "family_typo": 0.040,
    "punct": 0.300,           # only applies to names containing a space, hyphen or apostrophe
    "swapped_names": 0.015,
    "dob_swap_dm": 0.022,
    "dob_year": 0.011,
    "dob_day": 0.007,
    "dob_missing": 0.012,
    "gender_missing": 0.010,
    "phone_missing": 0.110,
    "phone_typo": 0.020,
    "addr_missing": 0.040,
    "addr_typo": 0.035,
    "member_missing": 0.060,
    "member_typo": 0.015,
    "placeholder": 0.015,
}
SOURCE_MULT = {
    "HOSP":   {"given_typo": 0.7, "family_typo": 0.7, "nickname": 0.6, "dob_missing": 0.3,
               "phone_missing": 0.7, "addr_missing": 0.3, "placeholder": 0.6},
    "CLINIC": {"given_typo": 1.6, "family_typo": 1.6, "dob_swap_dm": 1.5, "dob_day": 1.5,
               "phone_typo": 1.5, "placeholder": 1.4},
    "PHARM":  {"nickname": 1.6, "initial_given": 1.6, "dob_missing": 3.0, "phone_missing": 0.5,
               "dob_swap_dm": 1.3, "placeholder": 1.5},
    "CLAIMS": {"given_typo": 0.4, "family_typo": 0.4, "nickname": 0.2, "initial_given": 0.2,
               "phone_missing": 1.6, "addr_missing": 3.0, "member_missing": 0.3, "placeholder": 0.0},
}
LOCALE_MULT = {
    "US": {},
    "IN": {"swapped_names": 2.7, "given_phonetic": 1.5, "family_phonetic": 1.5,
           "initial_given": 2.0, "short_form": 3.0, "nickname": 1.2, "dob_swap_dm": 1.2},
}

# Real data is sloppy in bursts: a minority of records (rushed entry, bad scan) carry several
# errors at once. Each record draws a multiplier applied to every noise rate above.
SLOPPY_SHARE = 0.12
SLOPPY_MULT = 3.0
CAREFUL_MULT = 0.85

# Placeholders some systems write for "unknown"
PLACEHOLDER_PHONE = "0000000000"
PLACEHOLDER_DOB = date(1900, 1, 1)

# Split rule: entity-disjoint, by household so twins and families stay on one side.
SPLIT_DEV_BELOW = 0.10
SPLIT_TEST_BELOW = 0.30   # [0.10, 0.30) -> sealed test, the rest -> bulk
