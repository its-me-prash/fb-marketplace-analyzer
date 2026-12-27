#!/usr/bin/env python3
"""Tests for deep extraction from the embedded JSON payload.

Fixtures mirror the real payload shape — nested Relay envelopes, several
partial copies of the same listing, and a decoy blob — so the parser is
exercised against the structure that actually breaks naive implementations.
No network access.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

from fb_analyzer import scraper
from fb_analyzer.deep_parser import (
    extract_deep_fields,
    find_listing_object,
    merge_into_listing,
)

FULL_LISTING = {
    "id": "2131612681123239",
    "marketplace_listing_title": "Audi S7 4.0 V8 420PS 2013 ab MFK",
    "redacted_description": {"text": "Sehr gepflegter S7, frisch ab MFK."},
    "listing_price": {"amount": "15000.00", "currency": "CHF"},
    "creation_time": 1785703071,
    "is_sold": False,
    "is_pending": False,
    "is_live": True,
    "condition": "PC_USED_GOOD",
    "location": {
        "latitude": 47.403259277344,
        "longitude": 8.2122802734375,
        "reverse_geocode_detailed": {
            "country_alpha_two": "CH",
            "postal_code_trimmed": "5504",
        },
    },
    "location_text": {"text": "Othmarsingen, AG"},
    "delivery_types": ["IN_PERSON"],
    "attribute_data": [
        {"attribute_name": "Zustand", "value": "used_good", "label": "Gebraucht"}
    ],
    "listing_photos": [
        {"id": "1", "image": {"uri": "https://scontent.fbcdn.net/a.jpg"}},
        {"id": "2", "image": {"uri": "https://scontent.fbcdn.net/b.jpg"}},
        {"id": "3", "image": {"uri": "https://scontent.fbcdn.net/c.jpg"}},
    ],
    "vehicle_make_display_name": "Audi",
    "vehicle_model_display_name": "S7",
    "vehicle_odometer_data": {"value": 145000, "unit": "KILOMETERS"},
    "vehicle_transmission_type": "AUTOMATIC",
    "vehicle_seller_type": "PRIVATE_SELLER",
    # Withheld from anonymous requests — must not be invented by the parser.
    "marketplace_listing_seller": None,
}

# A thinner partial copy, as Facebook also emits alongside the full record.
PARTIAL_LISTING = {
    "id": "2131612681123239",
    "marketplace_listing_title": "Audi S7 4.0 V8 420PS 2013 ab MFK",
    "listing_price": {"amount": "15000.00"},
}


def _page(*objects, decoy=True):
    """Wrap objects in Relay-ish envelopes inside script tags."""
    blocks = []
    if decoy:
        blocks.append(
            '<script type="application/json" data-sjs>'
            + json.dumps({"require": [["ScheduledServerJS", "handle", None, [{"__bbox": {}}]]]})
            + "</script>"
        )
    for obj in objects:
        wrapped = {
            "require": [[
                "ScheduledServerJS", "handle", None,
                [{"__bbox": {"require": [[
                    "RelayPrefetchedStreamCache", "next", [],
                    [{"__bbox": {"result": {"data": {"viewer": {"marketplace_product_details_page": {"target": obj}}}}}}],
                ]]}}],
            ]]
        }
        blocks.append(
            '<script type="application/json" data-sjs>' + json.dumps(wrapped) + "</script>"
        )
    blocks.append("<script>window.__d('NotJson', function(){});</script>")
    blocks.append('<script type="application/json">{"broken": </script>')
    return "<html><head></head><body>" + "".join(blocks) + "</body></html>"


def _check(label, ok, detail=""):
    print(f"  {'✅' if ok else '❌'} {label}{(' — ' + detail) if detail else ''}")
    return 1 if ok else 0


def test_finds_richest_copy():
    """Several copies exist; the fully hydrated one must win."""
    html = _page(PARTIAL_LISTING, FULL_LISTING)
    found = find_listing_object(html)
    passed = 0
    passed += _check("listing located in nested payload", found is not None)
    passed += _check(
        "richest copy chosen",
        found is not None and found.get("creation_time") == 1785703071,
        f"keys={len(found) if found else 0}",
    )
    return passed, 2


def test_extracts_structured_fields():
    deep = extract_deep_fields(_page(FULL_LISTING))
    checks = [
        ("listing id", deep.get("listing_id") == "2131612681123239"),
        ("title", deep.get("title", "").startswith("Audi S7")),
        ("description unwrapped", "gepflegter" in deep.get("description", "")),
        ("price", deep.get("price") == "15000.00"),
        ("currency", deep.get("currency") == "CHF"),
        ("creation_time (listing age)", deep.get("creation_time") == 1785703071),
        ("sold state", deep.get("is_sold") is False),
        ("condition", deep.get("condition") == "PC_USED_GOOD"),
        ("coordinates", round(deep.get("latitude", 0), 3) == 47.403),
        ("postal code", deep.get("postal_code") == "5504"),
        ("country", deep.get("country") == "CH"),
        ("location text", deep.get("location") == "Othmarsingen, AG"),
        ("delivery types", deep.get("delivery_types") == ["IN_PERSON"]),
        ("attributes", deep.get("attributes", {}).get("Zustand") == "used_good"),
        ("all photos", len(deep.get("image_urls") or []) == 3),
        ("vehicle make", deep.get("vehicle", {}).get("make") == "Audi"),
        ("odometer value", deep.get("vehicle", {}).get("odometer_value") == 145000),
        ("odometer unit", deep.get("vehicle", {}).get("odometer_unit") == "KILOMETERS"),
        ("seller type", deep.get("vehicle", {}).get("seller_type") == "PRIVATE_SELLER"),
    ]
    passed = sum(_check(label, ok) for label, ok in checks)
    return passed, len(checks)


def test_degrades_quietly():
    """Without a listing payload the caller must keep its Open Graph result."""
    passed = 0
    passed += _check("no payload -> None", extract_deep_fields("<html></html>") is None)
    passed += _check("empty input safe", extract_deep_fields("") is None)
    passed += _check(
        "decoy blobs alone -> None", extract_deep_fields(_page()) is None
    )

    og_listing = {"title": "OG title", "price": "15000", "image_urls": ["x.jpg"]}
    passed += _check(
        "merge with None keeps original",
        merge_into_listing(og_listing, None) == og_listing,
    )
    return passed, 4


def test_merge_only_adds():
    og_listing = {
        "title": "Audi S7 - CHF15,000 | Facebook",
        "description": "",
        "price": "15000",
        "image_urls": ["https://scontent.fbcdn.net/preview.jpg"],
        "image_count": 1,
        "seller": "",
    }
    deep = extract_deep_fields(_page(FULL_LISTING))
    merged = merge_into_listing(og_listing, deep)

    checks = [
        ("marked as deep", merged.get("deep_data") is True),
        ("cleaner title wins", merged["title"] == "Audi S7 4.0 V8 420PS 2013 ab MFK"),
        ("photo set grows 1 -> 3", merged["image_count"] == 3),
        ("structured fields added", merged.get("postal_code") == "5504"),
        ("vehicle block added", merged.get("vehicle", {}).get("make") == "Audi"),
        ("unrelated keys preserved", "seller" in merged),
        ("original untouched", og_listing["image_count"] == 1),
    ]
    passed = sum(_check(label, ok) for label, ok in checks)
    return passed, len(checks)


def test_does_not_invent_seller():
    """Seller data is withheld anonymously — the parser must not fabricate it."""
    deep = extract_deep_fields(_page(FULL_LISTING))
    return _check(
        "no seller conjured from null",
        not deep.get("seller") and not deep.get("seller_joined"),
    ), 1


def test_scrape_reports_missing_listing():
    """A login page or empty page is a failure, never an analyzable listing."""
    item = "https://www.facebook.com/marketplace/item/1/"
    login = "https://www.facebook.com/login/?next=x"
    original = scraper.fetch_url

    def run(html, final_url):
        scraper.fetch_url = lambda *a, **k: {"html": html, "url": final_url, "status": 200}
        try:
            return scraper.scrape(item, download_images=False)
        finally:
            scraper.fetch_url = original

    wall = run("<html><title>Facebook</title></html>", login)
    empty = run("<html></html>", item)
    real = run(_page(FULL_LISTING), item)
    passed = 0
    passed += _check("login wall is a failure",
                     not wall["success"] and wall.get("error") == scraper.LOGIN_WALL_ERROR)
    passed += _check("page without listing is a failure",
                     not empty["success"] and empty.get("error") == scraper.NO_LISTING_ERROR)
    passed += _check("real listing still succeeds",
                     real["success"] and "Audi S7" in real["listing"]["title"])
    return passed, 3


if __name__ == "__main__":
    print("\n🧪 Deep Parser — Test Suite\n")

    total_passed = total = 0
    for name, func in [
        ("Locating the listing", test_finds_richest_copy),
        ("Structured extraction", test_extracts_structured_fields),
        ("Quiet degradation", test_degrades_quietly),
        ("Merge semantics", test_merge_only_adds),
        ("No fabrication", test_does_not_invent_seller),
        ("Missing listing", test_scrape_reports_missing_listing),
    ]:
        print(f"── {name} ──")
        p, t = func()
        total_passed += p
        total += t
        print()

    print(f"Results: {total_passed}/{total} passed")
    sys.exit(0 if total_passed == total else 1)
