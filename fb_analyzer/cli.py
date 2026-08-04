#!/usr/bin/env python3
"""
fb-marketplace-analyzer — Analyze Facebook Marketplace listings from the command line.

Usage:
    python -m fb_analyzer "https://www.facebook.com/marketplace/item/123456/"
    python -m fb_analyzer "https://www.facebook.com/share/ABC123/"
    python -m fb_analyzer URL --no-images --no-price-check
"""

import sys
import os
import json
import argparse

# Add parent dir to path for direct execution
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fb_analyzer.scraper import scrape, default_image_dir
from fb_analyzer.analyzer import analyze
from fb_analyzer.scam_scorer import calculate_scam_score, format_scam_report
from fb_analyzer.price_comparator import compare_prices, format_price_report


def print_header(text, char="═"):
    width = 60
    print(f"\n╔{char * width}╗")
    print(f"║ {text.center(width - 2)} ║")
    print(f"╚{char * width}╝")


def print_section(title):
    print(f"\n{'─' * 60}")
    print(f"  {title}")
    print(f"{'─' * 60}")


def main():
    # Windows consoles may default to a legacy codepage that cannot print
    # the box-drawing chars and emojis used in the report.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

    parser = argparse.ArgumentParser(
        description="Analyze Facebook Marketplace listings — scam detection, price comparison, image extraction.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s "https://www.facebook.com/marketplace/item/123456/"
  %(prog)s "https://www.facebook.com/share/ABC123/" --output report.json
  %(prog)s URL --no-images --no-price-check
  %(prog)s URL --image-dir ./my_images --json
        """,
    )
    parser.add_argument("url", help="Facebook Marketplace URL (item, share, or mobile link)")
    parser.add_argument("--output", "-o", help="Save full report as JSON to file")
    parser.add_argument("--image-dir", default=None, help="Directory for downloaded images (default: <system temp>/fb_images)")
    parser.add_argument("--no-images", action="store_true", help="Skip image download")
    parser.add_argument("--no-price-check", action="store_true", help="Skip market price comparison")
    parser.add_argument("--json", action="store_true", help="Output as JSON only (no formatting)")
    parser.add_argument("--raw-html", action="store_true", help="Save raw listing HTML next to the images (debugging)")

    args = parser.parse_args()
    url = args.url.strip()
    if not url.startswith("http"):
        url = "https://" + url

    # ── Step 1: Scrape ──
    if not args.json:
        print_header("FB MARKETPLACE ANALYZER")
        print(f"\n🔗 URL: {url}")
        print("⏳ Lade Listing...")

    img_dir = args.image_dir or default_image_dir()
    scrape_result = scrape(
        url,
        output_dir=img_dir,
        save_html=args.raw_html,
        download_images=not args.no_images,
    )

    if not scrape_result.get("success"):
        error = scrape_result.get("error", "Unknown error")
        if args.json:
            print(json.dumps({"success": False, "error": error}))
        else:
            print(f"\n❌ Fehler: {error}")
            if "403" in str(error):
                print("   → Facebook blockiert die Anfrage.")
                print("   → Versuche es mit VPN oder zu einem anderen Zeitpunkt.")
            elif "timeout" in str(error).lower():
                print("   → Timeout — versuche es erneut.")
        sys.exit(1)

    listing = scrape_result["listing"]

    # ── Step 2: Analyze ──
    analysis = analyze(listing)

    if not args.json:
        print_section("📋 LISTING")
        print(f"  Titel:    {analysis['title']}")
        print(f"  Preis:    {analysis['price']:,.0f} {analysis['currency']}" if analysis["price"] else "  Preis:    VB / nicht angegeben")
        print(f"  Standort: {analysis['location']}")
        print(f"  Verkäufer: {analysis['seller']}")
        print(f"  Kategorie: {analysis['category']}")
        print(f"  Bilder:   {analysis['image_count']}")

        if analysis.get("is_sold"):
            print("  Status:   ⛔ VERKAUFT")
        elif analysis.get("is_pending"):
            print("  Status:   ⏳ Reserviert / Verkauf läuft")
        if analysis.get("listing_age_days") is not None:
            days = analysis["listing_age_days"]
            print(f"  Online seit: {days} Tag(en)" + (" — Ladenhüter?" if days > 60 else ""))

        if analysis["vehicle_details"]:
            vd = analysis["vehicle_details"]
            print_section("🚗 FAHRZEUG-DETAILS")
            for key, label in [
                ("year", "Baujahr"), ("mileage_km", "Kilometer"),
                ("horsepower", "Leistung"), ("kw", "kW"),
                ("fuel_type", "Kraftstoff"), ("transmission", "Getriebe"),
                ("tuev_until", "TÜV bis"), ("color", "Farbe"),
            ]:
                if key in vd:
                    val = vd[key]
                    if key == "mileage_km":
                        val = f"{val:,} km"
                    elif key == "horsepower":
                        val = f"{val} PS"
                    elif key == "kw":
                        val = f"{val} kW"
                    print(f"  {label}: {val}")

        if listing.get("description"):
            print_section("📝 BESCHREIBUNG")
            desc = listing["description"]
            # Word wrap at ~70 chars
            words = desc.split()
            line = "  "
            for w in words:
                if len(line) + len(w) > 72:
                    print(line)
                    line = "  "
                line += w + " "
            if line.strip():
                print(line)

    # ── Step 3: Scam Score ──
    scam = calculate_scam_score(listing, analysis)

    if not args.json:
        print_section(f"🛡️ SCAM SCORE: {scam['score']}/100 — {scam['rating']}")
        for f in scam["factors"]:
            bar = "█" * f["score"] + "░" * (f["max"] - f["score"])
            print(f"  {f['name']:.<20s} {f['score']:>2}/{f['max']:<2} {bar}  {f['note']}")
        print(f"\n  GESAMT: {scam['total_points']}/{scam['max_points']} → {scam['score']}%")

    # ── Step 4: Price Comparison ──
    price_comparison = None
    if not args.no_price_check:
        if not args.json:
            print_section("💰 MARKTPREISVERGLEICH")
            print("  ⏳ Suche Vergleichspreise...")

        price_comparison = compare_prices(analysis)

        if not args.json:
            if price_comparison.get("prices_found"):
                print(f"  Gefunden: {price_comparison['price_count']} Vergleichspreise")
                print(f"  Markt-Durchschnitt: {price_comparison['market_avg']:,.0f} €")
                print(f"  Markt-Spanne: {price_comparison['market_min']:,.0f} – {price_comparison['market_max']:,.0f} €")
                if price_comparison.get("diff_percent") is not None:
                    print(f"  Abweichung: {price_comparison['diff_percent']:+.1f}%")
            print(f"\n  {price_comparison['verdict']}")
            print(f"  {price_comparison.get('verdict_detail', '')}")

    # ── Step 5: Images ──
    if not args.json and listing.get("downloaded_images"):
        print_section(f"📸 BILDER ({len(listing['downloaded_images'])} heruntergeladen)")
        for img in listing["downloaded_images"]:
            print(f"  → {img}")

    if not args.json and args.raw_html and scrape_result.get("raw_html_path"):
        print(f"\n💾 Raw HTML: {scrape_result['raw_html_path']}")

    # ── Step 6: Recommendations ──
    if not args.json:
        print_section("📝 EMPFEHLUNG")
        if scam["score"] >= 70:
            print("  ✅ Listing sieht vertrauenswürdig aus.")
        elif scam["score"] >= 50:
            print("  🟡 Einige Punkte klären vor dem Kauf.")
        elif scam["score"] >= 30:
            print("  🟠 Vorsicht — mehrere Warnsignale.")
        else:
            print("  🔴 Hohe Scam-Wahrscheinlichkeit — nicht kaufen.")

        # Generate questions for seller
        questions = generate_questions(analysis, scam)
        if questions:
            print("\n  💡 Fragen an den Verkäufer:")
            for q in questions:
                print(f"     • {q}")

    # ── Output ──
    full_report = {
        "success": True,
        "url": url,
        "listing": listing,
        "analysis": analysis,
        "scam_score": scam,
        "price_comparison": price_comparison,
    }

    if args.json:
        print(json.dumps(full_report, indent=2, ensure_ascii=False, default=str))

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(full_report, f, indent=2, ensure_ascii=False, default=str)
        if not args.json:
            print(f"\n💾 Report gespeichert: {args.output}")

    if not args.json:
        print(f"\n{'═' * 60}")


def generate_questions(analysis, scam):
    """Generate smart questions based on analysis gaps."""
    questions = []
    vd = analysis.get("vehicle_details", {})
    category = analysis.get("category")

    if category == "vehicle":
        if not vd.get("mileage_km"):
            questions.append("Wie viel Kilometer hat das Fahrzeug?")
        if not vd.get("tuev_until"):
            questions.append("Wann wurde die letzte HU/TÜV durchgeführt?")
        if not vd.get("year"):
            questions.append("Was ist das genaue Baujahr (Erstzulassung)?")
        questions.append("Ist das Fahrzeug unfallfrei?")
        questions.append("Gibt es ein Serviceheft / Wartungshistorie?")
        if vd.get("mileage_km") and vd.get("year"):
            questions.append("Kann ich den Tacho bei einer Probefahrt sehen?")
    else:
        questions.append("Was ist der Grund für den Verkauf?")

    if analysis.get("image_count", 0) < 3:
        questions.append("Können Sie weitere Fotos schicken?")

    # Scam-related questions
    for f in scam.get("factors", []):
        if f["score"] < f["max"] * 0.4:
            if f["name"] == "Verkäufer-Profil":
                questions.append("Haben Sie Bewertungen von früheren Verkäufen?")

    return questions[:6]


if __name__ == "__main__":
    main()
