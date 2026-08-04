"""
Listing analyzer — category detection, vehicle detail extraction, price parsing.
"""

import re
import time


def detect_category(listing):
    title = (listing.get("title") or "").lower()
    desc = (listing.get("description") or "").lower()
    cat_field = (listing.get("category") or "").lower()
    combined = f"{title} {desc} {cat_field}"

    # Exclude false positives before vehicle check
    false_vehicle = ["kinderwagen", "bollerwagen", "handwagen", "leiterwagen", "rollwagen"]
    is_false_vehicle = any(w in combined for w in false_vehicle)

    vehicle_words = [
        "auto", "car", "wagen", "fahrzeug", "pkw", "suv", "kombi", "limousine",
        "bmw", "mercedes", "audi", "volkswagen", "vw", "opel", "ford", "toyota",
        "honda", "porsche", "tesla", "hyundai", "kia", "mazda", "nissan", "volvo",
        "seat", "skoda", "renault", "peugeot", "citroen", "fiat", "jeep", "mini",
        "km", "ps", "ccm", "tüv", "hubraum", "getriebe", "automatik", "schaltung",
        "diesel", "benzin", "hybrid", "elektro", "mileage", "horsepower", "engine",
        "transmission", "motorcycle", "motorrad", "truck", "lkw", "van",
        "transporter", "cabrio", "coupe", "sedan", "hatchback", "convertible",
    ]
    if any(w in combined for w in vehicle_words) and not is_false_vehicle:
        return "vehicle"

    if any(w in combined for w in [
        "iphone", "samsung", "laptop", "computer", "tablet", "ipad", "macbook",
        "playstation", "xbox", "nintendo", "tv", "fernseher", "monitor",
        "smartphone", "handy", "konsole", "kamera", "camera",
    ]):
        return "electronics"

    if any(w in combined for w in [
        "sofa", "couch", "tisch", "table", "stuhl", "chair", "schrank",
        "bett", "bed", "regal", "shelf", "kommode", "lampe", "möbel", "furniture",
    ]):
        return "furniture"

    if any(w in combined for w in [
        "wohnung", "apartment", "haus", "house", "zimmer", "room", "miete",
        "rent", "immobilie", "real estate", "qm", "m²",
    ]):
        return "real_estate"

    return "general"


_TRANSMISSION_MAP = {
    "AUTOMATIC": "Automatic",
    "MANUAL": "Manual",
    "CVT": "Automatic",
    "DUAL_CLUTCH": "Automatic",
}

_FUEL_MAP = {
    "DIESEL": "Diesel",
    "GASOLINE": "Petrol",
    "PETROL": "Petrol",
    "HYBRID": "Hybrid",
    "PLUG_IN_HYBRID": "Plug-in Hybrid",
    "ELECTRIC": "Electric",
    "LPG": "LPG",
    "CNG": "CNG",
    "FLEX": "Flex-Fuel",
}


def _details_from_structured(vehicle):
    """Map Facebook's structured vehicle fields onto our detail keys.

    These come from the seller's dropdown selections rather than free text, so
    they are preferred over anything parsed out of the description.
    """
    details = {}
    if not isinstance(vehicle, dict):
        return details

    odometer = vehicle.get("odometer_value")
    if odometer is not None:
        try:
            value = int(odometer)
            if str(vehicle.get("odometer_unit") or "").upper().startswith("MILE"):
                value = int(value * 1.609344)
            details["mileage_km"] = value
        except (TypeError, ValueError):
            pass

    transmission = str(vehicle.get("transmission_raw") or "").upper()
    if transmission in _TRANSMISSION_MAP:
        details["transmission"] = _TRANSMISSION_MAP[transmission]

    fuel = str(vehicle.get("fuel_type_raw") or "").upper()
    if fuel in _FUEL_MAP:
        details["fuel_type"] = _FUEL_MAP[fuel]

    for source, target in (
        ("make", "make"),
        ("model", "model"),
        ("trim", "trim"),
        ("exterior_color", "color"),
        ("number_of_owners", "number_of_owners"),
        ("seller_type", "seller_type"),
        ("title_status", "title_status"),
    ):
        if vehicle.get(source):
            details[target] = vehicle[source]

    return details


