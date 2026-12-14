"""Noise engine: corrupts one record's field values and returns tags naming what it did.

The tags go to the truth file only (for error analysis); they never appear in the source files.
"""
from __future__ import annotations

import random
import re
from datetime import date

from . import config as C
from .lexicon import KEY_NEIGHBOURS, NICKNAMES_IN, NICKNAMES_US, PHONETIC_IN, PHONETIC_US

NICK = {"US": NICKNAMES_US, "IN": NICKNAMES_IN}
PHON = {"US": PHONETIC_US, "IN": PHONETIC_IN}


def _safe_date(y: int, m: int, d: int) -> date | None:
    if not 1900 <= y <= 2026:
        return None
    for dd in (d, 28):
        try:
            return date(y, m, dd)
        except ValueError:
            continue
    return None


class Noise:
    def __init__(self, rng: random.Random):
        self.rng = rng
        self._base = {}
        self.scale = 1.0
        for src in C.SOURCES:
            for loc in C.LOCALE_MULT:
                for k, base in C.NOISE_BASE.items():
                    v = base * C.SOURCE_MULT[src].get(k, 1.0) * C.LOCALE_MULT[loc].get(k, 1.0)
                    self._base[(k, src, loc)] = v

    def _r(self, kind: str, src: str, loc: str) -> float:
        return min(self._base[(kind, src, loc)] * self.scale, 0.95)

    # ---- string operators -------------------------------------------------
    def typo(self, s: str) -> str:
        r = self.rng
        if len(s) < 3:
            return s
        for _ in range(4):
            i = r.randrange(len(s))
            op = r.choice(("sub", "del", "ins", "swap"))
            c = s[i]
            if op == "sub" and c.lower() in KEY_NEIGHBOURS:
                n = r.choice(KEY_NEIGHBOURS[c.lower()])
                new = s[:i] + (n.upper() if c.isupper() else n) + s[i + 1:]
            elif op == "del" and len(s) > 3:
                new = s[:i] + s[i + 1:]
            elif op == "ins" and c.isalpha():
                new = s[:i] + c.lower() + s[i:]
            elif op == "swap" and i + 1 < len(s) and s[i] != s[i + 1]:
                new = s[:i] + s[i + 1] + s[i] + s[i + 2:]
            else:
                continue
            if new != s:
                return new
        return s

    def phonetic(self, name: str, loc: str) -> str | None:
        low = name.lower()
        options = [(p, rep) for p, rep in PHON[loc] if re.search(p, low)]
        if not options:
            return None
        pat, rep = self.rng.choice(options)
        new = re.sub(pat, rep, low, count=1)
        if new == low:
            return None
        return new[0].upper() + new[1:]

    def digit_typo(self, digits: str) -> str:
        r = self.rng
        i = r.randrange(len(digits))
        op = r.choice(("sub", "swap", "drop"))
        if op == "sub":
            return digits[:i] + r.choice("0123456789".replace(digits[i], "")) + digits[i + 1:]
        if op == "swap" and i + 1 < len(digits) and digits[i] != digits[i + 1]:
            return digits[:i] + digits[i + 1] + digits[i] + digits[i + 2:]
        return digits[:i] + digits[i + 1:]

    # ---- field groups -----------------------------------------------------
    def _given(self, rec, src, tags):
        r, loc = self.rng, rec["locale"]
        g = rec["given"]
        opts = NICK[loc].get(g)
        if opts and r.random() < self._r("nickname", src, loc):
            rec["given"] = r.choice(opts)
            tags.append("nickname")
            return
        u, acc = r.random(), 0.0
        for kind in ("initial_given", "short_form", "given_phonetic", "given_typo"):
            acc += self._r(kind, src, loc)
            if u < acc:
                if kind == "initial_given":
                    new = g[0]
                elif kind == "short_form":
                    new = g[: r.choice((4, 5))] if len(g) >= 8 else None
                elif kind == "given_phonetic":
                    new = self.phonetic(g, loc)
                else:
                    new = self.typo(g)
                if new and new != g:
                    rec["given"] = new
                    tags.append(kind)
                return

    def _family(self, rec, src, tags):
        r, loc = self.rng, rec["locale"]
        f = rec["family"]
        u, acc = r.random(), 0.0
        for kind in ("family_phonetic", "family_typo"):
            acc += self._r(kind, src, loc)
            if u < acc:
                new = self.phonetic(f, loc) if kind == "family_phonetic" else self.typo(f)
                if new and new != f:
                    rec["family"] = new
                    tags.append(kind)
                break
        f = rec["family"]
        if any(ch in f for ch in " -'") and r.random() < self._r("punct", src, loc):
            new = re.sub(r"[ \-']", r.choice(("", " ", "-")), f, count=1)
            if new != f:
                rec["family"] = new
                tags.append("punct")

    def _dob(self, rec, src, tags):
        r, loc = self.rng, rec["locale"]
        d = rec["dob"]
        if d is None:
            return
        if r.random() < self._r("dob_missing", src, loc):
            rec["dob"] = None
            tags.append("dob_missing")
            return
        u, acc = r.random(), 0.0
        acc += self._r("dob_swap_dm", src, loc)
        if u < acc:
            if d.day <= 12 and d.day != d.month:
                rec["dob"] = date(d.year, d.day, d.month)
                tags.append("dob_swap_dm")
            return
        acc += self._r("dob_year", src, loc)
        if u < acc:
            y = d.year
            op = r.random()
            if op < 0.5:
                y += r.choice((-1, 1))
            elif op < 0.8:
                s = str(y)
                y = int(s[:2] + s[3] + s[2]) if s[2] != s[3] else y + 1
            else:
                y += r.choice((-10, 10))
            new = _safe_date(y, d.month, d.day)
            if new and new != d:
                rec["dob"] = new
                tags.append("dob_year")
            return
        acc += self._r("dob_day", src, loc)
        if u < acc:
            if r.random() < 0.6 or d.day < 10:
                new = _safe_date(d.year, d.month, max(1, min(28, d.day + r.choice((-1, 1)))))
            else:
                s = f"{d.day:02d}"
                new = _safe_date(d.year, d.month, int(s[1] + s[0]) if int(s[1] + s[0]) <= 28 else d.day - 1)
            if new and new != d:
                rec["dob"] = new
                tags.append("dob_day")

    def _contact(self, rec, src, tags):
        r, loc = self.rng, rec["locale"]
        if rec["gender"] and r.random() < self._r("gender_missing", src, loc):
            rec["gender"] = None
            tags.append("gender_missing")
        if rec["phone"]:
            if r.random() < self._r("phone_missing", src, loc):
                rec["phone"] = None
                tags.append("phone_missing")
            elif r.random() < self._r("phone_typo", src, loc):
                rec["phone"] = self.digit_typo(rec["phone"])
                tags.append("phone_typo")
        a = rec["addr"]
        if a:
            if r.random() < self._r("addr_missing", src, loc):
                rec["addr"] = None
                tags.append("addr_missing")
            elif r.random() < self._r("addr_typo", src, loc):
                a = dict(a)
                which = r.random()
                if which < 0.6:
                    words = a["line1"].split(" ")
                    idx = [i for i, w in enumerate(words) if w.isalpha() and len(w) >= 4]
                    if idx:
                        i = r.choice(idx)
                        words[i] = self.typo(words[i])
                        a["line1"] = " ".join(words)
                elif which < 0.8:
                    a["city"] = self.typo(a["city"])
                else:
                    a["zip"] = self.digit_typo(a["zip"])
                rec["addr"] = a
                tags.append("addr_typo")
        if rec["member"]:
            if r.random() < self._r("member_missing", src, loc):
                rec["member"] = None
                tags.append("member_missing")
            elif r.random() < self._r("member_typo", src, loc):
                m = rec["member"]
                rec["member"] = m[:3] + self.digit_typo(m[3:])
                tags.append("member_typo")

    # ---- entry point ------------------------------------------------------
    def corrupt(self, rec: dict, src: str) -> list:
        r, loc = self.rng, rec["locale"]
        tags: list = []
        self.scale = C.SLOPPY_MULT if r.random() < C.SLOPPY_SHARE else C.CAREFUL_MULT
        self._given(rec, src, tags)
        self._family(rec, src, tags)
        if len(rec["given"]) > 1 and r.random() < self._r("swapped_names", src, loc):
            rec["given"], rec["family"] = rec["family"], rec["given"]
            tags.append("swapped_names")
        if rec["middle"] and r.random() < 0.30:
            rec["middle"] = ""
        self._dob(rec, src, tags)
        self._contact(rec, src, tags)
        # each system writes its own kind of placeholder for "unknown"
        if r.random() < self._r("placeholder", src, loc):
            if src == "PHARM":
                rec["dob"] = C.PLACEHOLDER_DOB
            elif src == "CLINIC":
                rec["phone"] = C.PLACEHOLDER_PHONE
            elif src == "HOSP":
                rec["addr"] = {"line1": "UNKNOWN", "unit": "", "city": "", "state": "", "zip": ""}
            tags.append("placeholder")
        return tags
