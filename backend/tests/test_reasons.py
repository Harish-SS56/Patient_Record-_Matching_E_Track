from linkage import reasons


def _vals(**kw):
    nan = float("nan")
    base = {"dob_eq": nan, "dob_swapped": nan, "dob_year_eq": nan, "dob_lev": nan, "middle_state": nan, "names_swap_sim": 0.2,
            "phone_eq": nan, "phone_lev": nan, "postal_eq": nan, "house_number_eq": nan, "street_sim": nan, "city_eq": nan}
    base.update(kw)
    return base


def test_missing_values_are_neutral_not_evidence():
    assert reasons.is_neutral(reasons._topic_text("date of birth", _vals()))
    assert reasons.is_neutral(reasons._topic_text("phone", _vals()))
    assert reasons.is_neutral(reasons._topic_text("address", _vals()))
    assert not reasons.is_neutral(reasons._topic_text("date of birth", _vals(dob_eq=1.0)))


def test_agreement_and_disagreement_are_phrased_as_such():
    assert reasons._topic_text("date of birth", _vals(dob_eq=1.0)) == "same date of birth"
    assert "different" in reasons._topic_text("phone", _vals(phone_eq=0.0, phone_lev=5.0))


def test_uninformative_name_order_topic_is_left_out():
    assert reasons._topic_text("name order / middle initial", _vals()) is None
