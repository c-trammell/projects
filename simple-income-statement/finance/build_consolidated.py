#!/usr/bin/env python3
"""
build_consolidated.py

Reads all BofA monthly CSVs and Fidelity YTD CSVs, normalizes payee names,
joins to payee-classifications.csv, and writes consolidated-transactions.csv.

Run from the finance/ directory:
    python3 build_consolidated.py
"""
# Sample data ships with this repo for demonstration purposes.
# Replace the files in bofa-transactions/ and fidelity-transactions/ with
# your own exports to use this workflow with real data.

import csv
import glob
import os
import re
from datetime import date

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BOFA_DIR = os.path.join(BASE_DIR, "bofa-transactions")
FIDELITY_DIR = os.path.join(BASE_DIR, "fidelity-transactions")
CLASSIFICATIONS_FILE = os.path.join(BASE_DIR, "payee-classifications.csv")
OVERRIDES_FILE = os.path.join(BASE_DIR, "transaction-overrides.csv")
OUTPUT_FILE = os.path.join(BASE_DIR, "consolidated-transactions.csv")

START_DATE = date(2025, 1, 1)
END_DATE = date(2026, 12, 31)  # extend as new months are added

# ---------------------------------------------------------------------------
# Payee normalization: (regex pattern, canonical name) — checked in order.
# First match wins. Patterns are case-sensitive by default.
# ---------------------------------------------------------------------------
PAYEE_PATTERNS = [
    # Credits / card payments
    (r'BA ELECTRONIC PAYMENT',                          'BA Electronic Payment'),
    (r'FRAUD DISPUTE',                                  'Fraud Dispute'),
    # Software & Subscriptions
    (r'ADOBE|Adobe Inc|Adobe\b',                        'Adobe'),
    (r'OPENAI',                                         'OpenAI'),
    (r'ANTHROPIC',                                      'Anthropic'),
    (r'ZOOM',                                           'Zoom'),
    (r'DROPBOX',                                        'Dropbox'),
    (r'GOOGLE \*YouTube',                               'YouTube Premium'),
    (r'NYTIMES',                                        'NY Times'),
    # Marketing & Printing
    (r'VISTAPRINT',                                     'Vistaprint'),
    (r'FEDEX OFFIC|FEDEX OFFICE',                       'FedEx Office'),
    (r'THE UPS STORE',                                  'UPS Store'),
    # Office & Equipment
    (r'BEST BUY',                                       'Best Buy'),
    (r'AMAZON MKTPL|AMAZON MKTPLACE|Amazon\.com|AMZN Mktp', 'Amazon'),
    (r'COSTCO',                                         'Costco'),
    # Utilities
    (r'TDS\b',                                          'TDS Telecom'),
    (r'REPUBLIC SERVICES',                              'Republic Services'),
    (r'CITYNET BROADBAND',                              'CityNet Broadband'),
    # Travel — airlines (order matters: more specific first)
    (r'DELTA AIR|DELTA AIRLINES',                       'Delta Air'),
    (r'ALASKA AIR',                                     'Alaska Air'),
    (r'UNITED\b',                                       'United Airlines'),
    # Travel — ground / lodging
    (r'UBER \*EATS',                                    'Uber Eats'),
    (r'UBER \*TRIP|UBER \*',                            'Uber'),
    (r'EXPEDIA',                                        'Expedia'),
    (r'MARRIOTT',                                       'Marriott'),
    (r'METRO AIRPORT PARKING',                          'Metro Airport Parking'),
    (r'WIFIONBOARD|WI-FI ONBOARD|GOGOAIR',              'Inflight WiFi'),
    # Meals & Entertainment (business)
    (r'STARBUCKS',                                      'Starbucks'),
    (r'TST\* HARBOR GRILLE',                            'Harbor Grille'),
    (r'TST\* MESA KITCHEN',                             'Mesa Kitchen'),
    (r'TST\* RIVERSIDE CAFE',                           'Riverside Cafe'),
    (r'FOOD SERVICE DIRECT',                            'Food Service Direct'),
    # Personal meals / food
    (r"MCDONALD'?S",                                    "McDonald's"),
    (r'CHICK-FIL-A',                                    "Chick-fil-A"),
    (r'DD \*REALTASTE|DOORDASH',                        'DoorDash'),
    # Professional services
    (r'YEARLI',                                         'Yearli.com'),
    # Contractor — order matters: specific match before generic VENMO catch-all
    (r'VENMO \*(JORDAN MILLS|Jordan Mills)',             'Jordan Mills - Contractor'),
    (r'CASH EQUIVALENT - TRANSACTION FEE',              'Contractor Payment Fee'),
    (r'VENMO \*',                                       'Venmo Personal Payment'),
    # Personal retail & misc
    (r'TARGET\b',                                       'Target'),
    (r'WALGREENS',                                      'Walgreens'),
    (r'WALMART\.COM|WAL-MART|WALMART',                  'Walmart'),
    (r'THE HOME DEPOT|HOMEDEPOT\.COM',                  'Home Depot'),
]

