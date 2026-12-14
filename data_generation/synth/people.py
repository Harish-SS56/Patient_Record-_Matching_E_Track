"""True people, households and life events (moves, new phones, marriage name changes).

Nothing here corrupts or formats anything: every value below is the ground truth for that
person. The noise engine and the four source formatters work from these objects.
"""
from __future__ import annotations

import itertools
import random
from dataclasses import dataclass
from datetime import date, timedelta

from faker import Faker
from faker.providers.person.en_IN import Provider as INNames
from faker.providers.person.en_US import Provider as USNames

from . import config as C
from .lexicon import PAYERS

UNIT_KINDS = ["Apt", "Unit", "Suite"]
LETTERS = "ABCDEFGH"


class Pool:
    """Weighted sampler with O(log n) draws."""

    def __init__(self, items, weights):
        self.items = list(items)
        self.cum = list(itertools.accumulate(weights))

    def pick(self, rng: random.Random):
        return rng.choices(self.items, cum_weights=self.cum, k=1)[0]


def _name_pool(source, rng: random.Random) -> Pool:
    """US lists carry real frequencies; for the others apply a Zipf skew over a seeded order."""
    if isinstance(source, dict):
        return Pool(source.keys(), source.values())
    items = list(source)
    rng.shuffle(items)
    return Pool(items, [1.0 / (rank + 5) ** C.NAME_ZIPF for rank in range(len(items))])


@dataclass
class LocalePools:
    male: Pool
    female: Pool
    family: Pool
    streets: list
    localities: Pool          # items are (city, state, zip)
    by_letter: dict           # (gender, first letter) -> names, for twins


def build_pools(rng: random.Random) -> dict:
    Faker.seed(C.SEED)
    pools = {}
    for loc, prov, fk in (("US", USNames, Faker("en_US")), ("IN", INNames, Faker("en_IN"))):
        male = _name_pool(prov.first_names_male, rng)
        female = _name_pool(prov.first_names_female, rng)
        family = _name_pool(prov.last_names, rng)
        streets = [fk.street_name() for _ in range(C.N_STREETS[loc])]
        locs = []
        for _ in range(C.N_LOCALITIES[loc]):
            state = fk.state_abbr() if loc == "US" else fk.state()
            locs.append((fk.city(), state, fk.postcode()))
        loc_pool = Pool(locs, [1.0 / (i + 3) ** C.LOCALITY_ZIPF for i in range(len(locs))])
        by_letter: dict = {}
        for g, pool in (("M", male), ("F", female)):
            for n in pool.items:
                by_letter.setdefault((g, n[0]), []).append(n)
        pools[loc] = LocalePools(male, female, family, streets, loc_pool, by_letter)
    return pools


@dataclass
class Person:
    entity_id: str
    household_id: str
    relation: str            # single, spouse, child, parent, sibling, twin, jr, sr
    lookalike: str           # '', family, sibling, twin, jr_sr
    locale: str
    gender: str              # M or F
    given: str
    middle: str
    family: str
    maiden: str              # family name used before name_change, else ''
    name_change: date | None
    dob: date
    phones: list             # [(valid_from, 10-digit national number)]
    addresses: list          # household timeline [(valid_from, address dict)]
    payer: str
    member_base: str
    member_suffix: str       # '' means uninsured
    sources: list
    n_records: int
    first_seen: date
    last_seen: date


def _rand_date(rng: random.Random, a: date, b: date) -> date:
    return a + timedelta(days=rng.randint(0, max(0, (b - a).days)))


def _dob_from_age(rng: random.Random, age: float) -> date:
    d = C.TODAY - timedelta(days=int(age * 365.25 + rng.uniform(0, 364)))
    return min(d, date(2026, 10, 15))


def _adult_age(rng: random.Random) -> float:
    lo, hi = rng.choices([(18, 34), (35, 49), (50, 64), (65, 90)], weights=[30, 25, 25, 20])[0]
    return rng.uniform(lo, hi)


