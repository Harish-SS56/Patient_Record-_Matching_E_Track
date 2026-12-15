# # from datetime import date

# # import pytest

# # from linkage import normalize as N
# # from linkage.lexicon import canonical_given


# # @pytest.mark.parametrize("raw,expected", [
# #     ("  O'Brien ", "obrien"),
# #     ("Anne-Marie", "anne marie"),
# #     ("JOSÉ", "jose"),
# #     ("Dr. Smith", "smith"),
# #     ("", None),
# #     (None, None),
# #     ("unknown", None),
# # ])
# # def test_clean_name(raw, expected):
# #     assert N.clean_name(raw) == expected


# # @pytest.mark.parametrize("raw,expected", [
# #     ("M", "M"), ("male", "M"), ("Female", "F"), ("2", "F"), ("1", "M"), ("U", None), ("", None), (None, None),
# # ])
# # def test_clean_sex(raw, expected):
# #     assert N.clean_sex(raw) == expected


# # def test_clean_dob_rejects_placeholders_and_impossible_dates():
# #     assert N.clean_dob(date(1900, 1, 1)) is None            # PHARM placeholder
# #     assert N.clean_dob(date(1970, 1, 1)) is None            # epoch default
# #     assert N.clean_dob(date(1875, 5, 5)) is None
# #     assert N.clean_dob(date(2030, 1, 1), today=date(2025, 1, 1)) is None   # born after the record
# #     assert N.clean_dob(date(1980, 3, 26)) == date(1980, 3, 26)
# #     assert N.clean_dob(None) is None


# # @pytest.mark.parametrize("raw,expected", [
# #     ("+91 72911 82805", "7291182805"),
# #     ("74836-48293", "7483648293"),
# #     ("(307) 520-1167", "3075201167"),
# #     ("+13724964803", "3724964803"),
# #     ("0000000000", None),                                   # CLINIC placeholder
# #     ("12345", None),
# #     (None, None),
# # ])
# # def test_clean_phone(raw, expected):
# #     assert N.clean_phone(raw) == expected


# # def test_clean_street_expands_abbreviations_and_drops_units():
# #     a = N.clean_street("2359 Anne Motorway")
# #     b = N.clean_street("2359 ANNE Mtwy.")
# #     assert a is not None and a.startswith("2359 anne")
# #     assert N.clean_street("1379 Rachel Spurs #27") == N.clean_street("1379 Rachel Spurs")
# #     assert N.clean_street("UNKNOWN") is None                # HOSP placeholder


# # def test_clean_postal_keeps_digits_only():
# #     assert N.clean_postal("813 647") == "813647"
# #     assert N.clean_postal("") is None


# # def test_member_fragment_basics():
# #     assert N.clean_member_fragment("") is None
# #     assert N.clean_member_fragment(None) is None
# #     assert N.clean_member_fragment("  MCD53497 ").lower() == "mcd53497"


# # def test_nicknames_share_a_canonical_form():
# #     assert canonical_given("mike") == canonical_given("michael")
# #     assert canonical_given("bill") == canonical_given("william")
# #     assert canonical_given("zzzqx") == "zzzqx"


# # def test_normalise_input_splits_member_id_into_prefix_and_suffix():
# #     r = N.normalise_input({"given_name": "Asha", "family_name": "Rao", "member_id": "ABCD12345678WXYZ"}, "API", "k1")
# #     assert r.member_prefix and r.member_suffix
# #     assert r.member_prefix.lower().startswith("abcd1234")
# #     assert r.member_suffix.lower().endswith("5678wxyz")
# #     assert r.source == "API" and r.source_record_key == "k1"
# from datetime import date

# import pytest

# from linkage import normalize as N
# from linkage.lexicon import canonical_given


# @pytest.mark.parametrize("raw,expected", [
#     ("  O'Brien ", "obrien"),
#     ("Anne-Marie", "anne marie"),
#     ("JOSÉ", "jose"),
#     ("Dr. Smith", "smith"),
#     ("", None),
#     (None, None),
#     ("unknown", None),
# ])
# def test_clean_name(raw, expected):
#     assert N.clean_name(raw) == expected


