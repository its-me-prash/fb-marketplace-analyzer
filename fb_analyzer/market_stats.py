"""Robust market price statistics.

Listing prices are right-skewed (roughly lognormal with a heavy upper tail),
and scraped samples are small and noisy. A plain arithmetic mean over such a
sample is dominated by typos and unrelated hits — a single "9500" in a set of
~1300 listings shifts the mean by more than 60%.

This module therefore:
  1. works on log prices, which removes most of the skew,
  2. removes outliers with the modified z-score (median/MAD based), and
  3. reports the median as the estimator, never the mean.

Outlier rule (Iglewicz & Hoaglin): M_i = 0.6745 * (x_i - median) / MAD,
flagged when |M_i| > 3.5. Preferred over the common 1.5*IQR fence, which
flags at least one perfectly normal point in ~23% of samples at n=20.

Pure stdlib.
"""

import math
import statistics

# Modified z-score threshold — between the 10% and 5% false-alarm rates.
MODIFIED_Z_THRESHOLD = 3.5

# Consistency constant: E(MAD) = 0.6745 * sigma for large n.
MAD_SCALE = 0.6745

# Below this sample size, outlier detection is noise — a single value would
# dominate the median it is measured against.
MIN_SAMPLE_FOR_OUTLIER_FILTER = 8

# Sample-size gates. Three closed comparables is the floor used by mortgage
# appraisal standards; five to six is what real appraisals actually use.
MIN_SAMPLE_RELIABLE = 5
MIN_SAMPLE_USABLE = 3

# Median and geometric mean should track each other on a clean sample.
# A large gap means the sample is still contaminated or bimodal.
DIVERGENCE_WARN_RATIO = 0.25

# Hedonic depreciation coefficients for European used cars, on log price.
# Two large independent studies agree closely, so the midpoint is used:
#   Kihm & Vance (2014), RWI Essen, ADAC data, N=371,082, R²=0.94
#       age -0.0744/year, mileage -0.0031 per 1,000 km
#   Ziacik (2023), Charles University, EU listings, N=474,124
#       age -0.006/month (-0.072/year), mileage -0.0025 per 1,000 km
# These describe the European market and are a poor fit elsewhere.
DEPRECIATION_PER_YEAR = -0.073
DEPRECIATION_PER_1000_KM = -0.0028

# Beyond these gaps the adjustment extrapolates past the studies' data range
# (their samples top out around 5 years and ~70,000 km mean mileage).
MAX_ADJUST_YEARS = 8
MAX_ADJUST_KM = 120000


def adjust_price_for_vehicle(price, comp_km=None, subject_km=None,
                             comp_year=None, subject_year=None):
    """Normalize a comparable's price to the subject vehicle's age and mileage.

    Applies the log-linear hedonic model: a comparable with less mileage than
    the subject is worth more than the subject, so its price is adjusted down.
    Returns the price unchanged when the inputs are missing or the gap is
    larger than the underlying studies can support.
    """
    if not price or price <= 0:
        return price

    log_adjust = 0.0

    if comp_km is not None and subject_km is not None:
        km_gap = subject_km - comp_km
        if abs(km_gap) > MAX_ADJUST_KM:
            return price
        log_adjust += DEPRECIATION_PER_1000_KM * (km_gap / 1000.0)

    if comp_year is not None and subject_year is not None:
        year_gap = comp_year - subject_year  # subject older -> negative
        if abs(year_gap) > MAX_ADJUST_YEARS:
            return price
        log_adjust += DEPRECIATION_PER_YEAR * year_gap

    if log_adjust == 0.0:
        return price

    return round(price * math.exp(log_adjust), 2)


def _median_absolute_deviation(values, center):
    return statistics.median([abs(v - center) for v in values])


def filter_outliers(prices):
    """Split prices into (kept, removed) using the modified z-score on log prices.

    Returns the input untouched when the sample is too small to judge, or when
    MAD collapses to zero (which happens when more than half the prices are
    identical — common with round asking prices).
    """
    usable = [p for p in prices if p and p > 0]
    if len(usable) < MIN_SAMPLE_FOR_OUTLIER_FILTER:
        return sorted(usable), []

    logs = [math.log(p) for p in usable]
    center = statistics.median(logs)
    mad = _median_absolute_deviation(logs, center)

    if mad == 0:
        return sorted(usable), []

    kept, removed = [], []
    for price, log_price in zip(usable, logs):
        score = MAD_SCALE * (log_price - center) / mad
        (removed if abs(score) > MODIFIED_Z_THRESHOLD else kept).append(price)

    return sorted(kept), sorted(removed)


def market_stats(prices):
    """Robust summary of a scraped price sample.

    Returns a dict:
        sample_size       int    prices supplied (positive values only)
        used_count        int    prices left after outlier removal
        outliers_removed  list   discarded prices
        median            float  the estimator — use this, not a mean
        geometric_mean    float  cross-check value
        p25 / p75         float  interquartile range (None when n < 4)
        range_min/max     float  span of the kept prices
        confidence        str    "reliable" | "provisional" | "insufficient"
        divergence        bool   median and geometric mean disagree materially
        note              str    human-readable caveat
    """
    kept, removed = filter_outliers(prices)
    n = len(kept)

    stats = {
        "sample_size": len([p for p in prices if p and p > 0]),
        "used_count": n,
        "outliers_removed": removed,
        "median": None,
        "geometric_mean": None,
        "p25": None,
        "p75": None,
        "range_min": min(kept) if kept else None,
        "range_max": max(kept) if kept else None,
        "confidence": "insufficient",
        "divergence": False,
        "note": "",
    }

    if n < MIN_SAMPLE_USABLE:
        stats["note"] = (
            f"Nur {n} Vergleichspreis(e) gefunden — zu wenig für eine "
            f"Preisaussage. Mindestens {MIN_SAMPLE_USABLE} nötig."
        )
        return stats

    stats["median"] = round(statistics.median(kept), 2)
    stats["geometric_mean"] = round(math.exp(statistics.fmean(math.log(p) for p in kept)), 2)

    if n >= 4:
        # 'inclusive' keeps quartiles inside the observed range; the default
        # 'exclusive' method extrapolates beyond it on small samples.
        q1, _, q3 = statistics.quantiles(kept, n=4, method="inclusive")
        stats["p25"], stats["p75"] = round(q1, 2), round(q3, 2)

    if stats["median"]:
        gap = abs(stats["median"] - stats["geometric_mean"]) / stats["median"]
        stats["divergence"] = gap > DIVERGENCE_WARN_RATIO

    if n >= MIN_SAMPLE_RELIABLE:
        stats["confidence"] = "reliable"
        stats["note"] = f"{n} Vergleichspreise ausgewertet"
    else:
        stats["confidence"] = "provisional"
        stats["note"] = (
            f"Nur {n} Vergleichspreise — Richtwert, keine belastbare Aussage"
        )

    if removed:
        stats["note"] += f", {len(removed)} Ausreisser entfernt"
    if stats["divergence"]:
        stats["note"] += " — Streuung auffällig hoch, Vergleichbarkeit prüfen"

    return stats
