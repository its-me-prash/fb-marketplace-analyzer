"""
Market Price Comparator — searches the web for comparable prices.

Uses Google search to find market prices from autoscout24.de, mobile.de,
and other sources. Zero dependencies beyond Python stdlib.
"""

import re
import json
import urllib.request
import urllib.parse
import urllib.error
import ssl
import gzip
import io


def _fetch(url, timeout=15):
    """Simple HTTP GET."""
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,*/*;q=0.8",
        "Accept-Language": "de-DE,de;q=0.9,en;q=0.7",
        "Accept-Encoding": "gzip, deflate",
    }

    try:
        req = urllib.request.Request(url, headers=headers)
        handler = urllib.request.HTTPSHandler(context=ctx)
        opener = urllib.request.build_opener(handler)
        resp = opener.open(req, timeout=timeout)
        data = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            data = gzip.GzipFile(fileobj=io.BytesIO(data)).read()
        return data.decode("utf-8", errors="replace")
    except Exception as e:
        return None


def search_google(query, num_results=10):
    """Search Google and return list of {title, url, snippet}."""
    encoded = urllib.parse.quote(query)
    url = f"https://www.google.com/search?q={encoded}&num={num_results}&hl=de"

    html = _fetch(url)
    if not html:
        return []

    results = []

    # Extract search result blocks
    # Pattern matches Google's result divs
    for m in re.finditer(
        r'<a\s+href="(/url\?q=([^"&]+)[^"]*)"[^>]*>.*?'
        r'<h3[^>]*>(.*?)</h3>',
        html, re.DOTALL,
    ):
        raw_url = urllib.parse.unquote(m.group(2))
        title = re.sub(r'<[^>]+>', '', m.group(3)).strip()
        if raw_url.startswith("http") and not any(
            s in raw_url for s in ["google.com", "youtube.com", "facebook.com"]
        ):
            results.append({"title": title, "url": raw_url})

    # Fallback: try another pattern
    if not results:
        for m in re.finditer(
            r'<a\s+href="(https?://[^"]+)"[^>]*><h3[^>]*>(.*?)</h3>',
            html, re.DOTALL,
        ):
            url_found = m.group(1)
            title = re.sub(r'<[^>]+>', '', m.group(2)).strip()
            if not any(s in url_found for s in ["google.com", "youtube.com"]):
                results.append({"title": title, "url": url_found})

    # Extract snippets with prices
    prices_found = re.findall(
        r'(?:€|EUR)\s*(\d[\d.,]*)|(\d[\d.,]*)\s*(?:€|EUR)',
        html,
    )
    price_values = []
    for match in prices_found:
        val = match[0] or match[1]
        val = val.replace(".", "").replace(",", ".")
        try:
            p = float(val)
            if 100 < p < 500000:  # Reasonable range
                price_values.append(p)
        except ValueError:
            pass

    return results, price_values


def build_vehicle_query(analysis):
    """Build a search query for vehicle price comparison."""
    vd = analysis.get("vehicle_details", {})
    title = analysis.get("title", "")

    # Try to extract make and model from title
    parts = []

    # Common makes to detect
    makes = [
        "BMW", "Mercedes", "Audi", "VW", "Volkswagen", "Opel", "Ford",
        "Toyota", "Honda", "Porsche", "Tesla", "Hyundai", "Kia", "Mazda",
        "Nissan", "Volvo", "Seat", "Skoda", "Renault", "Peugeot",
        "Citroen", "Fiat", "Jeep", "Mini", "Dacia", "Suzuki", "Mitsubishi",
    ]
    for make in makes:
        if make.lower() in title.lower():
            parts.append(make)
            # Try to get model (word after make)
            m = re.search(
                rf'{make}\s+(\w+(?:\s+\w+)?)',
                title, re.IGNORECASE,
            )
            if m:
                model = m.group(1)
                # Don't include generic words as model
                if model.lower() not in ["baujahr", "automatik", "diesel", "benzin", "ps", "km"]:
                    parts.append(model)
            break

    if not parts:
        # Fallback: use first 3 words of title
        parts = title.split()[:3]

    # Add year if available
    year = vd.get("year")
    if year:
        parts.append(str(year))

    # Add fuel type
    fuel = vd.get("fuel_type")
    if fuel and fuel != "Petrol":
        parts.append(fuel)

    return " ".join(parts) + " Preis gebraucht"


def build_general_query(analysis):
    """Build a search query for general product price comparison."""
    title = analysis.get("title", "")
    # Use first 5 meaningful words
    words = [w for w in title.split() if len(w) > 2][:5]
    return " ".join(words) + " Preis gebraucht"


def compare_prices(analysis):
    """
    Search for market prices and compare with listing price.

    Returns dict with market data, comparison, and verdict.
    """
    category = analysis.get("category", "general")
    listing_price = analysis.get("price")

    if category == "vehicle":
        query = build_vehicle_query(analysis)
        sources_query = build_vehicle_query(analysis).replace("Preis gebraucht", "") + " autoscout24 OR mobile.de"
    else:
        query = build_general_query(analysis)
        sources_query = query

    # Search for prices
    results_general, prices_general = search_google(query)
    results_sources, prices_sources = search_google(sources_query)

    # Combine all found prices
    all_prices = list(set(prices_general + prices_sources))
    all_results = results_general + results_sources

    # Remove duplicates from results by URL
    seen_urls = set()
    unique_results = []
    for r in all_results:
        if r["url"] not in seen_urls:
            seen_urls.add(r["url"])
            unique_results.append(r)

    # Filter relevant sources
    relevant_sources = [
        r for r in unique_results
        if any(s in r["url"] for s in [
            "autoscout24", "mobile.de", "autouncle", "pkw.de",
            "heycar", "carwow", "autohero", "wirkaufendeinauto",
            "ebay-kleinanzeigen", "kleinanzeigen.de",
            "idealo", "geizhals", "billiger.de", "pricerunner",
        ])
    ]

    # Calculate market statistics
    comparison = {
        "query_used": query,
        "prices_found": sorted(all_prices),
        "price_count": len(all_prices),
        "relevant_sources": relevant_sources[:5],
        "all_sources": unique_results[:10],
    }

    if all_prices:
        comparison["market_min"] = min(all_prices)
        comparison["market_max"] = max(all_prices)
        comparison["market_avg"] = round(sum(all_prices) / len(all_prices))
        comparison["market_median"] = sorted(all_prices)[len(all_prices) // 2]

    # Compare with listing price
    if listing_price and all_prices:
        avg = comparison["market_avg"]
        diff_pct = round(((listing_price - avg) / avg) * 100, 1)
        comparison["listing_price"] = listing_price
        comparison["diff_percent"] = diff_pct

        if diff_pct < -30:
            comparison["verdict"] = "🔴 Deutlich unter Markt — Scam-Risiko oder Schnäppchen?"
            comparison["verdict_detail"] = (
                f"Preis ist {abs(diff_pct):.0f}% unter dem Marktdurchschnitt. "
                f"Entweder ein echtes Schnäppchen oder ein Warnsignal."
            )
        elif diff_pct < -15:
            comparison["verdict"] = "🟡 Unter Marktwert — guter Deal möglich"
            comparison["verdict_detail"] = (
                f"Preis liegt {abs(diff_pct):.0f}% unter dem Durchschnitt. "
                f"Verhandlungsspielraum prüfen."
            )
        elif diff_pct < 10:
            comparison["verdict"] = "🟢 Marktgerecht"
            comparison["verdict_detail"] = "Preis liegt im normalen Marktbereich."
        elif diff_pct < 25:
            comparison["verdict"] = "🟡 Leicht über Markt"
            comparison["verdict_detail"] = (
                f"Preis ist {diff_pct:.0f}% über dem Durchschnitt. "
                f"Verhandeln empfohlen."
            )
        else:
            comparison["verdict"] = "🔴 Deutlich über Markt — überteuert"
            comparison["verdict_detail"] = (
                f"Preis ist {diff_pct:.0f}% über dem Marktdurchschnitt."
            )
    elif listing_price:
        comparison["listing_price"] = listing_price
        comparison["verdict"] = "⚪ Kein Marktvergleich möglich"
        comparison["verdict_detail"] = "Keine Vergleichspreise gefunden."
    else:
        comparison["verdict"] = "⚪ Kein Preis angegeben"
        comparison["verdict_detail"] = "Listing hat keinen Preis — VB/Verhandlungsbasis."

    return comparison


def format_price_report(comparison):
    """Format price comparison as readable text."""
    lines = []
    lines.append("## 💰 Marktpreisvergleich")
    lines.append("")
    lines.append(f"**Suchbegriff:** {comparison['query_used']}")
    lines.append("")

    if comparison.get("prices_found"):
        lines.append(f"| Kennzahl | Wert |")
        lines.append(f"|----------|------|")
        if comparison.get("listing_price"):
            lines.append(f"| Angebotspreis | **{comparison['listing_price']:,.0f} €** |")
        lines.append(f"| Markt-Durchschnitt | {comparison['market_avg']:,.0f} € |")
        lines.append(f"| Markt-Median | {comparison['market_median']:,.0f} € |")
        lines.append(f"| Markt-Spanne | {comparison['market_min']:,.0f} – {comparison['market_max']:,.0f} € |")
        lines.append(f"| Vergleichspreise gefunden | {comparison['price_count']} |")
        if comparison.get("diff_percent") is not None:
            lines.append(f"| Abweichung | {comparison['diff_percent']:+.1f}% |")
        lines.append("")

    lines.append(f"**Bewertung:** {comparison['verdict']}")
    lines.append(f"> {comparison.get('verdict_detail', '')}")

    if comparison.get("relevant_sources"):
        lines.append("")
        lines.append("**Quellen:**")
        for s in comparison["relevant_sources"][:3]:
            lines.append(f"- [{s['title'][:60]}]({s['url']})")

    return "\n".join(lines)
