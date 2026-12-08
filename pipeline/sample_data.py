"""Realistic sample and fallback data for the MP Transparency Tracker.

Provides out-of-the-box fallback MP profiles, constituency coordinates,
IPSA CSV expense rows (using exact IPSA headers), and Register of
Members' Financial Interests records when external APIs or publications
are unreachable or change URLs.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from .config import DEFAULT_SAMPLE_CSV_PATH, IPSA_CSV_HEADERS

# Accurate UK constituency coordinates (latitude, longitude, representative postcode)
CONSTITUENCY_COORDS_FALLBACK: dict[str, dict[str, Any]] = {
    # London (<= 16 miles from Westminster)
    "Cities of London and Westminster": {"latitude": 51.5074, "longitude": -0.1278, "postcode": "SW1A 2AA"},
    "Hackney South and Shoreditch": {"latitude": 51.5318, "longitude": -0.0604, "postcode": "E8 3RH"},
    "Richmond Park": {"latitude": 51.4525, "longitude": -0.2784, "postcode": "TW9 1DN"},
    "Croydon South": {"latitude": 51.3372, "longitude": -0.1045, "postcode": "CR8 2LN"},
    "Holborn and St Pancras": {"latitude": 51.5311, "longitude": -0.1337, "postcode": "NW1 1NH"},
    "Islington North": {"latitude": 51.5642, "longitude": -0.1095, "postcode": "N7 7AJ"},
    # Under 100 Miles
    "Brighton Pavilion": {"latitude": 50.8225, "longitude": -0.1372, "postcode": "BN1 1EE"},
    "Oxford West and Abingdon": {"latitude": 51.7160, "longitude": -1.2738, "postcode": "OX14 3HJ"},
    "Cambridge": {"latitude": 52.2053, "longitude": 0.1218, "postcode": "CB2 3QJ"},
    "Portsmouth South": {"latitude": 50.7897, "longitude": -1.0853, "postcode": "PO5 3AA"},
    "Reading Central": {"latitude": 51.4543, "longitude": -0.9781, "postcode": "RG1 1JX"},
    "Canterbury": {"latitude": 51.2802, "longitude": 1.0789, "postcode": "CT1 2JE"},
    # 100–250 Miles
    "Bristol Central": {"latitude": 51.4545, "longitude": -2.5879, "postcode": "BS1 5TR"},
    "Manchester Central": {"latitude": 53.4808, "longitude": -2.2426, "postcode": "M2 5DB"},
    "Leeds Central and Headingley": {"latitude": 53.8008, "longitude": -1.5491, "postcode": "LS1 1UR"},
    "Birmingham Edgbaston": {"latitude": 52.4631, "longitude": -1.9228, "postcode": "B15 2TT"},
    "Sheffield Central": {"latitude": 53.3811, "longitude": -1.4701, "postcode": "S1 2HH"},
    "Cardiff West": {"latitude": 51.4856, "longitude": -3.2294, "postcode": "CF5 2QR"},
    "Liverpool Riverside": {"latitude": 53.4084, "longitude": -2.9916, "postcode": "L3 1DP"},
    # 250+ Miles
    "Edinburgh South": {"latitude": 55.9219, "longitude": -3.1753, "postcode": "EH9 3DW"},
    "Glasgow North": {"latitude": 55.8756, "longitude": -4.2875, "postcode": "G12 8QQ"},
    "Aberdeen South": {"latitude": 57.1180, "longitude": -2.1190, "postcode": "AB10 7QA"},
    "Belfast South and Mid Down": {"latitude": 54.5784, "longitude": -5.9245, "postcode": "BT7 1NN"},
    "Inverness, Skye and West Ross-shire": {"latitude": 57.4778, "longitude": -4.2247, "postcode": "IV1 1AA"},
    "St Ives": {"latitude": 50.2130, "longitude": -5.4806, "postcode": "TR26 2DS"},
}


SAMPLE_MPS: list[dict[str, Any]] = [
    # --- London band (4 MPs) ---
    {
        "member_id": 9101,
        "name": "Eleanor Vance",
        "party": "Labour",
        "party_abbreviation": "Lab",
        "constituency": "Hackney South and Shoreditch",
        "constituency_id": 3512,
        "postcode": "E8 3RH",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9101/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9101/contact",
    },
    {
        "member_id": 9102,
        "name": "Julian Sterling",
        "party": "Conservative",
        "party_abbreviation": "Con",
        "constituency": "Cities of London and Westminster",
        "constituency_id": 3421,
        "postcode": "SW1A 2AA",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9102/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9102/contact",
    },
    {
        "member_id": 9103,
        "name": "Priya Patel-Khan",
        "party": "Liberal Democrat",
        "party_abbreviation": "LD",
        "constituency": "Richmond Park",
        "constituency_id": 3710,
        "postcode": "TW9 1DN",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9103/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9103/contact",
    },
    {
        "member_id": 9104,
        "name": "Marcus Thorne",
        "party": "Conservative",
        "party_abbreviation": "Con",
        "constituency": "Croydon South",
        "constituency_id": 3439,
        "postcode": "CR8 2LN",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9104/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9104/contact",
    },
    # --- Under 100 Miles band (4 MPs) ---
    {
        "member_id": 9201,
        "name": "claire Whitmore",
        "party": "Green Party",
        "party_abbreviation": "Green",
        "constituency": "Brighton Pavilion",
        "constituency_id": 3371,
        "postcode": "BN1 1EE",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9201/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9201/contact",
    },
    {
        "member_id": 9202,
        "name": "Oliver Bennett",
        "party": "Liberal Democrat",
        "party_abbreviation": "LD",
        "constituency": "Oxford West and Abingdon",
        "constituency_id": 3678,
        "postcode": "OX14 3HJ",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9202/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9202/contact",
    },
    {
        "member_id": 9203,
        "name": "Nadia Al-Mansoor",
        "party": "Labour",
        "party_abbreviation": "Lab",
        "constituency": "Cambridge",
        "constituency_id": 3392,
        "postcode": "CB2 3QJ",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9203/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9203/contact",
    },
    {
        "member_id": 9204,
        "name": "Dominic Ashworth",
        "party": "Conservative",
        "party_abbreviation": "Con",
        "constituency": "Portsmouth South",
        "constituency_id": 3695,
        "postcode": "PO5 3AA",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9204/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9204/contact",
    },
    # --- 100–250 Miles band (4 MPs) ---
    {
        "member_id": 9301,
        "name": "Hannah Gallagher",
        "party": "Labour",
        "party_abbreviation": "Lab",
        "constituency": "Manchester Central",
        "constituency_id": 3601,
        "postcode": "M2 5DB",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9301/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9301/contact",
    },
    {
        "member_id": 9302,
        "name": "Gareth Llewellyn",
        "party": "Labour",
        "party_abbreviation": "Lab",
        "constituency": "Cardiff West",
        "constituency_id": 3398,
        "postcode": "CF5 2QR",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9302/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9302/contact",
    },
    {
        "member_id": 9303,
        "name": "Victoria Hargreaves",
        "party": "Conservative",
        "party_abbreviation": "Con",
        "constituency": "Birmingham Edgbaston",
        "constituency_id": 3340,
        "postcode": "B15 2TT",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9303/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9303/contact",
    },
    {
        "member_id": 9304,
        "name": "Tariq Mahmood",
        "party": "Labour",
        "party_abbreviation": "Lab",
        "constituency": "Leeds Central and Headingley",
        "constituency_id": 3570,
        "postcode": "LS1 1UR",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9304/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9304/contact",
    },
    # --- 250+ Miles band (4 MPs) ---
    {
        "member_id": 9401,
        "name": "Callum MacLeod",
        "party": "Scottish National Party",
        "party_abbreviation": "SNP",
        "constituency": "Glasgow North",
        "constituency_id": 3495,
        "postcode": "G12 8QQ",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9401/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9401/contact",
    },
    {
        "member_id": 9402,
        "name": "Fiona Campbell",
        "party": "Labour",
        "party_abbreviation": "Lab",
        "constituency": "Edinburgh South",
        "constituency_id": 3466,
        "postcode": "EH9 3DW",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9402/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9402/contact",
    },
    {
        "member_id": 9403,
        "name": "Alistair Fraser",
        "party": "Scottish National Party",
        "party_abbreviation": "SNP",
        "constituency": "Aberdeen South",
        "constituency_id": 3302,
        "postcode": "AB10 7QA",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9403/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9403/contact",
    },
    {
        "member_id": 9404,
        "name": "Sinead O'Connor-Bell",
        "party": "SDLP",
        "party_abbreviation": "SDLP",
        "constituency": "Belfast South and Mid Down",
        "constituency_id": 3331,
        "postcode": "BT7 1NN",
        "thumbnail_url": "https://members-api.parliament.uk/api/Members/9404/Thumbnail",
        "profile_url": "https://members.parliament.uk/member/9404/contact",
    },
]
# Fix casing typo cleanly
SAMPLE_MPS[4]["name"] = "Claire Whitmore"


def _ipsa_row(
    mp_name: str,
    constituency: str,
    category: str,
    expense_type: str,
    short_description: str,
    details: str,
    date: str,
    claimed: str,
    paid: str,
    source_url: str,
) -> dict[str, str]:
    return {
        "MP's Name": mp_name,
        "Constituency": constituency,
        "Category": category,
        "Expense Type": expense_type,
        "Short Description": short_description,
        "Details": details,
        "Date": date,
        "Amount Claimed": claimed,
        "Amount Paid": paid,
        "Source URL": source_url,
    }


_IPSA_PUB = "https://www.theipsa.org.uk/mp-staffing-business-costs/annual-publications"

SAMPLE_IPSA_EXPENSES: list[dict[str, str]] = [
    # --- London MPs ---
    _ipsa_row("Eleanor Vance", "Hackney South and Shoreditch", "Office Costs", "Office Rent", "Constituency office lease", "Quarterly rent for Hackney constituency surgery office", "2025-04-15", "3200.00", "3200.00", f"{_IPSA_PUB}#hackney-01"),
    _ipsa_row("Eleanor Vance", "Hackney South and Shoreditch", "Office Costs", "Stationery", "Printed envelopes and paper", "Bulk A4 paper and franked stationery for constituent mail", "2025-05-08", "240.50", "240.50", f"{_IPSA_PUB}#hackney-02"),
    _ipsa_row("Eleanor Vance", "Hackney South and Shoreditch", "Travel", "Public Transport", "TfL Oyster travel", "Zone 1-3 parliamentary constituency travel pass", "2025-06-01", "185.00", "185.00", f"{_IPSA_PUB}#hackney-03"),
    _ipsa_row("Eleanor Vance", "Hackney South and Shoreditch", "Staffing", "Payroll", "Caseworker & office manager salaries", "Annualised quarterly constituency and Westminster staffing payroll", "2025-06-30", "48500.00", "48500.00", f"{_IPSA_PUB}#hackney-04"),

    _ipsa_row("Julian Sterling", "Cities of London and Westminster", "Office Costs", "IT & Software", "Media monitoring & laptop suite", "Parliamentary media analytics subscription and workstation hardware", "2025-04-20", "2950.00", "2950.00", f"{_IPSA_PUB}#westminster-01"),
    _ipsa_row("Julian Sterling", "Cities of London and Westminster", "Office Costs", "Broadcasting", "TV Licence", "Annual TV Licence for Westminster parliamentary office", "2025-05-12", "169.50", "169.50", f"{_IPSA_PUB}#westminster-02"),
    _ipsa_row("Julian Sterling", "Cities of London and Westminster", "Office Costs", "Utilities", "Electricity and heating bill", "Quarterly energy and electricity supply for constituency office", "2025-06-14", "1850.00", "1850.00", f"{_IPSA_PUB}#westminster-03"),
    _ipsa_row("Julian Sterling", "Cities of London and Westminster", "Travel", "Taxis", "Late night taxi claims", "Late-sitting parliamentary taxis within central London", "2025-07-02", "1420.00", "1420.00", f"{_IPSA_PUB}#westminster-04"),
    _ipsa_row("Julian Sterling", "Cities of London and Westminster", "Staffing", "Payroll", "Senior parliamentary researcher salaries", "Quarterly staffing payroll costs", "2025-06-30", "51200.00", "51200.00", f"{_IPSA_PUB}#westminster-05"),

    _ipsa_row("Priya Patel-Khan", "Richmond Park", "Office Costs", "Office Rent", "Constituency hub lease", "Monthly rent for Richmond constituent advice centre", "2025-04-10", "2800.00", "2800.00", f"{_IPSA_PUB}#richmond-01"),
    _ipsa_row("Priya Patel-Khan", "Richmond Park", "Office Costs", "Telecoms", "Broadband and VoIP phone line", "High-speed broadband and office telephony", "2025-05-18", "310.00", "310.00", f"{_IPSA_PUB}#richmond-02"),
    _ipsa_row("Priya Patel-Khan", "Richmond Park", "Travel", "Rail", "South Western Railway travel", "Standard class rail between Richmond and Waterloo", "2025-06-09", "260.00", "260.00", f"{_IPSA_PUB}#richmond-03"),
    _ipsa_row("Priya Patel-Khan", "Richmond Park", "Staffing", "Payroll", "Constituency caseworker salaries", "Quarterly staff payroll", "2025-06-30", "44100.00", "44100.00", f"{_IPSA_PUB}#richmond-04"),

    _ipsa_row("Marcus Thorne", "Croydon South", "Office Costs", "Office Rent", "Purley office lease", "Quarterly rent for Croydon South office", "2025-04-14", "4100.00", "4100.00", f"{_IPSA_PUB}#croydon-01"),
    _ipsa_row("Marcus Thorne", "Croydon South", "Travel", "Mileage", "Constituency car mileage", "Mileage and parking across Croydon South wards", "2025-05-22", "890.00", "890.00", f"{_IPSA_PUB}#croydon-02"),
    _ipsa_row("Marcus Thorne", "Croydon South", "Staffing", "Payroll", "Staffing payroll", "Quarterly staffing costs", "2025-06-30", "46800.00", "46800.00", f"{_IPSA_PUB}#croydon-03"),

    # --- Under 100 Miles MPs ---
    _ipsa_row("Claire Whitmore", "Brighton Pavilion", "Travel", "Rail", "Standard rail Brighton-London", "Off-peak standard class rail season ticket", "2025-04-05", "1850.00", "1850.00", f"{_IPSA_PUB}#brighton-01"),
    _ipsa_row("Claire Whitmore", "Brighton Pavilion", "Accommodation", "Rent", "London flat rent", "Monthly rent for 1-bed Westminster flat", "2025-05-01", "2200.00", "2200.00", f"{_IPSA_PUB}#brighton-02"),
    _ipsa_row("Claire Whitmore", "Brighton Pavilion", "Office Costs", "Stationery", "Recycled paper & ink", "Printer toner and stationery for casework", "2025-06-03", "195.00", "195.00", f"{_IPSA_PUB}#brighton-03"),
    _ipsa_row("Claire Whitmore", "Brighton Pavilion", "Staffing", "Payroll", "Casework team payroll", "Quarterly staffing costs", "2025-06-30", "43200.00", "43200.00", f"{_IPSA_PUB}#brighton-04"),

    _ipsa_row("Oliver Bennett", "Oxford West and Abingdon", "Travel", "Rail", "Oxford-Paddington rail", "Standard return rail tickets for parliamentary sittings", "2025-04-18", "1620.00", "1620.00", f"{_IPSA_PUB}#oxford-01"),
    _ipsa_row("Oliver Bennett", "Oxford West and Abingdon", "Accommodation", "Hotel", "Westminster hotel stays", "Overnight hotel accommodation during late votes", "2025-05-19", "2450.00", "2450.00", f"{_IPSA_PUB}#oxford-02"),
    _ipsa_row("Oliver Bennett", "Oxford West and Abingdon", "Subsistence", "Evening Meals", "Parliamentary sitting meals", "Evening subsistence during late-night Commons debates", "2025-06-11", "340.00", "340.00", f"{_IPSA_PUB}#oxford-03"),
    _ipsa_row("Oliver Bennett", "Oxford West and Abingdon", "Staffing", "Payroll", "Staffing payroll", "Quarterly staff payroll", "2025-06-30", "45900.00", "45900.00", f"{_IPSA_PUB}#oxford-04"),

    _ipsa_row("Nadia Al-Mansoor", "Cambridge", "Travel", "Rail", "Cambridge-Kings Cross rail", "Standard class rail travel for Commons attendance", "2025-04-12", "1490.00", "1490.00", f"{_IPSA_PUB}#cambridge-01"),
    _ipsa_row("Nadia Al-Mansoor", "Cambridge", "Accommodation", "Rent", "London accommodation rent", "Two months London flat rent", "2025-05-01", "4400.00", "4400.00", f"{_IPSA_PUB}#cambridge-02"),
    _ipsa_row("Nadia Al-Mansoor", "Cambridge", "Accommodation", "Utilities", "Gas and electricity bill", "Quarterly energy and utility charges for London flat", "2025-06-10", "680.00", "680.00", f"{_IPSA_PUB}#cambridge-03"),
    _ipsa_row("Nadia Al-Mansoor", "Cambridge", "Office Costs", "IT & Telecoms", "Website hosting and broadband", "Constituency website maintenance and office fibre", "2025-06-21", "420.00", "420.00", f"{_IPSA_PUB}#cambridge-04"),
    _ipsa_row("Nadia Al-Mansoor", "Cambridge", "Staffing", "Payroll", "Casework & parliamentary staff", "Quarterly payroll", "2025-06-30", "47500.00", "47500.00", f"{_IPSA_PUB}#cambridge-05"),

    _ipsa_row("Dominic Ashworth", "Portsmouth South", "Travel", "Rail", "First Class Rail", "First class rail tickets Portsmouth to Waterloo", "2025-04-25", "3890.00", "3890.00", f"{_IPSA_PUB}#portsmouth-01"),
    _ipsa_row("Dominic Ashworth", "Portsmouth South", "Accommodation", "Rent", "Central London apartment", "Quarterly Westminster serviced apartment rent", "2025-05-01", "7200.00", "7200.00", f"{_IPSA_PUB}#portsmouth-02"),
    _ipsa_row("Dominic Ashworth", "Portsmouth South", "Accommodation", "TV Licence", "Annual TV Licence", "TV Licence for London residence", "2025-05-15", "169.50", "169.50", f"{_IPSA_PUB}#portsmouth-03"),
    _ipsa_row("Dominic Ashworth", "Portsmouth South", "Subsistence", "Meals", "Working lunches and dinners", "Subsistence claims while away from constituency", "2025-06-19", "980.00", "980.00", f"{_IPSA_PUB}#portsmouth-04"),
    _ipsa_row("Dominic Ashworth", "Portsmouth South", "Staffing", "Payroll", "Staff salaries", "Quarterly staffing payroll", "2025-06-30", "46200.00", "46200.00", f"{_IPSA_PUB}#portsmouth-05"),

    # --- 100–250 Miles MPs ---
    _ipsa_row("Hannah Gallagher", "Manchester Central", "Travel", "Rail", "Manchester-Euston standard rail", "Standard class rail travel between Manchester and London", "2025-04-08", "2850.00", "2850.00", f"{_IPSA_PUB}#manchester-01"),
    _ipsa_row("Hannah Gallagher", "Manchester Central", "Accommodation", "Rent", "London accommodation", "Quarterly rent for Westminster flat", "2025-05-01", "6100.00", "6100.00", f"{_IPSA_PUB}#manchester-02"),
    _ipsa_row("Hannah Gallagher", "Manchester Central", "Office Costs", "Office Rent", "Manchester surgery office", "Constituency office rent", "2025-06-01", "2600.00", "2600.00", f"{_IPSA_PUB}#manchester-03"),
    _ipsa_row("Hannah Gallagher", "Manchester Central", "Staffing", "Payroll", "Staff salaries", "Quarterly payroll", "2025-06-30", "52000.00", "52000.00", f"{_IPSA_PUB}#manchester-04"),

    _ipsa_row("Gareth Llewellyn", "Cardiff West", "Travel", "Rail", "Cardiff-Paddington rail", "Standard rail tickets between Cardiff and London", "2025-04-11", "2400.00", "2400.00", f"{_IPSA_PUB}#cardiff-01"),
    _ipsa_row("Gareth Llewellyn", "Cardiff West", "Accommodation", "Rent", "London flat rent", "Quarterly rent for London accommodation", "2025-05-01", "5850.00", "5850.00", f"{_IPSA_PUB}#cardiff-02"),
    _ipsa_row("Gareth Llewellyn", "Cardiff West", "Accommodation", "Utilities", "Heating & electricity", "Gas and electricity utility bills for London flat", "2025-06-05", "520.00", "520.00", f"{_IPSA_PUB}#cardiff-03"),
    _ipsa_row("Gareth Llewellyn", "Cardiff West", "Subsistence", "Evening Meals", "Subsistence claims", "Parliamentary overnight subsistence", "2025-06-22", "610.00", "610.00", f"{_IPSA_PUB}#cardiff-04"),
    _ipsa_row("Gareth Llewellyn", "Cardiff West", "Staffing", "Payroll", "Constituency staff payroll", "Quarterly staffing costs", "2025-06-30", "49100.00", "49100.00", f"{_IPSA_PUB}#cardiff-05"),

    _ipsa_row("Victoria Hargreaves", "Birmingham Edgbaston", "Travel", "Rail", "First Class Rail", "First class rail upgrades Birmingham to Euston", "2025-04-19", "4650.00", "4650.00", f"{_IPSA_PUB}#birmingham-01"),
    _ipsa_row("Victoria Hargreaves", "Birmingham Edgbaston", "Accommodation", "Hotel", "Luxury Westminster hotels", "Boutique hotel accommodation during parliamentary weeks", "2025-05-14", "9400.00", "9400.00", f"{_IPSA_PUB}#birmingham-02"),
    _ipsa_row("Victoria Hargreaves", "Birmingham Edgbaston", "Office Costs", "IT & Media", "Video editing & PR media kit", "Camera gear, streaming software, and media production", "2025-06-02", "2300.00", "2300.00", f"{_IPSA_PUB}#birmingham-03"),
    _ipsa_row("Victoria Hargreaves", "Birmingham Edgbaston", "Subsistence", "Meals", "Dining & subsistence", "Meals while on parliamentary business", "2025-06-25", "1450.00", "1450.00", f"{_IPSA_PUB}#birmingham-04"),
    _ipsa_row("Victoria Hargreaves", "Birmingham Edgbaston", "Staffing", "Payroll", "Staffing payroll", "Quarterly staff salaries", "2025-06-30", "50300.00", "50300.00", f"{_IPSA_PUB}#birmingham-05"),

    _ipsa_row("Tariq Mahmood", "Leeds Central and Headingley", "Travel", "Rail", "Leeds-Kings Cross rail", "Standard rail fares Leeds to London", "2025-04-21", "3100.00", "3100.00", f"{_IPSA_PUB}#leeds-01"),
    _ipsa_row("Tariq Mahmood", "Leeds Central and Headingley", "Accommodation", "Rent", "London accommodation", "Quarterly London flat rent", "2025-05-01", "6600.00", "6600.00", f"{_IPSA_PUB}#leeds-02"),
    _ipsa_row("Tariq Mahmood", "Leeds Central and Headingley", "Office Costs", "Stationery", "Postage & stationery", "Constituent reply stationery and postage", "2025-06-12", "840.00", "840.00", f"{_IPSA_PUB}#leeds-03"),
    _ipsa_row("Tariq Mahmood", "Leeds Central and Headingley", "Staffing", "Payroll", "Staffing payroll", "Quarterly payroll", "2025-06-30", "48800.00", "48800.00", f"{_IPSA_PUB}#leeds-04"),

    # --- 250+ Miles MPs ---
    _ipsa_row("Callum MacLeod", "Glasgow North", "Travel", "Flights", "Glasgow-London economy flights", "Weekly economy flights between Glasgow and London Heathrow", "2025-04-09", "4200.00", "4200.00", f"{_IPSA_PUB}#glasgow-01"),
    _ipsa_row("Callum MacLeod", "Glasgow North", "Accommodation", "Rent", "London flat rent", "Quarterly Westminster flat rent", "2025-05-01", "6800.00", "6800.00", f"{_IPSA_PUB}#glasgow-02"),
    _ipsa_row("Callum MacLeod", "Glasgow North", "Office Costs", "Office Rent", "Glasgow constituency office", "Quarterly constituency office rent", "2025-06-01", "2900.00", "2900.00", f"{_IPSA_PUB}#glasgow-03"),
    _ipsa_row("Callum MacLeod", "Glasgow North", "Staffing", "Payroll", "Staffing payroll", "Quarterly staffing costs", "2025-06-30", "51000.00", "51000.00", f"{_IPSA_PUB}#glasgow-04"),

    _ipsa_row("Fiona Campbell", "Edinburgh South", "Travel", "Rail", "Caledonian Sleeper & LNER", "Standard sleeper and East Coast rail travel", "2025-04-17", "4650.00", "4650.00", f"{_IPSA_PUB}#edinburgh-01"),
    _ipsa_row("Fiona Campbell", "Edinburgh South", "Accommodation", "Rent", "London accommodation", "Quarterly London flat rent", "2025-05-01", "6950.00", "6950.00", f"{_IPSA_PUB}#edinburgh-02"),
    _ipsa_row("Fiona Campbell", "Edinburgh South", "Accommodation", "Utilities", "Electricity and gas", "Energy and heating charges for London flat", "2025-06-18", "740.00", "740.00", f"{_IPSA_PUB}#edinburgh-03"),
    _ipsa_row("Fiona Campbell", "Edinburgh South", "Subsistence", "Meals", "Parliamentary sitting subsistence", "Evening meal claims", "2025-06-27", "820.00", "820.00", f"{_IPSA_PUB}#edinburgh-04"),
    _ipsa_row("Fiona Campbell", "Edinburgh South", "Staffing", "Payroll", "Staffing payroll", "Quarterly payroll", "2025-06-30", "49600.00", "49600.00", f"{_IPSA_PUB}#edinburgh-05"),

    _ipsa_row("Alistair Fraser", "Aberdeen South", "Travel", "Flights", "Business class & flexible airfares", "Flexible business class flights Aberdeen-London", "2025-04-23", "9800.00", "9800.00", f"{_IPSA_PUB}#aberdeen-01"),
    _ipsa_row("Alistair Fraser", "Aberdeen South", "Accommodation", "Rent", "Central London townhouse flat", "Quarterly London accommodation rent", "2025-05-01", "8900.00", "8900.00", f"{_IPSA_PUB}#aberdeen-02"),
    _ipsa_row("Alistair Fraser", "Aberdeen South", "Office Costs", "Broadcasting", "TV Licence & satellite media", "Annual TV Licence and broadcast feed for office", "2025-05-20", "469.50", "469.50", f"{_IPSA_PUB}#aberdeen-03"),
    _ipsa_row("Alistair Fraser", "Aberdeen South", "Office Costs", "Utilities", "Energy & utilities", "High electricity and heating charges for constituency office", "2025-06-16", "2100.00", "2100.00", f"{_IPSA_PUB}#aberdeen-04"),
    _ipsa_row("Alistair Fraser", "Aberdeen South", "Staffing", "Payroll", "Staffing payroll", "Quarterly payroll", "2025-06-30", "52800.00", "52800.00", f"{_IPSA_PUB}#aberdeen-05"),

    _ipsa_row("Sinead O'Connor-Bell", "Belfast South and Mid Down", "Travel", "Flights", "Belfast-London airfares", "Economy commuter flights Belfast City to Heathrow", "2025-04-13", "4900.00", "4900.00", f"{_IPSA_PUB}#belfast-01"),
    _ipsa_row("Sinead O'Connor-Bell", "Belfast South and Mid Down", "Accommodation", "Rent", "London accommodation", "Quarterly London flat rent", "2025-05-01", "7100.00", "7100.00", f"{_IPSA_PUB}#belfast-02"),
    _ipsa_row("Sinead O'Connor-Bell", "Belfast South and Mid Down", "Office Costs", "IT & Telecoms", "Broadband and mobile", "Constituency office internet and mobile data", "2025-06-08", "590.00", "590.00", f"{_IPSA_PUB}#belfast-03"),
    _ipsa_row("Sinead O'Connor-Bell", "Belfast South and Mid Down", "Staffing", "Payroll", "Staffing payroll", "Quarterly staffing costs", "2025-06-30", "47200.00", "47200.00", f"{_IPSA_PUB}#belfast-04"),
]


SAMPLE_INTERESTS: list[dict[str, Any]] = [
    # Julian Sterling (London - Red: high spend + substantial second job & hospitality)
    {
        "interest_id": 81001,
        "member_id": 9102,
        "mp_name": "Julian Sterling",
        "category_name": "Employment and earnings",
        "summary": "Non-executive director and strategic consultant for Meridian Capital Advisory Ltd; £24,000 per annum for 12 hours per month.",
        "registered_date": "2025-03-14",
        "value_gbp": 24000.0,
        "source_url": "https://members.parliament.uk/member/9102/registeredinterests",
    },
    {
        "interest_id": 81002,
        "member_id": 9102,
        "mp_name": "Julian Sterling",
        "category_name": "Gifts, benefits and hospitality from UK sources",
        "summary": "Two VIP Royal Box tickets and hospitality at Wimbledon Championships hosted by Apex Telecoms Group, value £3,200.",
        "registered_date": "2025-07-10",
        "value_gbp": 3200.0,
        "source_url": "https://members.parliament.uk/member/9102/registeredinterests",
    },
    # Priya Patel-Khan (London - Amber: low/moderate spend + hospitality)
    {
        "interest_id": 81003,
        "member_id": 9103,
        "mp_name": "Priya Patel-Khan",
        "category_name": "Gifts, benefits and hospitality from UK sources",
        "summary": "Two concert tickets and reception hospitality at the Royal Albert Hall, value £1,150.",
        "registered_date": "2025-06-02",
        "value_gbp": 1150.0,
        "source_url": "https://members.parliament.uk/member/9103/registeredinterests",
    },
    # Oliver Bennett (Under 100 - Amber: speaking fee / media second job)
    {
        "interest_id": 81004,
        "member_id": 9202,
        "mp_name": "Oliver Bennett",
        "category_name": "Employment and earnings",
        "summary": "Regular political columnist and media appearance fees for National Review Weekly; £3,600 received.",
        "registered_date": "2025-05-19",
        "value_gbp": 3600.0,
        "source_url": "https://members.parliament.uk/member/9202/registeredinterests",
    },
    # Dominic Ashworth (Under 100 - Red: top spend + paid consultancy)
    {
        "interest_id": 81005,
        "member_id": 9204,
        "mp_name": "Dominic Ashworth",
        "category_name": "Employment and earnings",
        "summary": "Senior adviser consultancy fee with Maritime Defence Systems Ltd; £15,000 per annum.",
        "registered_date": "2025-04-04",
        "value_gbp": 15000.0,
        "source_url": "https://members.parliament.uk/member/9204/registeredinterests",
    },
    {
        "interest_id": 81006,
        "member_id": 9204,
        "mp_name": "Dominic Ashworth",
        "category_name": "Gifts, benefits and hospitality from UK sources",
        "summary": "Premier League match tickets and hospitality dinner provided by Solent Ports Ltd, value £1,400.",
        "registered_date": "2025-05-28",
        "value_gbp": 1400.0,
        "source_url": "https://members.parliament.uk/member/9204/registeredinterests",
    },
    # Victoria Hargreaves (100-250 - Red: top spend + substantial hospitality & consultancy)
    {
        "interest_id": 81007,
        "member_id": 9303,
        "mp_name": "Victoria Hargreaves",
        "category_name": "Employment and earnings",
        "summary": "Broadcasting presenter and advisory board consultant for Midlands Enterprise Forum; £18,500 received.",
        "registered_date": "2025-04-29",
        "value_gbp": 18500.0,
        "source_url": "https://members.parliament.uk/member/9303/registeredinterests",
    },
    {
        "interest_id": 81008,
        "member_id": 9303,
        "mp_name": "Victoria Hargreaves",
        "category_name": "Gifts, benefits and hospitality from UK sources",
        "summary": "Silverstone British Grand Prix VIP hospitality and paddock passes, value £2,800.",
        "registered_date": "2025-07-08",
        "value_gbp": 2800.0,
        "source_url": "https://members.parliament.uk/member/9303/registeredinterests",
    },
    # Tariq Mahmood (100-250 - Amber: moderate spend + hospitality)
    {
        "interest_id": 81009,
        "member_id": 9304,
        "mp_name": "Tariq Mahmood",
        "category_name": "Gifts, benefits and hospitality from UK sources",
        "summary": "Two gala dinner tickets and awards ceremony hospitality in Leeds, value £1,250.",
        "registered_date": "2025-06-15",
        "value_gbp": 1250.0,
        "source_url": "https://members.parliament.uk/member/9304/registeredinterests",
    },
    # Alistair Fraser (250+ - Red: top spend + energy consultancy)
    {
        "interest_id": 81010,
        "member_id": 9403,
        "mp_name": "Alistair Fraser",
        "category_name": "Employment and earnings",
        "summary": "External energy sector consultant and non-executive adviser for North Sea Transition Partners; £22,000 per annum.",
        "registered_date": "2025-03-22",
        "value_gbp": 22000.0,
        "source_url": "https://members.parliament.uk/member/9403/registeredinterests",
    },
    # Sinead O'Connor-Bell (250+ - Green: minor book royalty under threshold)
    {
        "interest_id": 81011,
        "member_id": 9404,
        "mp_name": "Sinead O'Connor-Bell",
        "category_name": "Employment and earnings",
        "summary": "University guest lecture honorarium at Queen's University Belfast, £350.",
        "registered_date": "2025-05-09",
        "value_gbp": 350.0,
        "source_url": "https://members.parliament.uk/member/9404/registeredinterests",
    },
]


def ensure_sample_ipsa_csv(csv_path: Path = DEFAULT_SAMPLE_CSV_PATH) -> Path:
    """Write the fallback IPSA CSV file with exact IPSA headers if missing or requested."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=IPSA_CSV_HEADERS)
        writer.writeheader()
        writer.writerows(SAMPLE_IPSA_EXPENSES)
    return csv_path