# @pytest.mark.parametrize("raw,expected", [
#     ("M", "M"), ("male", "M"), ("Female", "F"), ("2", "F"), ("1", "M"), ("U", None), ("", None), (None, None),
# ])
# def test_clean_sex(raw, expected):
#     assert N.clean_sex(raw) == expected


# def test_clean_dob_rejects_placeholders_and_impossible_dates():
#     assert N.clean_dob(date(1900, 1, 1)) is None            # PHARM placeholder
#     assert N.clean_dob(date(1970, 1, 1)) is None            # epoch default
#     assert N.clean_dob(date(1875, 5, 5)) is None
#     assert N.clean_dob(date(2030, 1, 1), today=date(2025, 1, 1)) is None   # born after the record
#     assert N.clean_dob(date(1980, 3, 26)) == date(1980, 3, 26)
#     assert N.clean_dob(None) is None


# @pytest.mark.parametrize("raw,expected", [
#     ("+91 72911 82805", "7291182805"),
#     ("74836-48293", "7483648293"),
#     ("(307) 520-1167", "3075201167"),
#     ("+13724964803", "3724964803"),
#     ("0000000000", None),                                   # CLINIC placeholder
#     ("12345", None),
#     (None, None),
# ])
# def test_clean_phone(raw, expected):
#     assert N.clean_phone(raw) == expected


# def test_clean_street_expands_abbreviations_and_drops_units():
#     a = N.clean_street("2359 Anne Motorway")
#     b = N.clean_street("2359 ANNE Mtwy.")
#     assert a is not None and a.startswith("2359 anne")
#     assert N.clean_street("1379 Rachel Spurs #27") == N.clean_street("1379 Rachel Spurs")
#     assert N.clean_street("UNKNOWN") is None                # HOSP placeholder


# def test_clean_postal_keeps_digits_only():
#     assert N.clean_postal("813 647") == "813647"
#     assert N.clean_postal("") is None


# def test_member_fragment_basics():
#     assert N.clean_member_fragment("") is None
#     assert N.clean_member_fragment(None) is None
#     assert N.clean_member_fragment("  MCD53497 ").lower() == "mcd53497"


# def test_clean_external_health_id():
#     assert N.clean_external_health_id("91-1234-5678-9012") == "91123456789012"
#     assert N.clean_external_health_id("91123456789012") == "91123456789012"
#     assert N.clean_external_health_id("00000000000000") is None
#     assert N.clean_external_health_id("12345") is None
#     assert N.clean_external_health_id(None) is None


# def test_nicknames_share_a_canonical_form():
#     assert canonical_given("mike") == canonical_given("michael")
#     assert canonical_given("bill") == canonical_given("william")
#     assert canonical_given("zzzqx") == "zzzqx"


# def test_normalise_input_splits_member_id_into_prefix_and_suffix():
#     r = N.normalise_input({"given_name": "Asha", "family_name": "Rao", "member_id": "ABCD12345678WXYZ"}, "API", "k1")
#     assert r.member_prefix and r.member_suffix
#     assert r.member_prefix.lower().startswith("abcd1234")
#     assert r.member_suffix.lower().endswith("5678wxyz")
#     assert r.source == "API" and r.source_record_key == "k1"


# # ---------------------------------------------------------------------------
# # T1: tests for the extended nickname and spelling-variant table
# # Each pair is (variant, canonical name); both must fold to the same form.
# # ---------------------------------------------------------------------------

# def _assert_same_person(pairs):
#     for variant, name in pairs:
#         assert canonical_given(variant) == canonical_given(name), f"{variant} should match {name}"


# def test_t1_english_men_short_forms():
#     _assert_same_person([
#         ("abe", "abraham"), ("alfie", "alfred"), ("bernie", "bernard"), ("dom", "dominic"),
#         ("ernie", "ernest"), ("herb", "herbert"), ("howie", "howard"), ("lou", "louis"),
#         ("norm", "norman"), ("ollie", "oliver"), ("rog", "roger"), ("seb", "sebastian"),
#         ("wes", "wesley"), ("cliff", "clifford"), ("reggie", "reginald"),
#     ])


# def test_t1_english_women_short_forms():
#     _assert_same_person([
#         ("lottie", "charlotte"), ("josie", "josephine"), ("penny", "penelope"), ("ellie", "eleanor"),
#         ("evie", "evelyn"), ("lily", "lillian"), ("tilly", "matilda"), ("val", "valerie"),
#         ("nessa", "vanessa"), ("cassie", "cassandra"), ("bridie", "bridget"),
#     ])


