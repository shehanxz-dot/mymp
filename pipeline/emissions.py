"""Estimated flight and travel CO2e calculator using UK Government (DESNZ/DEFRA) factors.

Factors (kg CO2e per passenger-km, including radiative forcing):
- Domestic (< 500 km): 0.27258
- Short-haul international (500 - 3,700 km): Economy 0.18592, Business/First 0.27888
- Long-haul international (> 3,700 km): Economy 0.26128, Business 0.75771, First 1.04513
"""

from __future__ import annotations

import math
import re
from typing import Any

_LONDON_LAT = 51.5074
_LONDON_LON = -0.1278

# Official UK Gov DESNZ/DEFRA aviation emission factors (kg CO2e per passenger-km, with RF)
_DESNZ_DOMESTIC_KG_PER_KM = 0.27258
_DESNZ_SHORT_HAUL_ECONOMY = 0.18592
_DESNZ_SHORT_HAUL_PREMIUM = 0.27888
_DESNZ_LONG_HAUL_ECONOMY = 0.26128
_DESNZ_LONG_HAUL_BUSINESS = 0.75771
_DESNZ_LONG_HAUL_FIRST = 1.04513

_METHODOLOGY_LABEL = "Estimated CO2e (UK Gov DESNZ factors)"

# Representative city/country coordinates (lat, lon) for UK domestic & international routes
_DESTINATIONS: dict[str, tuple[float, float]] = {
    "edinburgh": (55.9533, -3.1883),
    "glasgow": (55.8642, -4.2518),
    "aberdeen": (57.1497, -2.0943),
    "inverness": (57.4778, -4.2247),
    "dundee": (56.4620, -2.9707),
    "belfast": (54.5973, -5.9301),
    "northern ireland": (54.5973, -5.9301),
    "derry": (54.9966, -7.3086),
    "newquay": (50.4155, -5.0737),
    "manchester": (53.4808, -2.2426),
    "newcastle": (54.9783, -1.6178),
    "brussels": (50.8503, 4.3517),
    "belgium": (50.8503, 4.3517),
    "paris": (48.8566, 2.3522),
    "france": (48.8566, 2.3522),
    "berlin": (52.5200, 13.4050),
    "germany": (52.5200, 13.4050),
    "dublin": (53.3498, -6.2603),
    "ireland": (53.3498, -6.2603),
    "madrid": (40.4168, -3.7038),
    "spain": (40.4168, -3.7038),
    "rome": (41.9028, 12.4964),
    "italy": (41.9028, 12.4964),
    "geneva": (46.2044, 6.1432),
    "switzerland": (46.2044, 6.1432),
    "warsaw": (52.2297, 21.0122),
    "poland": (52.2297, 21.0122),
    "kyiv": (50.4501, 30.5234),
    "ukraine": (50.4501, 30.5234),
    "jerusalem": (31.7683, 35.2137),
    "israel": (31.7683, 35.2137),
    "tel aviv": (32.0853, 34.7818),
    "doha": (25.2854, 51.5310),
    "qatar": (25.2854, 51.5310),
    "dubai": (25.2048, 55.2708),
    "abu dhabi": (24.4539, 54.3773),
    "united arab emirates": (24.4539, 54.3773),
    "riyadh": (24.7136, 46.6753),
    "saudi arabia": (24.7136, 46.6753),
    "washington": (38.9072, -77.0369),
    "new york": (40.7128, -74.0060),
    "united states": (38.9072, -77.0369),
    "usa": (38.9072, -77.0369),
    "ottawa": (45.4215, -75.6972),
    "canada": (45.4215, -75.6972),
    "delhi": (28.6139, 77.2090),
    "india": (28.6139, 77.2090),
    "islamabad": (33.6844, 73.0479),
    "pakistan": (33.6844, 73.0479),
    "beijing": (39.9042, 116.4074),
    "china": (39.9042, 116.4074),
    "taipei": (25.0330, 121.5654),
    "taiwan": (25.0330, 121.5654),
    "tokyo": (35.6762, 139.6503),
    "japan": (35.6762, 139.6503),
    "singapore": (1.3521, 103.8198),
    "sydney": (-33.8688, 151.2093),
    "australia": (-33.8688, 151.2093),
    "nairobi": (-1.2921, 36.8219),
    "kenya": (-1.2921, 36.8219),
    "lagos": (6.5244, 3.3792),
    "nigeria": (6.5244, 3.3792),
    "johannesburg": (-26.2041, 28.0473),
    "south africa": (-26.2041, 28.0473),
    "baku": (40.4093, 49.8671),
    "azerbaijan": (40.4093, 49.8671),
    "belem": (-1.4558, -48.4902),
    "brazil": (-15.7975, -47.8919),
}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _detect_cabin_class(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ("first class", "1st class", "first-class")):
        return "First Class"
    if any(k in low for k in ("business class", "club class", "club world", "upper class", "business")):
        return "Business"
    return "Economy"


