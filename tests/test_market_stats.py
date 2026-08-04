#!/usr/bin/env python3
"""Tests for robust market price statistics."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

from fb_analyzer.market_stats import (
    adjust_price_for_vehicle,
    filter_outliers,
    market_stats,
)


def _check(label, ok, detail=""):
    print(f"  {'✅' if ok else '❌'} {label}{(' — ' + detail) if detail else ''}")
    return 1 if ok else 0


def test_outlier_removal():
    """A typo listing must not drag the estimate along."""
    clean = [1200, 1250, 1300, 1350, 1400, 1300, 1250, 1450, 1350]
    prices = clean + [9500]  # typo: one extra digit

    kept, removed = filter_outliers(prices)
    stats = market_stats(prices)
    naive_mean = sum(prices) / len(prices)

    passed = 0
    passed += _check("typo removed", removed == [9500], f"removed={removed}")
    passed += _check("clean prices kept", len(kept) == len(clean))
    passed += _check(
        "median beats naive mean",
        abs(stats["median"] - 1300) < 100 < abs(naive_mean - 1300),
        f"median={stats['median']} vs naive mean={naive_mean:.0f}",
    )
    return passed, 3


def test_sample_size_gates():
    """Too few comparables must not produce a price verdict."""
    passed = 0
    passed += _check(
        "n=2 insufficient",
        market_stats([1000, 1100])["confidence"] == "insufficient",
    )
    passed += _check(
        "n=2 yields no median",
        market_stats([1000, 1100])["median"] is None,
    )
    passed += _check(
        "n=3 provisional",
        market_stats([1000, 1100, 1050])["confidence"] == "provisional",
    )
    passed += _check(
        "n=6 reliable",
        market_stats([1000, 1100, 1050, 1080, 1020, 1090])["confidence"] == "reliable",
    )
    return passed, 4


def test_degenerate_inputs():
    """MAD=0, empty and invalid samples must not raise."""
    passed = 0

    identical = [1500] * 10
    kept, removed = filter_outliers(identical)
    passed += _check("MAD=0 keeps everything", removed == [] and len(kept) == 10)

    empty = market_stats([])
    passed += _check("empty sample safe", empty["confidence"] == "insufficient")

    mixed = market_stats([0, -50, None, 1000, 1100, 1050, 1020, 1080])
    passed += _check(
        "zero/negative/None filtered",
        mixed["sample_size"] == 5 and mixed["median"] is not None,
        f"sample_size={mixed['sample_size']}",
    )

    small = market_stats([100, 200, 5000, 150])
    passed += _check(
        "n<8 skips outlier filter",
        small["outliers_removed"] == [],
        "small samples cannot judge outliers",
    )
    return passed, 4


def test_skew_handling():
    """Log-space filtering must not amputate a legitimate wide price range."""
    wide = [8000, 9500, 11000, 12500, 14000, 16000, 19000, 23000, 28000]
    stats = market_stats(wide)
    passed = 0
    passed += _check(
        "wide but legitimate range kept",
        stats["outliers_removed"] == [],
        f"removed={stats['outliers_removed']}",
    )
    passed += _check("quartiles reported", stats["p25"] is not None and stats["p75"] is not None)
    return passed, 2


def test_vehicle_adjustment():
    """Comparables must be normalized to the subject's mileage and age."""
    passed = 0

    # Comparable has 40k less on the clock than the subject -> worth more,
    # so its price must be adjusted down before comparison.
    lower_km = adjust_price_for_vehicle(20000, comp_km=50000, subject_km=90000)
    passed += _check(
        "lower-mileage comp adjusted down",
        lower_km < 20000,
        f"20000 -> {lower_km}",
    )

    higher_km = adjust_price_for_vehicle(20000, comp_km=120000, subject_km=90000)
    passed += _check(
        "higher-mileage comp adjusted up",
        higher_km > 20000,
        f"20000 -> {higher_km}",
    )

    # -0.28% per 1000 km over 40k km is roughly -11%.
    passed += _check(
        "magnitude matches published coefficient",
        17500 < lower_km < 18500,
        f"expected ~17.9k, got {lower_km}",
    )

    newer = adjust_price_for_vehicle(20000, comp_year=2020, subject_year=2018)
    passed += _check(
        "newer comp adjusted down", newer < 20000, f"20000 -> {newer}"
    )

    passed += _check(
        "missing data leaves price untouched",
        adjust_price_for_vehicle(20000) == 20000,
    )
    passed += _check(
        "implausible gap refuses to extrapolate",
        adjust_price_for_vehicle(20000, comp_km=10000, subject_km=400000) == 20000,
    )
    return passed, 6


if __name__ == "__main__":
    print("\n🧪 Market Stats — Test Suite\n")

    total_passed = total = 0
    for name, func in [
        ("Outlier removal", test_outlier_removal),
        ("Sample size gates", test_sample_size_gates),
        ("Degenerate inputs", test_degenerate_inputs),
        ("Skew handling", test_skew_handling),
        ("Vehicle adjustment", test_vehicle_adjustment),
    ]:
        print(f"── {name} ──")
        p, t = func()
        total_passed += p
        total += t
        print()

    print(f"Results: {total_passed}/{total} passed")
    sys.exit(0 if total_passed == total else 1)
