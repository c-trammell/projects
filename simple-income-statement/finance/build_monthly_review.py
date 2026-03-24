"""
Monthly Review Script — Meridian Consulting

Usage:
    python3 build_monthly_review.py [YYYY-MM]

If no month is provided, defaults to the most recent complete month
(i.e., the month prior to today).

Outputs a review report for the given month to:
    finance/review-YYYY-MM.csv

The report lists every transaction in the consolidated file for that month,
including ones marked for exclusion. It is intended for manual review before
finalizing the P&L. To override a transaction's classification, add a row to
transaction-overrides.csv, then re-run build_consolidated.py and build_pl.py.
"""

import csv
import os
import sys
from datetime import date, datetime

# ── Paths ────────────────────────────────────────────────────────────────────
SCRIPT_DIR         = os.path.dirname(os.path.abspath(__file__))
CONSOLIDATED_FILE  = os.path.join(SCRIPT_DIR, 'consolidated-transactions.csv')
OVERRIDES_FILE     = os.path.join(SCRIPT_DIR, 'transaction-overrides.csv')
REVIEW_DIR         = SCRIPT_DIR  # Output alongside other finance files


def resolve_month(arg) -> str:
    """Return a YYYY-MM string — either the CLI arg or the prior calendar month."""
    if arg:
        try:
            datetime.strptime(arg, '%Y-%m')
            return arg
        except ValueError:
            print(f"ERROR: Month must be in YYYY-MM format, got '{arg}'")
            sys.exit(1)

    today = date.today()
    if today.month == 1:
        return f"{today.year - 1}-12"
    return f"{today.year}-{today.month - 1:02d}"


def load_overrides(month: str) -> dict:
    """Return {ref_num: entry} and {(date, raw_payee, amount): entry} for the given month."""
    overrides = {}
    if not os.path.exists(OVERRIDES_FILE):
        return overrides
    with open(OVERRIDES_FILE, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            # Only include overrides relevant to this month (or undated ones)
            row_date = row.get('Date', '').strip()
            if row_date and not row_date.startswith(month):
                continue
            if not row.get('Include') and not row.get('Category'):
                continue
            entry = {k: row[k] for k in ('Include', 'Category', 'Notes') if row.get(k)}
            ref = row.get('Reference_Number', '').strip()
            if ref:
                overrides[ref] = entry
            elif row_date:
                key = (row_date, row.get('Raw_Payee', '').strip(), row.get('Amount', '').strip())
                overrides[key] = entry
    return overrides


def build_review(month: str):
    if not os.path.exists(CONSOLIDATED_FILE):
        print(f"ERROR: {CONSOLIDATED_FILE} not found. Run build_consolidated.py first.")
        sys.exit(1)

    overrides = load_overrides(month)

    rows = []
    with open(CONSOLIDATED_FILE, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            if row.get('Month') != month:
                continue
            rows.append(row)

    if not rows:
        print(f"No transactions found for {month}.")
        sys.exit(0)

    # Annotate each row with override status
    output_rows = []
    for row in rows:
        override_applied = ''
        ref = row.get('Ref_Num', '').strip()
        if ref and ref in overrides:
            override_applied = 'YES (by ref)'
        else:
            key = (row['Date'], row['Raw_Payee'], str(row['Amount']))
            if key in overrides:
                override_applied = 'YES (by date/payee/amount)'

        output_rows.append({
            'Date':             row['Date'],
            'Raw_Payee':        row['Raw_Payee'],
            'Payee':            row['Payee'],
            'Amount':           row['Amount'],
            'Category':         row['Category'],
            'Include':          row['Include'],
            'Override_Applied': override_applied,
            'Source':           row['Source'],
        })

    # Sort: excluded rows last within each date, so reviewer sees included first
    output_rows.sort(key=lambda r: (r['Date'], r['Include'] == 'FALSE', r['Payee']))

    out_path = os.path.join(REVIEW_DIR, f'review-{month}.csv')
    fieldnames = ['Date', 'Raw_Payee', 'Payee', 'Amount', 'Category', 'Include', 'Override_Applied', 'Source']
    with open(out_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(output_rows)

    # --- Summary ---
    included = [r for r in output_rows if r['Include'] == 'TRUE']
    excluded = [r for r in output_rows if r['Include'] != 'TRUE']
    income   = [r for r in included if r['Category'] == 'Income']
    expenses = [r for r in included if r['Category'] != 'Income']

    total_income  = sum(float(r['Amount']) for r in income)
    total_expense = sum(float(r['Amount']) for r in expenses)
    overridden    = sum(1 for r in output_rows if r['Override_Applied'])

    print(f"\nMonthly Review — {month}")
    print(f"{'─' * 40}")
    print(f"  Total transactions : {len(output_rows)}")
    print(f"  Included           : {len(included)}  ({len(expenses)} expense, {len(income)} income)")
    print(f"  Excluded           : {len(excluded)}")
    print(f"  Overrides applied  : {overridden}")
    print(f"{'─' * 40}")
    print(f"  Income             : ${total_income:>10,.2f}")
    print(f"  Expenses           : ${total_expense:>10,.2f}")
    print(f"  Net                : ${total_income - total_expense:>10,.2f}")
    print(f"\nReport written to: {out_path}")
    print(f"\nTo override a transaction, add a row to:")
    print(f"  {OVERRIDES_FILE}")
    print(f"Then re-run: python3 build_consolidated.py && python3 build_pl.py")


if __name__ == '__main__':
    month = resolve_month(sys.argv[1] if len(sys.argv) > 1 else None)
    build_review(month)
