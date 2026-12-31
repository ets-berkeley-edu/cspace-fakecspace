"""Searching authority terms by name (pt), as each museum's CollectionSpace does."""
from __future__ import annotations

import re

import pytest

from fakecspace import vocab

from .conftest import ADMIN, museum


def search(name: str, service: str = "personauthorities", **params: str) -> tuple[list[str], int]:
    """The names found at a museum, and the list's totalItems."""
    vocabulary = {"personauthorities": "person", "orgauthorities": "organization", "placeauthorities": "place"}[service]
    r = museum(name).get(f"/cspace-services/{service}/urn:cspace:name({vocabulary})/items", params=params, auth=ADMIN)
    assert r.status_code == 200, r.text
    total = re.search(r"<totalItems>(\d+)</totalItems>", r.text)
    assert total
    return re.findall(r"<termDisplayName>(.*?)</termDisplayName>", r.text), int(total.group(1))


@pytest.mark.parametrize("name", ["pahma", "ucjeps", "botgarden"])
def test_a_search_matches_the_start_of_a_name_unless_it_starts_with_a_wildcard(name: str) -> None:
    assert search(name, pt="LESLIE") == (["Leslie Freund"], 1)
    assert search(name, pt="freund") == ([], 0)
    assert search(name, pt="*freund") == (["Leslie Freund"], 1)
    assert search(name, pt="^leslie") == ([], 0)  # the anchor means nothing at the start here
    assert search(name, "orgauthorities", pt="hearst") == ([], 0)
    assert search(name, "orgauthorities", pt="*hearst")[1] == 1
    assert search(name, "placeauthorities", pt="*peru") == (["Cusco, Peru", "Peru"], 2)


@pytest.mark.parametrize("name", ["bampfa", "cinefiles"])
def test_other_museums_match_anywhere_unless_the_search_is_anchored(name: str) -> None:
    assert search(name, pt="freund") == search(name, pt="*freund") == (["Leslie Freund"], 1)
    assert search(name, pt="^freund") == ([], 0)
    assert search(name, pt="^leslie") == (["Leslie Freund"], 1)


def test_wildcards_and_the_anchor_inside_a_search() -> None:
    assert search("pahma", pt="les*eund") == (["Leslie Freund"], 1)
    assert search("pahma", pt="leslie^") == ([], 0)
    assert search("pahma", pt="*freund^") == (["Leslie Freund"], 1)
    assert search("pahma", pt="l*") == ([], 0)  # an ordinary character in so short a search
    assert search("pahma", pt="*l")[1] == 5  # but not at the start
    assert search("pahma", pt="madeleine w.") == (["Madeleine W. Fang"], 1)  # no other punctuation is special
    assert search("pahma", pt="leslie(") == ([], 0)


@pytest.mark.parametrize(("name", "limit"), [("pahma", 100), ("ucjeps", 100), ("bampfa", 100), ("cinefiles", 100),
                                             ("botgarden", 425)])
def test_a_search_ignores_the_page_size_and_gives_what_it_returned_as_the_total(
        name: str, limit: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vocab, "PEOPLE", [f"John {n:03}" for n in range(limit + 1)])
    for size in ("5", "0", "1000"):
        names, total = search(name, pt="john", pgSz=size)
        assert len(names) == total == limit
    monkeypatch.setattr(vocab, "PEOPLE", ["John B", "john a"])
    assert search(name, pt="john", pgSz="1") == (["john a", "John B"], 2)


def test_a_list_without_a_search_is_still_paged() -> None:
    everyone = len(vocab.PEOPLE)
    assert search("pahma", pgSz="2") == (vocab.PEOPLE[:2], everyone)
    assert search("pahma", pt=" ", pgSz="2") == (vocab.PEOPLE[:2], everyone)
    assert search("pahma", pt="", pgSz="0") == (vocab.PEOPLE, everyone)


def test_a_search_uses_the_name_shown_now_and_leaves_out_deleted_terms() -> None:
    pahma = museum("pahma")
    pahma.post("/_fake/rename-term", params={"name": "Leslie Freund", "to": "Freund, Leslie"})
    assert search("pahma", pt="freund") == (["Freund, Leslie"], 1)
    pahma.post("/_fake/delete-term", params={"name": "Leslie Freund"})
    assert search("pahma", pt="freund") == ([], 0)
