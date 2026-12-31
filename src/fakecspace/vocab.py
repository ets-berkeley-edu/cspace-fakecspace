"""Sample authority terms and languages, and a small stand-in for CollectionSpace's date parser (the BMU's lookups)."""
from __future__ import annotations

import calendar
import re
import uuid
from typing import Any

from .store import Store

PEOPLE = ["Madeleine W. Fang", "Leslie Freund", "Natasha Johnson", "Michael T. Black", "Linda Waterfield",
          "Zachary Williams"]
ORGS = ["Phoebe A. Hearst Museum of Anthropology", "University of California at Berkeley Regents"]
# A few terms of the languages vocabulary (the real one is much longer).
LANGUAGES = {"eng": "English", "spa": "Spanish", "fre": "French", "ger": "German", "chi": "Chinese", "jpn": "Japanese",
             "haw": "Hawaiian", "nav": "Navajo"}
# A few places of PAHMA's place authority (vocabulary "place"), each with its broader place, as PAHMA links them with
# hasBroader relations. PAHMA's public portal ETL reads an object's first field collection place and its broader places
# (the place hierarchy) to tell objects from US sites.
PLACES: dict[str, str | None] = {
    "The Americas": None,
    "North America": "The Americas",
    "United States": "North America",
    "California": "United States",
    "Alameda County, California": "California",
    "South America": "The Americas",
    "Peru": "South America",
    "Cusco, Peru": "Peru",
}
# Short identifiers the BMU's tests and examples have always used; other terms get one made from the name.
SHORT_IDS = {"Leslie Freund": "7475"}


def domain(store: Store) -> str:
    """The museum's CollectionSpace domain, as refNames carry it."""
    return f"{store.museum}.cspace.berkeley.edu"


def short(name: str) -> str:
    return SHORT_IDS.get(name) or re.sub(r"[^A-Za-z0-9]", "", name) + "1400000000000"


def shown(store: Store, name: str) -> str:
    """A term's display name now (a renamed term keeps its short identifier)."""
    return store.term_renames.get(short(name), name)


def ref(store: Store, service: str, vocab: str, name: str) -> str:
    return f"urn:cspace:{domain(store)}:{service}:name({vocab}):item:name({short(name)})'{shown(store, name)}'"


AUTHORITIES = ("personauthorities", "orgauthorities", "placeauthorities")


def term_names(service: str) -> list[str]:
    return {"personauthorities": PEOPLE, "orgauthorities": ORGS, "placeauthorities": list(PLACES)}[service]


# How each museum's CollectionSpace searches authority terms by name (pt), from its tenant bindings: whether a search
# matches only the start of a name (ptStartingWildcard is false), and the most terms it returns
# (maxListItemsReturnedLimitOnJdbcQueries; 100 unless the museum sets its own).
START_ONLY = frozenset({"botgarden", "pahma", "ucjeps"})
SEARCH_LIMIT = 100
SEARCH_LIMITS = {"botgarden": 425}


def _name_pattern(museum: str, text: str) -> re.Pattern[str]:
    """What a term search's text matches, by the rules of CollectionSpace's NuxeoRepositoryClientImpl.getFilteredJDBC:
    it makes an SQL ILIKE pattern, in which % is any text and _ any one character."""
    if museum in START_ONLY:
        if text.startswith("*"):
            text = "%" + text[1:]
    else:  # matches anywhere, unless the text starts with the anchor
        text = text[1:] if text.startswith("^") else "%" + text
    if len(text) > 2:  # in one or two characters, * is an ordinary character
        text = text[0] + text[1:].replace("*", "%")
    text = text[:-1] if len(text) > 1 and text.endswith("^") else text + "%"
    parts = re.findall(r"\\.|.", text, re.DOTALL)  # a backslash makes the next character an ordinary one
    regex = "".join({"%": ".*", "_": "."}.get(p) or re.escape(p[-1]) for p in parts)
    return re.compile(regex, re.IGNORECASE | re.DOTALL)