# Compiled patterns — case-insensitive
COMPILED_PATTERNS = [(re.compile(p, re.IGNORECASE), c) for p, c in PAYEE_PATTERNS]


def normalize_payee(raw: str) -> str:
    """Return canonical payee name, or the raw string if no pattern matches."""
    for pattern, canonical in COMPILED_PATTERNS:
        if pattern.search(raw):
            return canonical
    return raw.strip()


def parse_amount(raw: str) -> float:
    """Parse amount strings like '-$1,234.56', '$318.52', '-22.99', '4254.37'."""
    cleaned = raw.strip().replace('$', '').replace(',', '')
    return float(cleaned)


def parse_date(raw: str) -> date:
    """Parse M/D/YYYY or MM/DD/YYYY date strings."""
    from datetime import datetime
    return datetime.strptime(raw.strip(), '%m/%d/%Y').date()


def load_classifications() -> dict:
    """Return {canonical_payee: {'Category': ..., 'Include': ..., 'Notes': ...}}"""
    classifications = {}
    with open(CLASSIFICATIONS_FILE, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            classifications[row['Payee']] = {
                'Category': row['Category'],
                'Include': row['Include'],
                'Notes': row.get('Notes', ''),
            }
    return classifications


def load_overrides() -> dict:
    """
    Return a dict of transaction-level overrides keyed by reference number
    (preferred) or (date_str, raw_payee, amount_str) tuple as fallback.
    Values: {'Include': ..., 'Category': ..., 'Notes': ...}
    """
    overrides = {}
    if not os.path.exists(OVERRIDES_FILE):
        return overrides
    with open(OVERRIDES_FILE, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            if not row.get('Include'):          # skip empty rows
                continue
            entry = {k: row[k] for k in ('Include', 'Category', 'Notes') if row.get(k)}
            ref = row.get('Reference_Number', '').strip()
            if ref:
                overrides[ref] = entry
            else:
                key = (row['Date'].strip(), row['Raw_Payee'].strip(), row['Amount'].strip())
                overrides[key] = entry
    return overrides


def apply_override(txn: dict, overrides: dict) -> dict:
    """
    Check whether a transaction has an override and apply it.
    txn must have keys: ref_num, date (date obj), raw_payee, amount.
    Returns a dict with 'include' and 'category' keys (or None if no override).
    """
    override = overrides.get(txn.get('ref_num', ''))
    if override is None:
        key = (txn['date'].isoformat(), txn['raw_payee'], str(txn['amount']))
        override = overrides.get(key)
    return override


def read_bofa_file(filepath: str) -> list:
    """Parse a BofA CSV and return list of transaction dicts."""
    transactions = []
    with open(filepath, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        for row in reader:
            raw_date = row.get('Posted Date', '').strip()
            raw_payee = row.get('Payee', '').strip()
            raw_amount = row.get('Amount', '').strip()
            ref_num = row.get('Reference Number', '').strip()
            if not raw_date or not raw_payee or not raw_amount:
                continue
            try:
                txn_date = parse_date(raw_date)
                amount = parse_amount(raw_amount)
            except (ValueError, KeyError):
                continue
            if txn_date < START_DATE or txn_date > END_DATE:
                continue
            transactions.append({
                'date': txn_date,
                'raw_payee': raw_payee,
                'amount': amount,
                'ref_num': ref_num,
            })
    return transactions


def read_fidelity_file(filepath: str) -> list:
    """Parse a Fidelity CSV and return WYNNS income transactions only."""
    transactions = []
    with open(filepath, newline='', encoding='utf-8-sig') as f:
        lines = f.readlines()

    # Find the header row (starts with 'Run Date')
    header_idx = None
    for i, line in enumerate(lines):
        if line.strip().startswith('Run Date'):
            header_idx = i
            break
    if header_idx is None:
        return transactions

    data_lines = lines[header_idx:]
    reader = csv.DictReader(data_lines)
    for row in reader:
        if row is None:
            continue
        action = (row.get('Action') or '').strip()
        raw_date = (row.get('Run Date') or '').strip()
        raw_amount = (row.get('Amount ($)') or '').strip()
        if not raw_date or not raw_amount:
            continue
        if 'HARTWELL' not in action.upper():
            continue
        try:
            txn_date = parse_date(raw_date)
            amount = float(raw_amount.replace(',', ''))
        except (ValueError, KeyError):
            continue
        if txn_date < START_DATE or txn_date > END_DATE:
            continue
        transactions.append({
            'date': txn_date,
            'raw_payee': action.strip(),
            'amount': amount,
        })
    return transactions


def build_consolidated():
    classifications = load_classifications()
    overrides = load_overrides()
    rows = []

    # --- BofA expenses (deduplicated across overlapping statement periods) ---
    bofa_files = sorted(glob.glob(os.path.join(BOFA_DIR, 'bankofamerica-*.csv')))

    # Pass 1: collect ref numbers belonging to contractor (Kiandra Cleary) payments.
    # CASH EQUIVALENT - TRANSACTION FEE entries share the same ref number as the
    # associated Venmo payment, so we use this to tag fees as contractor expenses.
    contractor_ref_nums = set()
    for filepath in bofa_files:
        for txn in read_bofa_file(filepath):
            if re.search(r'VENMO \*(JORDAN MILLS|Jordan Mills)', txn['raw_payee'], re.IGNORECASE):
                if txn['ref_num']:
                    contractor_ref_nums.add(txn['ref_num'])

    # Pass 2: build rows, deduplicating by (date, payee, amount).
    seen_bofa = set()
    for filepath in bofa_files:
        for txn in read_bofa_file(filepath):
            dedup_key = (txn['date'], txn['raw_payee'], txn['amount'])
            if dedup_key in seen_bofa:
                continue
            seen_bofa.add(dedup_key)

            # Promote contractor transaction fees to Contract Labor
            is_contractor_fee = (
                'CASH EQUIVALENT - TRANSACTION FEE' in txn['raw_payee']
                and txn['ref_num'] in contractor_ref_nums
            )

            if is_contractor_fee:
                canonical = 'Contractor Payment Fee'
                category = 'Contract Labor'
                include = 'TRUE'
            else:
                canonical = normalize_payee(txn['raw_payee'])
                cls = classifications.get(canonical, {})
                category = cls.get('Category', 'REVIEW - Unmapped')
                include = cls.get('Include', 'REVIEW')

            override = apply_override(txn, overrides)
            if override:
                if override.get('Include'):
                    include = override['Include']
                if override.get('Category'):
                    category = override['Category']

            rows.append({
                'Date': txn['date'].isoformat(),
                'Month': txn['date'].strftime('%Y-%m'),
                'Source': 'BofA',
                'Raw_Payee': txn['raw_payee'],
                'Payee': canonical,
                'Amount': txn['amount'],
                'Category': category,
                'Include': include,
            })

    # --- Fidelity income ---
    fidelity_files = sorted(glob.glob(os.path.join(FIDELITY_DIR, 'fidelity-*.csv')))
    for filepath in fidelity_files:
        for txn in read_fidelity_file(filepath):
            rows.append({
                'Date': txn['date'].isoformat(),
                'Month': txn['date'].strftime('%Y-%m'),
                'Source': 'Fidelity',
                'Raw_Payee': txn['raw_payee'],
                'Payee': "Hartwell Food Group",
                'Amount': txn['amount'],
                'Category': 'Income',
                'Include': 'TRUE',
            })

    # Sort by date
    rows.sort(key=lambda r: r['Date'])

    # Write output
    fieldnames = ['Date', 'Month', 'Source', 'Raw_Payee', 'Payee', 'Amount', 'Category', 'Include']
    with open(OUTPUT_FILE, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    # Summary
    total = len(rows)
    unmapped = sum(1 for r in rows if r['Category'] == 'REVIEW - Unmapped')
    income = sum(r['Amount'] for r in rows if r['Category'] == 'Income')
    print(f"Written {total} transactions to {OUTPUT_FILE}")
    print(f"  Income transactions: {sum(1 for r in rows if r['Category'] == 'Income')}")
    print(f"  BofA transactions:   {sum(1 for r in rows if r['Source'] == 'BofA')}")
    if unmapped:
        print(f"  *** REVIEW - Unmapped payees: {unmapped} ***")
        for r in rows:
            if r['Category'] == 'REVIEW - Unmapped':
                print(f"      {r['Date']}  {r['Raw_Payee']}")


if __name__ == '__main__':
    build_consolidated()
