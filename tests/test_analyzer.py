#!/usr/bin/env python3
"""Tests for fb-marketplace-analyzer."""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Legacy Windows console codepages cannot print the emojis in the output.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

from fb_analyzer.analyzer import analyze, parse_price, detect_category, extract_vehicle_details
from fb_analyzer.scam_scorer import calculate_scam_score, format_scam_report
from fb_analyzer.scraper import extract_og_tags, extract_all_images, build_listing


def test_price_parsing():
    """Test European and US price formats."""
    cases = [
        ("€18.500", 18500, "EUR"),
        ("$1,200.00", 1200, "USD"),
        ("150,00 €", 150, "EUR"),
        ("CHF 25000", 25000, "CHF"),
        ("£3,500", 3500, "GBP"),
        ("22900", 22900, "EUR"),
        ("1.234,56 €", 1234.56, "EUR"),
        ("VB", None, "EUR"),
        ("", None, "EUR"),
    ]
    passed = 0
    for raw, expected_val, expected_cur in cases:
        val, cur = parse_price(raw)
        ok = (val == expected_val or (val is not None and expected_val is not None and abs(val - expected_val) < 0.01)) and cur == expected_cur
        status = "✅" if ok else "❌"
        print(f"  {status} parse_price('{raw}') → {val} {cur} (expected {expected_val} {expected_cur})")
        if ok:
            passed += 1
    return passed, len(cases)


def test_category_detection():
    """Test auto-detection of product categories."""
    cases = [
        ({"title": "BMW 320d Touring 2018", "description": "190 PS Diesel"}, "vehicle"),
        ({"title": "iPhone 15 Pro Max", "description": "256GB schwarz"}, "electronics"),
        ({"title": "IKEA KALLAX Regal", "description": "weiß"}, "furniture"),
        ({"title": "2-Zimmer Wohnung Berlin", "description": "65 qm"}, "real_estate"),
        ({"title": "Kinderwagen", "description": "gut erhalten"}, "general"),
    ]
    passed = 0
    for listing, expected in cases:
        result = detect_category(listing)
        ok = result == expected
        status = "✅" if ok else "❌"
        print(f"  {status} '{listing['title']}' → {result} (expected {expected})")
        if ok:
            passed += 1
    return passed, len(cases)


def test_vehicle_extraction():
    """Test vehicle detail extraction from text."""
    listing = {
        "title": "VW Golf 7 GTI 2.0 TSI DSG Performance",
        "description": "Baujahr 2018, 87.000 km, 245 PS, DSG Automatik, Diesel, TÜV neu bis 04/2028. Farbe: Schwarz metallic.",
    }
    vd = extract_vehicle_details(listing)
    checks = [
        ("year", 2018),
        ("mileage_km", 87000),
        ("horsepower", 245),
        ("transmission", "Automatic"),
        ("tuev_until", "04/2028"),
        ("color", "Black"),
        ("fuel_type", "Diesel"),
    ]
    passed = 0
    for key, expected in checks:
        val = vd.get(key)
        ok = val == expected
        status = "✅" if ok else "❌"
        print(f"  {status} {key}: {val} (expected {expected})")
        if ok:
            passed += 1
    return passed, len(checks)


def test_scam_scorer():
    """Test scam score calculation."""
    # Good listing
    good = {
        "title": "BMW 320d Touring F31 2017",
        "description": "BMW 320d Touring, 145.000 km, 190 PS, Automatik, Diesel, TÜV bis 03/2027. Sehr gepflegt, Scheckheftgepflegt. Nichtraucherfahrzeug.",
        "seller": "Max Mustermann",
        "seller_joined": "2019",
        "image_urls": ["a.jpg", "b.jpg", "c.jpg", "d.jpg", "e.jpg"],
        "image_count": 5,
    }
    good_analysis = analyze(good)
    good_score = calculate_scam_score(good, good_analysis)

    # Scam listing
    scam = {
        "title": "iPhone 15 Pro",
        "description": "Must sell today! WhatsApp only. Wire transfer.",
        "seller": "",
        "image_urls": [],
        "image_count": 0,
    }
    scam_analysis = analyze(scam)
    scam_score = calculate_scam_score(scam, scam_analysis)

    passed = 0
    total = 2

    ok1 = good_score["score"] >= 70
    print(f"  {'✅' if ok1 else '❌'} Good listing score: {good_score['score']}/100 (expected ≥70)")
    if ok1:
        passed += 1

    ok2 = scam_score["score"] <= 40
    print(f"  {'✅' if ok2 else '❌'} Scam listing score: {scam_score['score']}/100 (expected ≤40)")
    if ok2:
        passed += 1

    return passed, total


def test_unassessable_factor_excluded():
    """Seller data is unavailable anonymously — it must not score a neutral 5/10."""
    base = {
        "title": "BMW 320d Touring F31 2017",
        "description": (
            "BMW 320d Touring, 145.000 km, 190 PS, Automatik, Diesel, TÜV bis "
            "03/2027. Sehr gepflegt, scheckheftgepflegt, Nichtraucherfahrzeug."
        ),
        "image_count": 5,
    }
    anon = dict(base, seller="", seller_joined="")
    known = dict(base, seller="Max Mustermann", seller_joined="2019")

    anon_score = calculate_scam_score(anon, analyze(anon))
    known_score = calculate_scam_score(known, analyze(known))

    checks = [
        ("factor marked not assessable", "Verkäufer-Profil" in anon_score["not_assessable"]),
        ("max drops out of total", anon_score["max_points"] == 90),
        ("known seller counts fully", known_score["max_points"] == 100),
        ("known seller not flagged", known_score["not_assessable"] == []),
        ("score stays in range", 0 <= anon_score["score"] <= 100),
        (
            "report discloses the gap",
            "Nicht in die Wertung" in format_scam_report(anon_score),
        ),
    ]
    passed = 0
    for label, ok in checks:
        print(f"  {'✅' if ok else '❌'} {label}")
        passed += ok
    return passed, len(checks)


def test_og_parsing():
    """Test OG tag extraction from HTML."""
    html = '''
    <meta property="og:title" content="Test Listing - €500 | Facebook" />
    <meta property="og:description" content="Great product" />
    <meta property="product:price:amount" content="500" />
    <meta property="product:price:currency" content="EUR" />
    '''
    tags = extract_og_tags(html)
    checks = [
        ("og:title", "Test Listing - €500 | Facebook"),
        ("product:price:amount", "500"),
        ("product:price:currency", "EUR"),
    ]
    passed = 0
    for key, expected in checks:
        val = tags.get(key)
        ok = val == expected
        status = "✅" if ok else "❌"
        print(f"  {status} {key}: '{val}' (expected '{expected}')")
        if ok:
            passed += 1
    return passed, len(checks)


if __name__ == "__main__":
    print("\n🧪 FB Marketplace Analyzer — Test Suite\n")

    total_passed = 0
    total_tests = 0

    for name, func in [
        ("Price Parsing", test_price_parsing),
        ("Category Detection", test_category_detection),
        ("Vehicle Extraction", test_vehicle_extraction),
        ("Scam Scorer", test_scam_scorer),
        ("Unassessable Factors", test_unassessable_factor_excluded),
        ("OG Tag Parsing", test_og_parsing),
    ]:
        print(f"\n── {name} ──")
        p, t = func()
        total_passed += p
        total_tests += t

    print(f"\n{'═' * 40}")
    print(f"Results: {total_passed}/{total_tests} passed")
    if total_passed == total_tests:
        print("✅ All tests passed!")
    else:
        print(f"❌ {total_tests - total_passed} test(s) failed")
        sys.exit(1)