# def test_t1_muslim_name_spellings():
#     _assert_same_person([
#         ("ahmad", "ahmed"), ("hussein", "hussain"), ("hasan", "hassan"), ("ebrahim", "ibrahim"),
#         ("ismael", "ismail"), ("yousuf", "yusuf"), ("fathima", "fatima"), ("aisha", "ayesha"),
#         ("zaynab", "zainab"),
#     ])


# def test_t1_indian_men_spellings_first_batch():
#     _assert_same_person([
#         ("narayana", "narayan"), ("govinda", "govind"), ("hareesh", "harish"), ("mahender", "mahendra"),
#         ("surender", "surendra"), ("rajender", "rajendra"), ("virender", "virendra"), ("asok", "ashok"),
#         ("aneel", "anil"),
#     ])


# def test_t1_indian_men_spellings_second_batch():
#     _assert_same_person([
#         ("shrikant", "srikanth"), ("shrinath", "srinath"), ("shridhar", "sridhar"), ("sudakar", "sudhakar"),
#         ("prasadh", "prasad"), ("venu", "venugopal"), ("raghavender", "raghavendra"),
#         ("madhav", "madhavan"), ("ramchandra", "ramachandran"),
#     ])


# def test_t1_indian_men_spellings_third_batch():
#     _assert_same_person([
#         ("jagadish", "jagdish"), ("pradip", "pradeep"), ("dileep", "dilip"), ("sudarsan", "sudarshan"),
#         ("laxman", "lakshman"), ("vinoth", "vinod"), ("vinai", "vinay"), ("navin", "naveen"),
#         ("ganpati", "ganapathi"),
#     ])


# def test_t1_punjabi_and_sikh_name_spellings():
#     _assert_same_person([
#         ("gurprit", "gurpreet"), ("harprit", "harpreet"), ("gurdip", "gurdeep"),
#         ("balvinder", "balwinder"), ("kuldip", "kuldeep"),
#     ])


# def test_t1_indian_women_spellings_first_batch():
#     _assert_same_person([
#         ("sangita", "sangeeta"), ("gita", "geeta"), ("saritha", "sarita"), ("savitha", "savita"),
#         ("padmavati", "padmavathi"), ("saraswathi", "saraswati"), ("parvathi", "parvati"),
#         ("jyothi", "jyoti"),
#     ])


# def test_t1_indian_women_spellings_second_batch():
#     _assert_same_person([
#         ("shanthi", "shanti"), ("revati", "revathi"), ("bharati", "bharathi"), ("vidhya", "vidya"),
#         ("mamatha", "mamta"), ("tejasvini", "tejaswini"), ("chaithanya", "chaitanya"),
#         ("sandya", "sandhya"),
#     ])


# def test_t1_different_names_stay_different():
#     # Similar-looking names that are NOT the same person must not be merged.
#     assert canonical_given("anil") != canonical_given("anita")
#     assert canonical_given("sunil") != canonical_given("sunita")
#     assert canonical_given("rahul") != canonical_given("rajesh")
#     assert canonical_given("vinod") != canonical_given("vinay")


# def test_t1_stephanie_short_forms_not_lost():
#     # "stephanie" was listed twice, so the second entry silently replaced the first.
#     assert canonical_given("steph") == canonical_given("stephanie")
#     assert canonical_given("stefanie") == canonical_given("stephanie")


from datetime import date

import pytest

from linkage import normalize as N
from linkage.lexicon import canonical_given


@pytest.mark.parametrize("raw,expected", [
    ("  O'Brien ", "obrien"),
    ("Anne-Marie", "anne marie"),
    ("JOSÉ", "jose"),
    ("Dr. Smith", "smith"),
    ("", None),
    (None, None),
    ("unknown", None),
])
def test_clean_name(raw, expected):
    assert N.clean_name(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("M", "M"), ("male", "M"), ("Female", "F"), ("2", "F"), ("1", "M"), ("U", None), ("", None), (None, None),
])
def test_clean_sex(raw, expected):
    assert N.clean_sex(raw) == expected


