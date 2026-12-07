"""find_location: Facebook Marketplace's location code for a place, without a browser."""

from __future__ import annotations

import json
from typing import Any, Dict, List
from urllib.parse import parse_qs

import pytest

from aimm_facebook import FacebookMarketplace
from aimm_facebook import marketplace as facebook
from aimm_facebook.location import (
    FacebookLocations,
    LocationLookupError,
    Place,
    expand_state,
)

# the answers Facebook gave on 2026-10-10 (shortened)
PLACES = {
    # a name alone: Los Angeles, Texas is not among Facebook's ten
    "Los Angeles": [
        (
            "Los Angeles",
            "Los Ángeles, Coahuila de Zaragoza, Mexico · 433 people checked in here",
            25.5,
            -103.4,
        ),
        ("Los Angeles, California", "City", 34.05, -118.24),
        ("Los Ángeles, Chile", "City", -37.47, -72.35),
    ],
    "Los Angeles, Texas": [
        ("Los Angeles Subdivision, Texas", "City", 27.0, -97.9),
        ("Los Angeles, La Salle County, Texas", "City", 28.4, -99.0),
    ],
    "92101": [
        ("San Diego, CA 92101", "San Diego, CA · 116 people checked in here", 32.72, -117.17)
    ],
}


CODES = {
    (25.5, -103.4): "torreon",
    (34.05, -118.24): "la",
    (-37.47, -72.35): "112677128908746",
    (27.0, -97.9): "113623475314526",
    (28.4, -99.0): "487995858630733",
    (32.72, -117.17): "sandiego",
}


# the anonymous token as Facebook's logged-out page embeds it (a made-up value)
FAKE_TOKEN_PAGE = '"LSD",[],{"token":"tok123"}'


class _Response:
    def __init__(self, text: str, status_code: int = 200) -> None:
        self.text, self.status_code = text, status_code


class FakeFacebook:
    """A requests.Session that answers like Facebook's page and GraphQL endpoint."""

    def __init__(self, token_page: str | None = None, broken: bool = False) -> None:
        self.token_page = FAKE_TOKEN_PAGE if token_page is None else token_page
        self.broken = broken
        self.posts: List[Dict[str, Any]] = []

    def get(self, url: str, **kwargs: Any) -> _Response:
        return _Response(self.token_page)

    def post(self, url: str, data: Dict[str, str], **kwargs: Any) -> _Response:
        self.posts.append(data)
        if self.broken:
            return _Response(
                'for (;;);{"error":1357054,"errorSummary":"Your Request Couldn\'t be Processed"}'
            )
        variables = json.loads(data["variables"])
        if data["fb_api_req_friendly_name"] == "MarketplaceSearchAddressDataSourceQuery":
            query = variables["params"]["query"]
            edges = [
                {
                    "node": {
                        "single_line_address": name,
                        "subtitle": detail,
                        "location": {"latitude": lat, "longitude": lon},
                    }
                }
                for name, detail, lat, lon in PLACES.get(query, [])
            ]
            body: Dict[str, Any] = {
                "data": {"city_street_search": {"street_results": {"edges": edges}}}
            }
        else:
            point = variables["buy_location"]
            code = CODES[(point["latitude"], point["longitude"])]
            body = {
                "data": {
                    "viewer": {
                        "marketplace_feed_stories": {
                            "buy_location": {"marketplace_vanity_id": code, "id": "1"}
                        }
                    }
                }
            }
        return _Response(json.dumps(body))


@pytest.mark.parametrize(
    "typed, sent",
    [
        ("Houston, TX", "Houston, Texas"),
        ("Katy TX", "Katy, Texas"),
        ("Los Angeles, tx.", "Los Angeles, Texas"),
        ("San Diego, CA", "San Diego, California"),
        ("Paris", "Paris"),
        ("92101", "92101"),
        ("Berlin, DE", "Berlin, Delaware"),  # a US abbreviation wins; Facebook still lists matches
    ],
)
def test_us_state_abbreviations_are_spelled_out(typed: str, sent: str) -> None:
    """Facebook matches the start of words, so "TX" alone does not find Texas."""
    assert expand_state(typed) == sent


def test_places_and_their_codes() -> None:
    fake = FakeFacebook()
    found = FacebookLocations(fake).find("Los Angeles, TX")  # type: ignore[arg-type]
    assert [(p.name, p.code) for p in found] == [
        ("Los Angeles Subdivision, Texas", "113623475314526"),
        ("Los Angeles, La Salle County, Texas", "487995858630733"),
    ]
    first = fake.posts[0]
    assert first["fb_api_req_friendly_name"] == "MarketplaceSearchAddressDataSourceQuery"
    assert json.loads(first["variables"])["params"]["query"] == "Los Angeles, Texas"
    assert first["lsd"] == "tok123" and first["av"] == "0"  # anonymous
    assert len(fake.posts) == 3  # the search, then a code per place


