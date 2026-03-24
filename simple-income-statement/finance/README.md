# Gina Trammell Consulting — Finance

Monthly P&L workflow for Gina Trammell Consulting. Pulls expenses from Bank of America credit card statements and income from Fidelity, classifies transactions, applies manual overrides, and generates a formatted Excel P&L.

---

## Directory Structure

```
finance/
├── bofa-transactions/          Bank of America monthly CSV exports (expenses)
├── fidelity-transactions/      Fidelity YTD CSV exports (income)
├── archive/                    Old files — do not use
│
├── payee-classifications.csv   Master payee classification table
├── transaction-overrides.csv   Transaction-level classification overrides
├── consolidated-transactions.csv   Generated — all transactions combined
├── profit-and-loss.xlsx        Generated — formatted P&L spreadsheet
├── review-YYYY-MM.csv          Generated — monthly review report (gitignored)
│
├── build_consolidated.py       Builds consolidated-transactions.csv
├── build_pl.py                 Builds profit-and-loss.xlsx
└── build_monthly_review.py     Generates a monthly review report
```

---

## Monthly Workflow

### Step 1 — Add new source files

**Expenses:** Export the new month's statement from Bank of America and copy it to `bofa-transactions/`. Name the file `bankofamerica-YYMM.csv` (e.g., `bankofamerica-2604.csv` for April 2026).

**Income:** If a new Fidelity YTD export is available, replace the existing file in `fidelity-transactions/`. The script reads all Fidelity files and filters for Wynn's Grain payments automatically.

### Step 2 — Rebuild consolidated transactions

```bash
python3 build_consolidated.py
```

This reads all BofA and Fidelity files, normalizes payees, applies classifications and any overrides, deduplicates across overlapping statement periods, and writes `consolidated-transactions.csv`.

The script prints a summary on completion. If any payees are listed as `REVIEW - Unmapped`, see [Adding a New Payee](#adding-a-new-payee) below.

### Step 3 — Review the month

```bash
python3 build_monthly_review.py 2026-04
```

Outputs `review-2026-04.csv` with every transaction for that month. Included transactions appear first; excluded follow. The `Override_Applied` column flags any transactions that already have an active override.

If no month is specified, the script defaults to the prior calendar month:

```bash
python3 build_monthly_review.py
```

Open the review CSV in Excel or Numbers and check for:
- Transactions that should be included but are excluded (or vice versa)
- Transactions in the wrong category
- Anything unexpected

### Step 4 — Override transactions (if needed)

Add a row to `transaction-overrides.csv` for any transaction that needs a different classification than what the payee table provides.

**Columns:**

| Column | Required | Description |
|---|---|---|
| `Reference_Number` | Preferred | BofA reference number. Lookup from the raw BofA CSV. |
| `Date` | Fallback | Transaction date in `YYYY-MM-DD` format |
| `Raw_Payee` | Fallback | Exact payee string from the BofA CSV |
| `Amount` | Fallback | Transaction amount (negative for expenses) |
| `Include` | Yes | `TRUE` or `FALSE` |
| `Category` | Optional | Override the category (leave blank to keep existing) |
| `Notes` | Optional | Reason for the override |

**Lookup order:** Reference Number takes priority. If blank, the script matches on `(Date, Raw_Payee, Amount)` together.

### Step 5 — Rebuild and generate P&L

```bash
python3 build_consolidated.py && python3 build_pl.py
```

Opens `profit-and-loss.xlsx` to review the final output.

---

## Data Sources

### Bank of America (`bofa-transactions/`)

Monthly credit card statement exports. File naming convention: `bankofamerica-YYMM.csv`.

- BofA statements overlap — a statement period may include transactions from the prior month that already appear in the previous file. The build script deduplicates by `(date, payee, amount)` so no transaction is counted twice.
- Amounts are negative for expenses, positive for credits/refunds.

### Fidelity (`fidelity-transactions/`)

Year-to-date transaction exports. File naming convention: `fidelity-YYYY.csv`.

- The build script scans for the header row starting with `Run Date` and filters for rows where the description contains `WYNNS` or `WYNNS GRAIN`.
- Amounts represent income received from Wynn's Grain & Spice.

---

## Payee Classification

`payee-classifications.csv` is the master table that maps normalized payee names to categories and include/exclude flags.

**Columns:**

| Column | Description |
|---|---|
| `Payee` | Canonical payee name (matched after normalization) |
| `Category` | Expense category or `Income` |
| `Include` | `TRUE` = include in P&L; `FALSE` = exclude |
| `Notes` | Context for the classification decision |

**Categories in use:**

| Category | Notes |
|---|---|
| `Income` | Wynn's Grain invoice payments |
| `Meals & Entertainment` | 50% deductible per IRS rules |
| `Travel` | Airfare, hotel, ground transportation |
| `Software & Subscriptions` | SaaS and digital subscriptions |
| `Office & Supplies` | General office supplies and consumables |
| `Office Equipment` | Equipment and furniture (Section 179 expensed in full) |
| `Utilities` | Home office utilities — internet, water, trash |
| `Marketing & Printing` | Printing, client gifts, marketing materials |
| `Contract Labor` | Kiandra Cleary — marketing contractor (Venmo payments + fees) |
| `Professional Services` | Outside service providers |
| `Fuel` | Currently excluded (`FALSE`) |
| `Exclude - Personal` | Personal transactions on the business card |
| `Exclude - Card Payment` | Monthly credit card payment (not an expense) |
| `Exclude - Credit/Refund` | Fraud reversals and credits where the original was excluded |

### Adding a New Payee

If `build_consolidated.py` reports `REVIEW - Unmapped` payees:

1. Search `consolidated-transactions.csv` for rows where `Category = REVIEW - Unmapped`
2. Add a row to `payee-classifications.csv` with the normalized payee name, category, and include flag
3. If the raw payee string is unusual, add a regex pattern to the `PAYEE_PATTERNS` list in `build_consolidated.py`
4. Re-run `build_consolidated.py`

---

## P&L Structure

The P&L (`profit-and-loss.xlsx`) is structured as follows:

- **Columns:** Jan 25 through the most recent complete month, plus FY 2025, 2026 YTD, and Total
- **Income:** Wynn's Grain invoice payments
- **Gross Profit:** Equal to income (no COGS)
- **Expenses:** One row per category; Contract Labor broken out separately
- **Meals & Entertainment:** Three sub-rows — Gross, 50% Non-Deductible Adjustment, and Deductible Total. Only the deductible total feeds into Total Expenses.
- **Net Income:** Gross Profit minus Total Expenses

### Tax Notes

- **Meals & Entertainment:** All business meals are subject to the 50% deductibility limitation under post-TCJA rules, including meals during travel.
- **Office Equipment:** Treated as Section 179 expenses — fully deducted in the period purchased rather than depreciated.

---

## Dependencies

Python 3.10+ and `openpyxl`:

```bash
pip3 install openpyxl
```