class Builder:
    def __init__(self, rng: random.Random, pools: dict):
        self.rng = rng
        self.pools = pools
        self.n_entities = 0
        self.n_households = 0
        self._hh_types = list(C.HOUSEHOLD_TYPES)
        self._hh_w = list(C.HOUSEHOLD_TYPES.values())
        self._rec_n = list(C.RECORDS_PER_ENTITY)
        self._rec_w = list(C.RECORDS_PER_ENTITY.values())

    # ---- small generators -------------------------------------------------
    def _phone(self, locale: str) -> str:
        r = self.rng
        if locale == "US":
            return f"{r.randint(2, 9)}{r.randint(0, 9)}{r.randint(0, 9)}{r.randint(2, 9)}{r.randrange(10**6):06d}"
        return f"{r.choice('6789')}{r.randrange(10**9):09d}"

    def _address(self, locale: str, locality=None) -> dict:
        r, p = self.rng, self.pools[locale]
        city, state, zipc = locality or p.localities.pick(r)
        street = r.choice(p.streets)
        if locale == "US":
            number = int(r.random() ** 2 * 9990) + 10
            unit = ""
            if r.random() < 0.22:
                unit = f"{r.choice(UNIT_KINDS)} {r.randint(1, 40)}{r.choice(LETTERS) if r.random() < 0.3 else ''}"
            line1 = f"{number} {street}"
        else:
            n = r.randint(1, 240)
            house = r.choice([f"{n}", f"{n}/{r.randint(1, 30)}", f"Flat {n}{r.choice(LETTERS)}",
                              f"H.No {n}-{r.randint(1, 90)}"])
            unit = ""
            line1 = f"{house}, {street}"
        return {"line1": line1, "unit": unit, "city": city, "state": state, "zip": zipc,
                "locality": (city, state, zipc)}

    def _timeline(self, locale: str) -> list:
        r = self.rng
        n = r.choices(list(C.ADDRESS_COUNT), weights=list(C.ADDRESS_COUNT.values()))[0]
        first = self._address(locale)
        tl = [(C.WINDOW_START, first)]
        if n > 1:
            moves = sorted(_rand_date(r, C.WINDOW_START + timedelta(days=400),
                                      C.WINDOW_END - timedelta(days=120)) for _ in range(n - 1))
            prev = first
            for m in moves:
                loc = prev["locality"] if r.random() < C.P_MOVE_SAME_LOCALITY else None
                prev = self._address(locale, loc)
                tl.append((m, prev))
        return tl

    def _given(self, locale: str, gender: str, taken: set) -> str:
        pool = self.pools[locale].male if gender == "M" else self.pools[locale].female
        for _ in range(12):
            g = pool.pick(self.rng)
            if g not in taken:
                break
        taken.add(g)
        return g

    def _middle(self, locale: str, gender: str) -> str:
        if self.rng.random() >= C.P_MIDDLE_NAME[locale]:
            return ""
        pool = self.pools[locale].male if gender == "M" else self.pools[locale].female
        return pool.pick(self.rng)

    def _sources(self) -> list:
        r = self.rng
        k = r.choices(list(C.SOURCES_PER_ENTITY), weights=list(C.SOURCES_PER_ENTITY.values()))[0]
        names, weights = list(C.SOURCES), list(C.SOURCES.values())
        out = []
        for _ in range(k):
            i = r.choices(range(len(names)), weights=weights)[0]
            out.append(names.pop(i))
            weights.pop(i)
        return out

    def _seen(self, dob: date) -> tuple:
        r = self.rng
        start = _rand_date(r, C.WINDOW_START, C.WINDOW_END - timedelta(days=60))
        start = max(start, dob)
        end = min(start + timedelta(days=int(r.expovariate(1 / 1000)) + 30), C.WINDOW_END)
        return start, max(start, end)

    # ---- household assembly -----------------------------------------------
    def household(self) -> list:
        r = self.rng
        kind = r.choices(self._hh_types, weights=self._hh_w)[0]
        locale = "US" if r.random() < C.LOCALE_MIX["US"] else "IN"
        self.n_households += 1
        hid = f"H{self.n_households:07d}"
        pools = self.pools[locale]
        family = pools.family.pick(r)
        timeline = self._timeline(locale)
        taken: set = set()
        members = []   # dicts describing each person before Person objects are built

        def member(relation, gender, age=None, dob=None, family_name=family, given=None,
                   middle=None, maiden="", look="family"):
            dob = dob or _dob_from_age(r, age)
            g = given or self._given(locale, gender, taken)
            if given:
                taken.add(given)
            members.append(dict(relation=relation, gender=gender, dob=dob, given=g,
                                middle=self._middle(locale, gender) if middle is None else middle,
                                family=family_name, maiden=maiden, look=look))

        def adult_gender():
            return r.choice("MF")

        if kind == "single":
            member("single", adult_gender(), _adult_age(r), look="")
        elif kind in ("couple", "family", "single_parent"):
            a_age = _adult_age(r) if kind == "couple" else r.uniform(26, 55)
            a_gender = adult_gender()
            member("spouse" if kind != "single_parent" else "parent", a_gender, a_age)
            if kind != "single_parent":
                b_gender = ("F" if a_gender == "M" else "M") if r.random() < 0.9 else a_gender
                b_age = max(18.0, a_age + r.gauss(0, 3))
                b_family, maiden = pools.family.pick(r), ""
                if a_gender == "M" and b_gender == "F":
                    if r.random() < C.P_SHARE_SURNAME[locale]:
                        maiden, b_family = pools.family.pick(r), family
                elif r.random() < 0.5:
                    b_family = family
                member("spouse", b_gender, b_age, family_name=b_family, maiden=maiden)
            if kind != "couple":
                n_kids = r.choices([1, 2, 3], weights=[45, 40, 15])[0] if kind == "family" else r.choice([1, 2])
                for _ in range(n_kids):
                    member("child", r.choice("MF"), r.uniform(0, min(17, a_age - 20)))
        elif kind == "jr_sr":
            sr_age = r.uniform(45, 85)
            sr_gender = "M" if r.random() < 0.8 else "F"
            jr_age = max(18.0, sr_age - r.uniform(22, 40))
            sr_age = max(sr_age, jr_age + 22)
            given = self._given(locale, sr_gender, taken)
            middle = self._middle(locale, sr_gender)
            member("sr", sr_gender, sr_age, given=given, middle=middle, look="jr_sr")
            member("jr", sr_gender, jr_age, given=given, middle=middle, look="jr_sr")
        elif kind == "siblings":
            n = 2 if r.random() < 0.7 else 3
            base = r.uniform(18, 70)
            for _ in range(n):
                member("sibling", r.choice("MF"), base + r.uniform(0, 8), look="sibling")
        elif kind == "twins":
            with_parent = r.random() < C.TWIN_WITH_PARENT
            age = r.uniform(0, 17) if with_parent else r.uniform(18, 70)
            dob = _dob_from_age(r, age)
            g1 = r.choice("MF")
            g2 = g1 if r.random() < C.TWIN_SAME_GENDER else ("F" if g1 == "M" else "M")
            member("twin", g1, dob=dob, look="twin")
            given2 = None
            if r.random() < C.TWIN_SIMILAR_NAME:
                cands = [n for n in pools.by_letter.get((g2, members[0]["given"][0]), []) if n not in taken]
                given2 = r.choice(cands) if cands else None
            member("twin", g2, dob=dob, given=given2, look="twin")
            if with_parent:
                member("parent", r.choice("MF"), age + r.uniform(22, 40), look="family")

        # insurance policy shared across the household, one suffix per person
        insured_hh = r.random() < C.P_INSURED
        payer = r.choice(PAYERS[locale])
        base = f"{r.randrange(10**8):08d}"

        persons = []
        for i, m in enumerate(members, start=1):
            self.n_entities += 1
            has_policy = insured_hh and r.random() < 0.92
            first_seen, last_seen = self._seen(m["dob"])
            change = None
            if m["maiden"]:
                change = _rand_date(r, C.WINDOW_START + timedelta(days=200), C.WINDOW_END - timedelta(days=200))
            persons.append(Person(
                entity_id=f"E{self.n_entities:07d}", household_id=hid, relation=m["relation"],
                lookalike=m["look"], locale=locale, gender=m["gender"], given=m["given"],
                middle=m["middle"], family=m["family"], maiden=m["maiden"], name_change=change,
                dob=m["dob"], phones=[], addresses=timeline, payer=payer, member_base=base,
                member_suffix=f"{i:02d}" if has_policy else "", sources=self._sources(),
                n_records=r.choices(self._rec_n, weights=self._rec_w)[0],
                first_seen=first_seen, last_seen=last_seen))
        self._assign_phones(persons, locale)
        return persons

    def _assign_phones(self, persons: list, locale: str) -> None:
        """Adults first, then children, so a child can reuse a parent's number."""
        r = self.rng

        def is_child(p):
            return (C.TODAY - p.dob).days <= 18 * 365

        def own_phones():
            phones = [(C.WINDOW_START, self._phone(locale))]
            if r.random() < C.P_SECOND_PHONE:
                phones.append((_rand_date(r, C.WINDOW_START + timedelta(days=300),
                                          C.WINDOW_END - timedelta(days=100)), self._phone(locale)))
            return phones

        adults = [p for p in persons if not is_child(p)]
        for p in adults:
            if r.random() < C.P_NO_PHONE_ADULT:
                continue
            donor = next((a for a in adults if a is not p and a.phones), None)
            if donor and p.relation in ("spouse", "twin", "sibling") and r.random() < C.P_SPOUSE_SHARES_PHONE:
                p.phones = list(donor.phones)
            else:
                p.phones = own_phones()
        for p in persons:
            if not is_child(p):
                continue
            donor = next((a for a in adults if a.phones), None)
            if donor and r.random() < C.P_CHILD_USES_PARENT_PHONE:
                p.phones = list(donor.phones)
            elif r.random() >= 0.20:
                p.phones = own_phones()


def generate_people(rng: random.Random, pools: dict) -> list:
    """Create households until N_RECORDS records exist, then trim to exactly N_RECORDS."""
    b = Builder(rng, pools)
    people, total = [], 0
    while total < C.N_RECORDS:
        hh = b.household()
        people.extend(hh)
        total += sum(p.n_records for p in hh)
    excess = total - C.N_RECORDS
    while excess > 0:
        last = people[-1]
        take = min(excess, last.n_records)
        last.n_records -= take
        excess -= take
        if last.n_records == 0:
            people.pop()
    return people