def extract_vehicle_details(listing):
    title = listing.get("title") or ""
    desc = listing.get("description") or ""
    combined = f"{title}\n{desc}"
    details = {}

    # Year
    m = re.search(r'\b(19[5-9]\d|20[0-2]\d)\b', combined)
    if m:
        details["year"] = int(m.group())

    # Mileage
    for pat in [r'(\d[\d.,]*)\s*km', r'(\d[\d.,]*)\s*miles?']:
        m = re.search(pat, combined, re.IGNORECASE)
        if m:
            km_str = m.group(1).replace(".", "").replace(",", "")
            try:
                details["mileage_km"] = int(km_str)
            except ValueError:
                pass
            break

    # Horsepower
    m = re.search(r'(\d+)\s*(?:ps|hp|bhp|cv)', combined, re.IGNORECASE)
    if m:
        details["horsepower"] = int(m.group(1))
    m = re.search(r'(\d+)\s*kw', combined, re.IGNORECASE)
    if m:
        details["kw"] = int(m.group(1))

    # Fuel
    fuels = {
        "diesel": "Diesel", "benzin": "Petrol", "petrol": "Petrol",
        "hybrid": "Hybrid", "plug-in": "Plug-in Hybrid",
        "elektro": "Electric", "electric": "Electric",
        "lpg": "LPG", "cng": "CNG",
    }
    for kw, val in fuels.items():
        if kw in combined.lower():
            details["fuel_type"] = val
            break

    # Transmission
    if any(w in combined.lower() for w in ["automatik", "automatic", "dsg", "dct", "tiptronic", "cvt"]):
        details["transmission"] = "Automatic"
    elif any(w in combined.lower() for w in ["schaltung", "manual", "schaltgetriebe"]):
        details["transmission"] = "Manual"

    # TÜV
    for pat in [
        r'tüv\s*(?:neu\s+)?(?:bis\s*)?(\d{1,2})[./](\d{2,4})',
        r'hau?ptuntersuchung\s*(?:bis\s*)?(\d{1,2})[./](\d{2,4})',
    ]:
        m = re.search(pat, combined, re.IGNORECASE)
        if m:
            month, year = m.group(1), m.group(2)
            if len(year) == 2:
                year = "20" + year
            details["tuev_until"] = f"{month}/{year}"
            break

    # Color
    colors = {
        "schwarz": "Black", "weiß": "White", "weiss": "White",
        "silber": "Silver", "grau": "Grey", "rot": "Red",
        "blau": "Blue", "grün": "Green", "gelb": "Yellow",
        "braun": "Brown", "orange": "Orange", "gold": "Gold",
        "beige": "Beige", "anthrazit": "Anthracite",
        "black": "Black", "white": "White", "silver": "Silver",
        "red": "Red", "blue": "Blue", "green": "Green", "grey": "Grey",
    }
    for de, en in colors.items():
        if de in combined.lower():
            details["color"] = en
            break

    # Structured fields from the listing payload override the text guesses.
    details.update(_details_from_structured(listing.get("vehicle")))

    return details


def parse_price(price_raw):
    """Parse European + US price formats. Returns (float|None, str)."""
    if price_raw is None:
        return None, "EUR"

    if isinstance(price_raw, (int, float)):
        return float(price_raw), "EUR"

    raw = str(price_raw)

    # Detect currency
    currency = "EUR"
    if "$" in raw or "USD" in raw:
        currency = "USD"
    elif "£" in raw or "GBP" in raw:
        currency = "GBP"
    elif "CHF" in raw:
        currency = "CHF"

    clean = re.sub(r'[^\d.,]', '', raw)
    if not clean:
        return None, currency

    try:
        has_dot = "." in clean
        has_comma = "," in clean

        if has_dot and has_comma:
            if clean.rfind(",") > clean.rfind("."):
                clean = clean.replace(".", "").replace(",", ".")
            else:
                clean = clean.replace(",", "")
        elif has_dot and not has_comma:
            parts = clean.split(".")
            if len(parts) == 2 and len(parts[1]) == 3:
                clean = clean.replace(".", "")
            elif len(parts) > 2:
                clean = clean.replace(".", "")
        elif has_comma and not has_dot:
            parts = clean.split(",")
            if len(parts) == 2 and len(parts[1]) == 3:
                clean = clean.replace(",", "")
            elif len(parts) > 2:
                clean = clean.replace(",", "")
            else:
                clean = clean.replace(",", ".")

        return float(clean), currency
    except (ValueError, IndexError):
        return None, currency


def analyze(listing):
    """Full analysis of a single listing. Returns analysis dict."""
    category = detect_category(listing)

    price_num, currency = parse_price(
        listing.get("price") or listing.get("priceAmount")
    )

    location = listing.get("location") or ""
    if isinstance(location, dict):
        location = location.get("city") or location.get("name") or str(location)

    vehicle_details = extract_vehicle_details(listing) if category == "vehicle" else {}

    result = {
        "title": listing.get("title") or "Unknown",
        "category": category,
        "price": price_num,
        "currency": currency,
        "location": location,
        "description": listing.get("description") or "",
        "seller": listing.get("seller") or "",
        "seller_joined": listing.get("seller_joined") or "",
        "image_count": listing.get("image_count") or len(
            listing.get("image_urls") or listing.get("images") or []
        ),
        "vehicle_details": vehicle_details,
        "url": listing.get("url") or "",
    }

    # Availability and listing age, when the payload carried them.
    if listing.get("is_sold") is not None:
        result["is_sold"] = listing["is_sold"]
    if listing.get("is_pending") is not None:
        result["is_pending"] = listing["is_pending"]

    created = listing.get("creation_time")
    if created:
        try:
            age_days = int((time.time() - int(created)) / 86400)
            if age_days >= 0:
                result["listing_age_days"] = age_days
        except (TypeError, ValueError):
            pass

    for key in ("postal_code", "latitude", "longitude", "condition"):
        if listing.get(key) is not None:
            result[key] = listing[key]

    return result