def test_clean_dob_rejects_placeholders_and_impossible_dates():
    assert N.clean_dob(date(1900, 1, 1)) is None            # PHARM placeholder
    assert N.clean_dob(date(1970, 1, 1)) is None            # epoch default
    assert N.clean_dob(date(1875, 5, 5)) is None
    assert N.clean_dob(date(2030, 1, 1), today=date(2025, 1, 1)) is None   # born after the record
    assert N.clean_dob(date(1980, 3, 26)) == date(1980, 3, 26)
    assert N.clean_dob(None) is None


@pytest.mark.parametrize("raw,expected", [
    ("+91 72911 82805", "7291182805"),
    ("74836-48293", "7483648293"),
    ("(307) 520-1167", "3075201167"),
    ("+13724964803", "3724964803"),
    ("0000000000", None),                                   # CLINIC placeholder
    ("12345", None),
    (None, None),
])
def test_clean_phone(raw, expected):
    assert N.clean_phone(raw) == expected


def test_clean_street_expands_abbreviations_and_drops_units():
    a = N.clean_street("2359 Anne Motorway")
    b = N.clean_street("2359 ANNE Mtwy.")
    assert a is not None and a.startswith("2359 anne")
    assert b == "2359 anne mtwy"                            # an abbreviation not in the table is kept: lower-cased, dot dropped
    assert N.clean_street("1379 Rachel Spurs #27") == N.clean_street("1379 Rachel Spurs")
    assert N.clean_street("UNKNOWN") is None                # HOSP placeholder


def test_clean_postal_keeps_digits_only():
    assert N.clean_postal("813 647") == "813647"
    assert N.clean_postal("") is None


def test_member_fragment_basics():
    assert N.clean_member_fragment("") is None
    assert N.clean_member_fragment(None) is None
    assert N.clean_member_fragment("  MCD53497 ").lower() == "mcd53497"


def test_nicknames_share_a_canonical_form():
    assert canonical_given("mike") == canonical_given("michael")
    assert canonical_given("bill") == canonical_given("william")
    assert canonical_given("zzzqx") == "zzzqx"


def test_normalise_input_splits_member_id_into_prefix_and_suffix():
    r = N.normalise_input({"given_name": "Asha", "family_name": "Rao", "member_id": "ABCD12345678WXYZ"}, "API", "k1")
    assert r.member_prefix and r.member_suffix
    assert r.member_prefix.lower().startswith("abcd1234")
    assert r.member_suffix.lower().endswith("5678wxyz")
    assert r.source == "API" and r.source_record_key == "k1"


# ---------------------------------------------------------------------------
# T1: tests for the extended nickname and spelling-variant table
# Each pair is (variant, canonical name); both must fold to the same form.
# ---------------------------------------------------------------------------

def _assert_same_person(pairs):
    for variant, name in pairs:
        assert canonical_given(variant) == canonical_given(name), f"{variant} should match {name}"


def test_t1_english_men_short_forms():
    _assert_same_person([
        ("abe", "abraham"), ("alfie", "alfred"), ("bernie", "bernard"), ("dom", "dominic"),
        ("ernie", "ernest"), ("herb", "herbert"), ("howie", "howard"), ("lou", "louis"),
        ("norm", "norman"), ("ollie", "oliver"), ("rog", "roger"), ("seb", "sebastian"),
        ("wes", "wesley"), ("cliff", "clifford"), ("reggie", "reginald"),
    ])


def test_t1_english_women_short_forms():
    _assert_same_person([
        ("lottie", "charlotte"), ("josie", "josephine"), ("penny", "penelope"), ("ellie", "eleanor"),
        ("evie", "evelyn"), ("lily", "lillian"), ("tilly", "matilda"), ("val", "valerie"),
        ("nessa", "vanessa"), ("cassie", "cassandra"), ("bridie", "bridget"),
    ])


def test_t1_muslim_name_spellings():
    _assert_same_person([
        ("ahmad", "ahmed"), ("hussein", "hussain"), ("hasan", "hassan"), ("ebrahim", "ibrahim"),
        ("ismael", "ismail"), ("yousuf", "yusuf"), ("fathima", "fatima"), ("aisha", "ayesha"),
        ("zaynab", "zainab"),
    ])


