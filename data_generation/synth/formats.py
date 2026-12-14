"""The four source systems: different columns, name layouts, date formats, phone styles,
address granularity and partial insurance numbers.

Each formatter takes a (possibly noisy) record and returns (row dict, extra tags).
"""
from __future__ import annotations

from .lexicon import STREET_ABBR

FILES = {"HOSP": "hosp.csv", "CLINIC": "clinic.psv", "PHARM": "pharm.csv", "CLAIMS": "claims.csv"}
DELIM = {"HOSP": ",", "CLINIC": "|", "PHARM": ",", "CLAIMS": ","}
KEY_COL = {"HOSP": "mrn", "CLINIC": "reg_no", "PHARM": "rx_id", "CLAIMS": "claim_pt_id"}
COLUMNS = {
    "HOSP": ["mrn", "last_name", "first_name", "middle_name", "dob", "sex", "phone", "addr_line1",
             "addr_line2", "city", "state", "postal_code", "member_id", "visit_date"],
    "CLINIC": ["reg_no", "patient_name", "birth_date", "gender", "contact_no", "address",
               "insurance_no", "reg_date"],
    "PHARM": ["rx_id", "name", "dob", "sex", "mobile", "street", "city", "state", "zip", "plan_id",
              "fill_date"],
    "CLAIMS": ["claim_pt_id", "patient_last", "patient_first", "dob", "gender_code", "phone", "state",
               "zip", "member_number", "service_date"],
}


def _abbr(text: str) -> str:
    return " ".join(STREET_ABBR.get(w, w) for w in text.split(" "))


def _phone(style: str, locale: str, d: str | None) -> str:
    if not d:
        return ""
    if style == "raw" or len(d) != 10:
        return d
    if style == "hosp":
        return f"({d[:3]}) {d[3:6]}-{d[6:]}" if locale == "US" else f"+91 {d[:5]} {d[5:]}"
    if style == "clinic":
        return f"{d[:3]}-{d[3:6]}-{d[6:]}" if locale == "US" else f"{d[:5]}-{d[5:]}"
    return ("+1" if locale == "US" else "+91") + d      # pharmacy


def _iso(d):
    return d.isoformat() if d else ""


def _mdy(d):
    return d.strftime("%m/%d/%Y") if d else ""


def _dmy(d):
    return d.strftime("%d/%m/%Y") if d else ""


def _ymd(d):
    return d.strftime("%Y%m%d") if d else ""


def hosp(rec: dict) -> tuple:
    a = rec["addr"] or {"line1": "", "unit": "", "city": "", "state": "", "zip": ""}
    m = rec["member"]
    return {
        "last_name": rec["family"], "first_name": rec["given"], "middle_name": rec["middle"],
        "dob": _iso(rec["dob"]), "sex": rec["gender"] or "U",
        "phone": _phone("hosp", rec["locale"], rec["phone"]),
        "addr_line1": a["line1"], "addr_line2": a["unit"], "city": a["city"], "state": a["state"],
        "postal_code": a["zip"], "member_id": m[-8:] if m else "", "visit_date": _iso(rec["record_date"]),
    }, []


def clinic(rec: dict) -> tuple:
    name = f"{rec['family'].upper()}, {rec['given'].upper()}"
    if rec["middle"]:
        name += f" {rec['middle'][0].upper()}"
    a = rec["addr"]
    addr = ""
    if a:
        parts = [_abbr(a["line1"]) + (f" {a['unit']}" if a["unit"] else ""), a["city"],
                 f"{a['state']} {a['zip']}".strip()]
        addr = ", ".join(p for p in parts if p).upper()
    m = rec["member"]
    return {
        "patient_name": name, "birth_date": _mdy(rec["dob"]),
        "gender": {"M": "Male", "F": "Female"}.get(rec["gender"], ""),
        "contact_no": _phone("clinic", rec["locale"], rec["phone"]), "address": addr,
        "insurance_no": ("XXXXXX" + m[-4:]) if m else "", "reg_date": _mdy(rec["record_date"]),
    }, []


def pharm(rec: dict) -> tuple:
    a = rec["addr"] or {"line1": "", "unit": "", "city": "", "state": "", "zip": ""}
    street = a["line1"] + (f" #{a['unit'].split(' ', 1)[-1]}" if a["unit"] else "")
    m = rec["member"]
    return {
        "name": f"{rec['given']} {rec['family']}", "dob": _dmy(rec["dob"]), "sex": rec["gender"] or "",
        "mobile": _phone("pharm", rec["locale"], rec["phone"]), "street": street, "city": a["city"],
        "state": a["state"], "zip": a["zip"], "plan_id": m[:6] if m else "",
        "fill_date": _iso(rec["record_date"]),
    }, []


def claims(rec: dict) -> tuple:
    last, first = rec["family"].upper(), rec["given"].upper()
    extra = []
    if len(last) > 14 or len(first) > 10:
        extra.append("truncated")
    a = rec["addr"]
    m = rec["member"]
    return {
        "patient_last": last[:14], "patient_first": first[:10], "dob": _ymd(rec["dob"]),
        "gender_code": {"M": "1", "F": "2"}.get(rec["gender"], "0"),
        "phone": _phone("raw", rec["locale"], rec["phone"]),
        "state": a["state"] if a else "", "zip": a["zip"] if a else "",
        "member_number": m[:8] if m else "", "service_date": _ymd(rec["record_date"]),
    }, extra


FORMATTERS = {"HOSP": hosp, "CLINIC": clinic, "PHARM": pharm, "CLAIMS": claims}