def _detect_destination_km(text: str, mp_lat: float | None, mp_lon: float | None) -> tuple[float, str, bool]:
    low = text.lower()
    for dest_name, (lat, lon) in _DESTINATIONS.items():
        if re.search(rf"\b{re.escape(dest_name)}\b", low):
            km = _haversine_km(_LONDON_LAT, _LONDON_LON, lat, lon)
            is_domestic = km < 650.0 and dest_name in (
                "edinburgh", "glasgow", "aberdeen", "inverness", "dundee",
                "belfast", "northern ireland", "derry", "newquay", "manchester", "newcastle",
            )
            return km, dest_name.title(), is_domestic

    # Fallback to MP constituency distance from London for domestic IPSA air travel claims
    if mp_lat is not None and mp_lon is not None:
        km = max(350.0, _haversine_km(_LONDON_LAT, _LONDON_LON, mp_lat, mp_lon))
        return km, "UK Domestic (Constituency route)", True

    return 550.0, "Unspecified Domestic Route", True


def _desnz_factor(one_way_km: float, cabin_class: str, is_domestic: bool) -> float:
    if is_domestic or one_way_km < 500.0:
        return _DESNZ_DOMESTIC_KG_PER_KM
    if one_way_km <= 3700.0:
        return _DESNZ_SHORT_HAUL_PREMIUM if cabin_class in ("Business", "First Class") else _DESNZ_SHORT_HAUL_ECONOMY
    if cabin_class == "First Class":
        return _DESNZ_LONG_HAUL_FIRST
    if cabin_class == "Business":
        return _DESNZ_LONG_HAUL_BUSINESS
    return _DESNZ_LONG_HAUL_ECONOMY


def estimate_mp_emissions(
    mp: dict[str, Any],
    primary_claims: list[dict[str, Any]],
    interests: list[dict[str, Any]],
) -> dict[str, Any]:
    """Estimate aviation CO2e from IPSA air travel claims and overseas visit interests."""
    coords = mp.get("coordinates") or {}
    mp_lat = coords.get("latitude")
    mp_lon = coords.get("longitude")

    trips: list[dict[str, Any]] = []

    # 1. IPSA Travel & Transport air travel claims (primary year)
    for c in primary_claims:
        cat = (c.get("ipsa_category") or "").lower()
        ct = (c.get("cost_type") or "").lower()
        if cat != "mp travel" or not any(tok in ct for tok in ("air", "flight")):
            continue
        text = " ".join(
            str(c.get(k) or "")
            for k in ("short_description", "details", "from_location", "to_location", "travel_mode", "journey_type")
        )
        cabin = _detect_cabin_class(text)
        one_way_km, route_label, is_domestic = _detect_destination_km(text, mp_lat, mp_lon)
        is_return = "single" not in text.lower() and "one-way" not in text.lower()
        distance_km = one_way_km * (2.0 if is_return else 1.0)
        factor = _desnz_factor(one_way_km, cabin, is_domestic)
        kg_co2e = round(distance_km * factor, 1)
        trips.append(
            {
                "source": "IPSA MP Travel",
                "financial_year": c.get("financial_year"),
                "date": c.get("date"),
                "route": route_label,
                "cabin_class": cabin,
                "estimated_km": round(distance_km, 1),
                "factor_kg_per_pkm": factor,
                "estimated_kg_co2e": kg_co2e,
                "source_url": c.get("source_url"),
            }
        )

    # 2. Register of Interests overseas visits (category 4 / 'Visits outside the UK')
    for it in interests:
        cat_l = (it.get("category_name") or "").lower()
        summary = it.get("summary") or ""
        if "visits outside" not in cat_l and "flight" not in summary.lower():
            continue
        if it.get("is_parent_container"):
            continue
        cabin = _detect_cabin_class(summary)
        one_way_km, route_label, is_domestic = _detect_destination_km(summary, mp_lat, mp_lon)
        if route_label.startswith("UK Domestic") or route_label.startswith("Unspecified"):
            # Unspecified overseas destination fallback: short-haul European benchmark (1,200 km each way)
            one_way_km = 1200.0
            route_label = "Overseas Visit (Destination unparsed)"
            is_domestic = False
        distance_km = one_way_km * 2.0  # Overseas visits are return journeys
        factor = _desnz_factor(one_way_km, cabin, is_domestic)
        kg_co2e = round(distance_km * factor, 1)
        trips.append(
            {
                "source": "Register of Interests (Visits outside the UK)",
                "financial_year": (it.get("registration_date") or "")[:4] or "Active Register",
                "date": it.get("registration_date"),
                "route": route_label,
                "cabin_class": cabin,
                "estimated_km": round(distance_km, 1),
                "factor_kg_per_pkm": factor,
                "estimated_kg_co2e": kg_co2e,
                "source_url": it.get("source_url"),
            }
        )

    total_kg = round(sum(t["estimated_kg_co2e"] for t in trips), 1)
    total_tonnes = round(total_kg / 1000.0, 3)

    return {
        "methodology_label": _METHODOLOGY_LABEL,
        "total_kg_co2e": total_kg,
        "total_tonnes_co2e": total_tonnes,
        "flight_count": len(trips),
        "high_flight_co2": total_kg >= 1000.0,
        "trips": trips,
    }