def search_names(store: Store, names: list[str], text: str) -> list[str]:
    """The terms a search by name returns: at most the museum's limit, then in order of display name."""
    pattern = _name_pattern(store.museum, text)
    found = [n for n in names if pattern.fullmatch(shown(store, n))]
    return sorted(found[:SEARCH_LIMITS.get(store.museum, SEARCH_LIMIT)], key=lambda n: shown(store, n).lower())


def term_csid(name: str) -> str:
    """A term's CSID (the same in every museum and after a reset)."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, name))


def vocabulary_csid(service: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, service))


def term_uri(service: str, name: str) -> str:
    """A term's uri, as CollectionSpace gives it in collectionspace_core and in relation lists."""
    return f"/{service}/{vocabulary_csid(service)}/items/{term_csid(name)}"


def place_by_csid(csid: str | None) -> str | None:
    return next((n for n in PLACES if term_csid(n) == csid), None)


def language_name(store: Store, code: str) -> str:
    return store.language_renames.get(code, LANGUAGES[code])


def language_ref(store: Store, code: str) -> str:
    return f"urn:cspace:{domain(store)}:vocabularies:name(languages):item:name({code})'{language_name(store, code)}'"


_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december"]
Day = tuple[int, int, int]


def parse_date(store: Store, text: str) -> dict[str, Any] | None:
    """A small stand-in for CollectionSpace's date parser (it understands far more): the structured date, or None."""
    t, certainty = text.strip(), ""
    if m := re.match(r"^(?:circa|ca\.?|c\.)\s*(.+)$", t, re.I):
        certainty, t = "approximate", m.group(1)

    def day(y: int, mo: int, d: int) -> Day | None:
        return (y, mo, d) if 1 <= mo <= 12 and 1 <= d <= calendar.monthrange(y, mo)[1] else None

    early: Day | None = None
    late: Day | None = None
    if m := re.match(r"^(\d{4})-(\d{2})-(\d{2})$", t):
        early = late = day(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    elif m := re.match(r"^(\d{4})-(\d{2})$", t):
        y, mo = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12:
            early, late = (y, mo, 1), (y, mo, calendar.monthrange(y, mo)[1])
    elif m := re.match(r"^(\d{4})$", t):
        y = int(m.group(1))
        early, late = (y, 1, 1), (y, 12, 31)
    elif m := re.match(r"^(\d{3}0)s$", t):
        y = int(m.group(1))
        early, late = (y, 1, 1), (y + 9, 12, 31)
    elif (m := re.match(r"^(\d{4})\s*(?:-|–|to)\s*(\d{4})$", t, re.I)) and int(m.group(2)) >= int(m.group(1)):
        early, late = (int(m.group(1)), 1, 1), (int(m.group(2)), 12, 31)
    elif (m := re.match(r"^([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})$", t)) and m.group(1).lower() in _MONTHS:
        early = late = day(int(m.group(3)), _MONTHS.index(m.group(1).lower()) + 1, int(m.group(2)))
    if not early or not late:
        return None
    era = f"urn:cspace:{domain(store)}:vocabularies:name(dateera):item:name(ce)'CE'"
    group: dict[str, Any] = {
        "dateDisplayDate": text, "dateEarliestSingleYear": early[0], "dateEarliestSingleMonth": early[1],
        "dateEarliestSingleDay": early[2], "dateEarliestSingleEra": era, "dateLatestYear": late[0],
        "dateLatestMonth": late[1], "dateLatestDay": late[2], "dateLatestEra": era,
        "dateEarliestScalarValue": f"{early[0]:04d}-{early[1]:02d}-{early[2]:02d}T00:00:00.000Z",
        "dateLatestScalarValue": f"{late[0]:04d}-{late[1]:02d}-{late[2]:02d}T00:00:00.000Z",
        "scalarValuesComputed": "true"}
    if certainty:
        group["dateEarliestSingleCertainty"] = group["dateLatestCertainty"] = certainty
    return group