def test_t1_indian_men_spellings_first_batch():
    _assert_same_person([
        ("narayana", "narayan"), ("govinda", "govind"), ("hareesh", "harish"), ("mahender", "mahendra"),
        ("surender", "surendra"), ("rajender", "rajendra"), ("virender", "virendra"), ("asok", "ashok"),
        ("aneel", "anil"),
    ])


def test_t1_indian_men_spellings_second_batch():
    _assert_same_person([
        ("shrikant", "srikanth"), ("shrinath", "srinath"), ("shridhar", "sridhar"), ("sudakar", "sudhakar"),
        ("prasadh", "prasad"), ("venu", "venugopal"), ("raghavender", "raghavendra"),
        ("madhav", "madhavan"), ("ramchandra", "ramachandran"),
    ])


def test_t1_indian_men_spellings_third_batch():
    _assert_same_person([
        ("jagadish", "jagdish"), ("pradip", "pradeep"), ("dileep", "dilip"), ("sudarsan", "sudarshan"),
        ("laxman", "lakshman"), ("vinoth", "vinod"), ("vinai", "vinay"), ("navin", "naveen"),
        ("ganpati", "ganapathi"),
    ])


def test_t1_punjabi_and_sikh_name_spellings():
    _assert_same_person([
        ("gurprit", "gurpreet"), ("harprit", "harpreet"), ("gurdip", "gurdeep"),
        ("balvinder", "balwinder"), ("kuldip", "kuldeep"),
    ])


def test_t1_indian_women_spellings_first_batch():
    _assert_same_person([
        ("sangita", "sangeeta"), ("gita", "geeta"), ("saritha", "sarita"), ("savitha", "savita"),
        ("padmavati", "padmavathi"), ("saraswathi", "saraswati"), ("parvathi", "parvati"),
        ("jyothi", "jyoti"),
    ])


def test_t1_indian_women_spellings_second_batch():
    _assert_same_person([
        ("shanthi", "shanti"), ("revati", "revathi"), ("bharati", "bharathi"), ("vidhya", "vidya"),
        ("mamatha", "mamta"), ("tejasvini", "tejaswini"), ("chaithanya", "chaitanya"),
        ("sandya", "sandhya"),
    ])


def test_t1_different_names_stay_different():
    # Similar-looking names that are NOT the same person must not be merged.
    assert canonical_given("anil") != canonical_given("anita")
    assert canonical_given("sunil") != canonical_given("sunita")
    assert canonical_given("rahul") != canonical_given("rajesh")
    assert canonical_given("vinod") != canonical_given("vinay")


def test_t1_stephanie_short_forms_not_lost():
    # "stephanie" was listed twice, so the second entry silently replaced the first.
    assert canonical_given("steph") == canonical_given("stephanie")
    assert canonical_given("stefanie") == canonical_given("stephanie")


# ---------------------------------------------------------------------------
# T8: normaliser edge cases
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("José García", "jose garcia"),                      # accents are folded to plain letters
    ("Zoë Müller", "zoe muller"),
    ("Smith-Jones", "smith jones"),                      # hyphen becomes a space
    ("Mary Ann O'Neil-Smith", "mary ann oneil smith"),   # apostrophe dropped, hyphen split
    ("Smt. Lakshmi", "lakshmi"),                         # Indian honorific with a full stop
    ("N/A", None),                                       # placeholder written with a slash
])
def test_t8_clean_name_edge_cases(raw, expected):
    assert N.clean_name(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("98765-43210 (home)", "9876543210"),                # text around the digits is ignored
    ("5555555555", None),                                # one digit repeated
    ("   ", None),                                       # only spaces
    ("919876543210", "9876543210"),                      # India country code without a plus sign
])
def test_t8_clean_phone_edge_cases(raw, expected):
    assert N.clean_phone(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("560 001", "560001"),                               # Indian PIN code with a space
    ("SW1A 1AA", None),                                  # letters left only 2 digits
])
def test_t8_clean_postal_edge_cases(raw, expected):
    assert N.clean_postal(raw) == expected