def test_a_zip_code() -> None:
    found = FacebookLocations(FakeFacebook()).find("92101")  # type: ignore[arg-type]
    assert found == [
        Place(
            "San Diego, CA 92101",
            "San Diego, CA · 116 people checked in here",
            32.72,
            -117.17,
            "sandiego",
        )
    ]


def test_facebook_refusing_is_reported() -> None:
    with pytest.raises(LocationLookupError, match="Couldn't be Processed"):
        FacebookLocations(FakeFacebook(broken=True)).find("92101")  # type: ignore[arg-type]
    with pytest.raises(LocationLookupError, match="token"):
        FacebookLocations(FakeFacebook(token_page="<html>")).find("92101")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "answer, message",
    [
        # GraphQL errors arrive with HTTP 200, next to null or partial data
        ('{"errors":[{"message":"Rate limit exceeded"}],"data":null}', "Rate limit exceeded"),
        (
            '{"errors":[{"message":"Field missing"}],"data":{"city_street_search":null}}',
            "Field missing",
        ),
        ('{"data":null}', "failed"),
        ("[]", "answered unexpectedly"),
    ],
)
def test_graphql_errors_are_reported_with_facebooks_message(answer: str, message: str) -> None:
    class Answering(FakeFacebook):
        def post(self, url: str, data: Dict[str, str], **kwargs: Any) -> _Response:
            return _Response(answer)

    with pytest.raises(LocationLookupError, match=message):
        FacebookLocations(Answering()).find("92101")  # type: ignore[arg-type]


# --- the configure chat's hooks
def test_find_location_lists_the_places_for_the_user_to_choose(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(facebook, "FacebookLocations", lambda: FacebookLocations(FakeFacebook()))  # type: ignore[arg-type]
    assert FacebookMarketplace.find_location("Los Angeles, TX") == [
        {
            "place": "Los Angeles Subdivision, Texas",
            "detail": "City",
            "search_city": "113623475314526",
        },
        {
            "place": "Los Angeles, La Salle County, Texas",
            "detail": "City",
            "search_city": "487995858630733",
        },
    ]
    assert FacebookMarketplace.find_location("Nowhereville") == []
    assert FacebookMarketplace.strict_locations  # never a code the AI guessed


def test_find_location_when_facebook_does_not_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        facebook, "FacebookLocations", lambda: FacebookLocations(FakeFacebook(broken=True))  # type: ignore[arg-type]
    )
    with pytest.raises(RuntimeError, match="Couldn't be Processed"):
        FacebookMarketplace.find_location("92101")


@pytest.mark.parametrize(
    "text, code",
    [
        ("https://www.facebook.com/marketplace/houston/search?query=bike", "houston"),
        (
            "https://www.facebook.com/marketplace/111979382146893/search/?query=sofa",
            "111979382146893",
        ),
        ("see https://m.facebook.com/marketplace/bogota/search?query=iphone", "bogota"),
        ("https://www.facebook.com/marketplace/search?query=bike", None),
        ("https://www.facebook.com/marketplace/item/123/", None),
        ("https://www.facebook.com/marketplace/", None),
        ("houston", None),
    ],
)
def test_the_location_code_of_a_pasted_url(text: str, code: str | None) -> None:
    assert FacebookMarketplace.location_from_url(text) == code


def test_the_request_is_a_form_post() -> None:
    """What Facebook's page sends: form fields, not JSON."""
    fake = FakeFacebook()
    FacebookLocations(fake).find("92101")  # type: ignore[arg-type]
    fields = fake.posts[0]
    assert set(fields) >= {"lsd", "doc_id", "variables", "fb_api_req_friendly_name"}
    assert parse_qs(f"doc_id={fields['doc_id']}")["doc_id"] == ["9660140454040174"]


def test_places_are_labelled_with_their_region() -> None:
    """Facebook often names a place only "Los Angeles"; the label adds its region."""
    assert Place("Los Angeles, California", "City", 0, 0).label == "Los Angeles, California"
    assert (
        Place(
            "Los Angeles",
            "Los Ángeles, Coahuila de Zaragoza, Mexico · 433 people checked in here",
            0,
            0,
        ).label
        == "Los Angeles (Los Ángeles, Coahuila de Zaragoza, Mexico)"
    )
    # a street first: the region is the last part with a comma
    assert (
        Place(
            "Los Ángeles (Madrid)",
            "La Dolorosa, 2 · Los Ángeles, Spain · 9,857 people checked in here",
            0,
            0,
        ).label
        == "Los Ángeles (Madrid) (Los Ángeles, Spain)"
    )
    assert Place(
        "San Diego, CA 92101", "San Diego, CA · 116 people checked in here", 0, 0
    ).label == ("San Diego, CA 92101")
