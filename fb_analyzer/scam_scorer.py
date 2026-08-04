"""
Scam Score Calculator for Facebook Marketplace listings.

Calculates a 0-100 trust score (100 = very trustworthy, 0 = definite scam)
based on weighted analysis of multiple risk factors.
"""

import re
from datetime import datetime


def calculate_scam_score(listing, analysis):
    """
    Calculate a scam/trust score from 0-100.

    Returns:
        dict with 'score', 'rating', 'factors' (list of scored factors)

    Score interpretation:
        90-100  ✅ Very trustworthy
        70-89   🟢 Looks good
        50-69   🟡 Some concerns — investigate
        30-49   🟠 Suspicious — proceed with caution
        0-29    🔴 Likely scam — avoid
    """
    factors = []
    title = (listing.get("title") or "").lower()
    desc = (listing.get("description") or "").lower()
    combined = f"{title} {desc}"
    price = analysis.get("price")
    category = analysis.get("category", "general")
    image_count = analysis.get("image_count", 0)

    # ─── Factor 1: Image quality (max 20 points) ───
    if image_count >= 5:
        score, note = 20, f"{image_count} Bilder — gute Dokumentation"
    elif image_count >= 3:
        score, note = 15, f"{image_count} Bilder — akzeptabel"
    elif image_count == 2:
        score, note = 10, "Nur 2 Bilder — wenig Einblick"
    elif image_count == 1:
        score, note = 5, "Nur 1 Bild — verdächtig wenig"
    else:
        score, note = 0, "Keine Bilder — starkes Warnsignal"
    factors.append({"name": "Bildqualität", "score": score, "max": 20, "note": note})

    # ─── Factor 2: Description quality (max 20 points) ───
    desc_len = len(desc)
    if desc_len > 200:
        score, note = 20, f"Ausführliche Beschreibung ({desc_len} Zeichen)"
    elif desc_len > 100:
        score, note = 15, f"Mittellange Beschreibung ({desc_len} Zeichen)"
    elif desc_len > 30:
        score, note = 8, f"Kurze Beschreibung ({desc_len} Zeichen)"
    elif desc_len > 0:
        score, note = 3, f"Sehr kurz ({desc_len} Zeichen)"
    else:
        score, note = 0, "Keine Beschreibung"
    factors.append({"name": "Beschreibung", "score": score, "max": 20, "note": note})

    # ─── Factor 3: Price plausibility (max 15 points) ───
    if price is None:
        score, note = 8, "Preis nicht erkennbar / VB"
    elif price == 0:
        score, note = 3, "Preis = 0 — verdächtig oder Platzhalter"
    elif price == 1 or price == 1234 or price == 12345:
        score, note = 3, f"Platzhalter-Preis ({price}) — nicht realistisch"
    elif category == "vehicle":
        if price < 500:
            score, note = 2, f"Extrem niedriger Fahrzeugpreis ({price}€) — Scam-Indikator"
        elif price < 1500:
            score, note = 7, f"Sehr niedriger Fahrzeugpreis ({price}€) — prüfen"
        else:
            score, note = 15, f"Fahrzeugpreis im plausiblen Bereich"
    elif category == "electronics":
        if price < 10:
            score, note = 3, f"Unrealistisch niedriger Elektronik-Preis"
        else:
            score, note = 15, "Preis plausibel"
    else:
        score, note = 13, "Preis vorhanden"
    factors.append({"name": "Preisplausibilität", "score": score, "max": 15, "note": note})

    # ─── Factor 4: Contact & payment red flags (max 15 points) ───
    score = 15
    contact_flags = []

    external_msg = ["whatsapp", "telegram", "viber", "signal", "wire"]
    if any(w in combined for w in external_msg):
        score -= 5
        contact_flags.append("Externe Messaging-App erwähnt")

    payment_scam = [
        "western union", "moneygram", "crypto", "bitcoin", "ethereum",
        "überweisung im voraus", "wire transfer", "prepaid",
        "gift card", "gutschein", "vorkasse", "vorauszahlung",
        "paysafe", "steam card",
    ]
    if any(w in combined for w in payment_scam):
        score -= 10
        contact_flags.append("Verdächtige Zahlungsmethode")

    if re.search(r'(?:nur\s+)?(?:per\s+)?email|nur\s+sms', combined):
        score -= 3
        contact_flags.append("Eingeschränkte Kontaktmethode")

    score = max(0, score)
    note = " | ".join(contact_flags) if contact_flags else "Keine verdächtigen Kontakt-/Zahlungshinweise"
    factors.append({"name": "Kontakt & Zahlung", "score": score, "max": 15, "note": note})

    # ─── Factor 5: Pressure & urgency (max 10 points) ───
    score = 10
    pressure_words = [
        "must sell", "muss weg", "muss schnell", "sofort", "heute noch",
        "first come", "nur heute", "letzte chance", "dringend",
        "urgent", "asap", "quick sale", "notverkauf", "schnellverkauf",
        "kein tausch", "nur abholung heute",
    ]
    pressure_found = [w for w in pressure_words if w in combined]
    if pressure_found:
        score -= min(len(pressure_found) * 3, 8)
    score = max(0, score)
    note = f"Druckwörter: {', '.join(pressure_found)}" if pressure_found else "Kein Zeitdruck"
    factors.append({"name": "Zeitdruck", "score": score, "max": 10, "note": note})

    # ─── Factor 6: Seller credibility (max 10 points) ───
    # Facebook withholds seller identity, join date and ratings from anonymous
    # requests — the fields come back empty for every public listing. Scoring a
    # neutral 5/10 in that case would silently dilute the total toward the
    # middle for every listing alike, which reads as information where there is
    # none. When nothing about the seller is knowable, the factor is marked
    # not applicable and drops out of the normalization entirely.
    seller = listing.get("seller") or ""
    seller_joined = listing.get("seller_joined") or ""

    if not seller and not seller_joined:
        factors.append({
            "name": "Verkäufer-Profil",
            "score": 0,
            "max": 0,
            "applicable": False,
            "note": "Nicht prüfbar — Facebook gibt Verkäufer-Daten anonym nicht heraus",
        })
    else:
        score = 5  # Neutral start
        if seller and len(seller) > 2:
            score += 2
        if seller_joined:
            try:
                join_year = int(re.search(r'(\d{4})', str(seller_joined)).group(1))
                years_active = datetime.now().year - join_year
                if years_active >= 3:
                    score = 10
                    note = f"Verkäufer seit {join_year} ({years_active} Jahre) — etabliert"
                elif years_active >= 1:
                    score = 7
                    note = f"Verkäufer seit {join_year} — relativ neu"
                else:
                    score = 3
                    note = f"Verkäufer seit {join_year} — sehr neues Konto"
            except (AttributeError, ValueError):
                note = "Beitrittsdatum nicht verifizierbar"
        else:
            note = f"Verkäufer '{seller}' — kein Beitrittsdatum verfügbar"
        factors.append({"name": "Verkäufer-Profil", "score": score, "max": 10, "note": note})

    # ─── Factor 7: Vehicle-specific checks (max 10 points) ───
    if category == "vehicle":
        vd = analysis.get("vehicle_details", {})
        score = 5

        # Year + mileage plausibility
        year = vd.get("year")
        km = vd.get("mileage_km")
        if year and km:
            age = max(datetime.now().year - year, 1)
            avg_km = km / age
            if 5000 <= avg_km <= 30000:
                score += 3
                note_parts = [f"km/Jahr plausibel ({int(avg_km):,})"]
            elif avg_km < 3000 and age > 3:
                score -= 2
                note_parts = [f"Verdächtig niedrige km ({int(avg_km):,}/Jahr)"]
            elif avg_km > 40000:
                note_parts = [f"Hohe km ({int(avg_km):,}/Jahr) — Vielfahrer"]
            else:
                note_parts = [f"{int(avg_km):,} km/Jahr"]
        else:
            note_parts = ["km/Jahr nicht prüfbar"]

        # TÜV
        if vd.get("tuev_until"):
            score += 2
            note_parts.append(f"TÜV bis {vd['tuev_until']}")
        else:
            note_parts.append("Kein TÜV angegeben")

        note = " | ".join(note_parts)
        factors.append({"name": "Fahrzeug-Check", "score": score, "max": 10, "note": note})
    else:
        factors.append({"name": "Kategorie-Check", "score": 7, "max": 10, "note": f"Kategorie: {category}"})

    # ─── Calculate total ───
    # Factors flagged not applicable carry max=0 and are excluded, so the
    # percentage always reflects only what could actually be checked.
    scored = [f for f in factors if f.get("max", 0) > 0]
    skipped = [f for f in factors if f.get("max", 0) == 0]

    total_score = sum(f["score"] for f in scored)
    total_max = sum(f["max"] for f in scored)
    normalized = round((total_score / total_max) * 100) if total_max else 0

    # Rating
    if normalized >= 90:
        rating = "✅ Sehr vertrauenswürdig"
    elif normalized >= 70:
        rating = "🟢 Sieht gut aus"
    elif normalized >= 50:
        rating = "🟡 Einige Bedenken — genauer prüfen"
    elif normalized >= 30:
        rating = "🟠 Verdächtig — Vorsicht"
    else:
        rating = "🔴 Wahrscheinlich Scam — Finger weg"

    return {
        "score": normalized,
        "rating": rating,
        "total_points": total_score,
        "max_points": total_max,
        "factors": factors,
        "not_assessable": [f["name"] for f in skipped],
    }


def format_scam_report(scam_result):
    """Format scam score as readable text."""
    lines = []
    lines.append(f"## 🛡️ Scam Score: {scam_result['score']}/100 — {scam_result['rating']}")
    lines.append("")
    lines.append(f"| Faktor | Punkte | Details |")
    lines.append(f"|--------|--------|---------|")

    for f in scam_result["factors"]:
        if f.get("max", 0) == 0:
            lines.append(f"| {f['name']} | — | {f['note']} |")
            continue
        bar = "█" * f["score"] + "░" * (f["max"] - f["score"])
        lines.append(f"| {f['name']} | {f['score']}/{f['max']} {bar} | {f['note']} |")

    lines.append("")
    lines.append(
        f"**Gesamt: {scam_result['total_points']}/{scam_result['max_points']} Punkte "
        f"→ {scam_result['score']}%**"
    )

    if scam_result.get("not_assessable"):
        lines.append("")
        lines.append(
            "> Nicht in die Wertung eingeflossen (nicht prüfbar): "
            + ", ".join(scam_result["not_assessable"])
        )
    return "\n".join(lines)