@pytest.mark.parametrize("dob,expected", [
    (date(1901, 1, 1), date(1901, 1, 1)),                # earliest allowed date
    (date(1900, 12, 31), None),                          # one day too early
    (date(2025, 6, 1), date(2025, 6, 1)),                # today is allowed
    (date(2025, 6, 2), None),                            # tomorrow is not
    (date(2025, 5, 31), date(2025, 5, 31)),              # yesterday is allowed
    (date(2000, 2, 29), date(2000, 2, 29)),              # leap day
])
def test_t8_clean_dob_boundaries(dob, expected):
    assert N.clean_dob(dob, today=date(2025, 6, 1)) == expected


def test_t8_dob_must_not_be_after_the_record_date():
    after = N.normalise({"key": "k1", "dob": date(2020, 1, 1), "record_date": date(2019, 1, 1)}, "CLINIC")
    same_day = N.normalise({"key": "k2", "dob": date(2019, 1, 1), "record_date": date(2019, 1, 1)}, "CLINIC")
    assert after.dob is None
    assert same_day.dob == date(2019, 1, 1)


# --- Gaps found by the T8 edge-case tests, fixed after measuring that none of them occurs in the 200,000 raw records ---
# (backend/experiments/preprocessing_audit.py): the normalised output of every record is unchanged except 111 city values.

def test_t8_non_decomposable_letters_are_folded_not_dropped():
    assert N.clean_name("Søren") == "soren"
    assert N.clean_name("Łukasz") == "lukasz"
    assert N.clean_name("Đorđe") == "dorde"
    assert N.clean_street("Hauptstraße 4") == "hauptstrasse 4"
    assert N.clean_name("Æsir") == "aesir"


@pytest.mark.parametrize("raw", ["555-123-4567 ext. 89", "555-123-4567 x89", "(555) 123-4567 ext 1234", "555.123.4567 #12",
                                 "555-123-4567 Extension 5"])
def test_t8_phone_extension_is_not_part_of_the_number(raw):
    assert N.clean_phone(raw) == "5551234567"


def test_t8_leading_zero_phone_and_masked_numbers():
    assert N.clean_phone("09876543210") == "9876543210"          # Indian trunk prefix
    assert N.clean_phone("+1 555 123 4567") == "5551234567"      # unchanged: US country code
    assert N.clean_phone("+91 98765 43210") == "9876543210"      # unchanged: Indian country code
    assert N.clean_phone("XXXXXX9604") is None                    # a masked number is still not a number
    assert N.clean_phone("01234567890") is None                   # the trunk 0 removed leaves a placeholder
    assert N.clean_phone("98765 4321") is None                    # nine digits: a digit was lost, so it is not a number


@pytest.mark.parametrize("a,b", [("D’Alia Road", "D'Alia Road"), ("St. Mary’s Lane", "St. Mary's Lane"), ("O‘Neil Street", "O'Neil Street")])
def test_curly_and_straight_apostrophes_clean_the_same_in_streets(a, b):
    assert N.clean_street(a) == N.clean_street(b) and " s " not in f" {N.clean_street(b)} "


@pytest.mark.parametrize("a,b", [("Hubli–Dharwad", "Hubli-Dharwad"), ("Hubli—Dharwad", "Hubli Dharwad"), ("St. John’s", "St. John's")])
def test_dash_and_apostrophe_variants_clean_the_same_in_cities(a, b):
    assert N.clean_city(a) == N.clean_city(b)
    assert N.clean_city("Hubli–Dharwad") == "hubli dharwad"


def test_name_apostrophes_still_disappear():
    assert N.clean_name("D’Alia") == N.clean_name("D'Alia") == "dalia"
    assert N.clean_name("Mary-Ann") == "mary ann"


def test_us_zip_plus_four_keeps_the_zip():
    assert N.clean_postal("07047-1234") == "07047"
    assert N.clean_postal("070471234") == "07047"
    assert N.clean_postal("07047") == "07047" and N.clean_postal("560001") == "560001"
    assert N.clean_postal("7047") is None                          # four digits: a digit was lost
    assert N.clean_postal("00000") is None


@pytest.mark.parametrize("fn,value", [(N.clean_name, "Søren Ørsted"), (N.clean_street, "12–14 St. Mary’s Rd #5"), (N.clean_city, "Hubli–Dharwad"),
                                      (N.clean_phone, "555-123-4567 ext. 89"), (N.clean_postal, "07047-1234")])
def test_cleaning_is_idempotent(fn, value):
    once = fn(value)
    assert once is not None and fn(once) == once
