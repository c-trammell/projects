#!/usr/bin/env python3
"""
build_pl.py

Reads consolidated-transactions.csv and writes profit-and-loss.xlsx.
All category totals and subtotals use Excel formulas; monthly values
are written as data. Run from the finance/ directory:

    python3 build_pl.py
"""

import csv
import os
from collections import defaultdict
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_FILE  = os.path.join(BASE_DIR, "consolidated-transactions.csv")
OUTPUT_FILE = os.path.join(BASE_DIR, "profit-and-loss.xlsx")

MONTHS_2025 = [f"2025-{m:02d}" for m in range(1, 13)]
MONTHS_2026 = ["2026-01", "2026-02", "2026-03"]
ALL_MONTHS  = MONTHS_2025 + MONTHS_2026

MONTH_LABELS = {
    "2025-01": "Jan-25", "2025-02": "Feb-25", "2025-03": "Mar-25",
    "2025-04": "Apr-25", "2025-05": "May-25", "2025-06": "Jun-25",
    "2025-07": "Jul-25", "2025-08": "Aug-25", "2025-09": "Sep-25",
    "2025-10": "Oct-25", "2025-11": "Nov-25", "2025-12": "Dec-25",
    "2026-01": "Jan-26", "2026-02": "Feb-26", "2026-03": "Mar-26",
}

EXPENSE_CATS = [
    "Meals & Entertainment",
    "Travel",
    "Software & Subscriptions",
    "Office & Supplies",
    "Office Equipment",
    "Utilities",
    "Marketing & Printing",
    "Contract Labor",
    "Professional Services",
    "Fuel",
    "Professional Development",
]

# ---------------------------------------------------------------------------
# Column layout
#   A          : row label
#   B – M (2–13)  : Jan-25 – Dec-25
#   N – P (14–16) : Jan-26 – Mar-26
#   Q (17)        : FY 2025  =SUM(B:M)
#   R (18)        : 2026 YTD =SUM(N:P)
#   S (19)        : Total    =Q+R
# ---------------------------------------------------------------------------
COL_LABEL      = 1
COL_FIRST_MONTH = 2
COL_LAST_2025  = 13   # Dec-25
COL_FIRST_2026 = 14   # Jan-26
COL_LAST_2026  = 16   # Mar-26
COL_FY2025     = 17
COL_YTD2026    = 18
COL_TOTAL      = 19
LAST_COL       = COL_TOTAL

def cl(n):
    """Return Excel column letter for 1-based column index."""
    return get_column_letter(n)

# ---------------------------------------------------------------------------
# Style constants
# ---------------------------------------------------------------------------
FILL_TITLE       = PatternFill("solid", fgColor="1F3864")   # dark navy
FILL_COL_HEADER  = PatternFill("solid", fgColor="D9E1F2")   # light blue-gray
FILL_SECTION_HDR = PatternFill("solid", fgColor="4A4A4A")   # dark gray
FILL_SUBTOTAL    = PatternFill("solid", fgColor="BDD7EE")   # light blue
FILL_NET_INCOME  = PatternFill("solid", fgColor="C6EFCE")   # light green
FILL_SUBROW      = PatternFill("solid", fgColor="EBF3FB")   # very light blue
FILL_NONE        = PatternFill("none")

BORDER_THIN   = Border(top=Side(style="thin"),    bottom=Side(style="thin"))
BORDER_TOP    = Border(top=Side(style="thin"))
BORDER_BOTTOM = Border(bottom=Side(style="thin"))
BORDER_MEDIUM = Border(top=Side(style="medium"),  bottom=Side(style="medium"))

# Number formats
FMT_MONEY    = '$#,##0.00;[Red]($#,##0.00);"-"'   # positive / negative / zero
FMT_MONEY_BW = '$#,##0.00;($#,##0.00);"-"'         # no color (for white-bg rows)


def build_pl():
    # -----------------------------------------------------------------------
    # Load and aggregate
    # -----------------------------------------------------------------------
    source = list(csv.DictReader(open(INPUT_FILE, encoding="utf-8")))

    income   = defaultdict(float)
    expenses = defaultdict(lambda: defaultdict(float))

    for r in source:
        m = r["Month"]
        if m not in ALL_MONTHS or r["Include"] != "TRUE":
            continue
        amt = float(r["Amount"])
        if r["Category"] == "Income":
            income[m] += amt
        elif r["Source"] == "BofA":
            expenses[r["Category"]][m] += amt

    # -----------------------------------------------------------------------
    # Workbook setup
    # -----------------------------------------------------------------------
    wb = Workbook()
    ws = wb.active
    ws.title = "P&L"

    # Column widths
    ws.column_dimensions["A"].width = 44
    for c in range(COL_FIRST_MONTH, LAST_COL + 1):
        ws.column_dimensions[cl(c)].width = 12.5

    # -----------------------------------------------------------------------
    # Row cursor and helpers
    # -----------------------------------------------------------------------
    row = [1]   # mutable so inner functions can update it

    def R():
        return row[0]

    def next_row(height=None):
        if height:
            ws.row_dimensions[R()].height = height
        row[0] += 1

    def spacer(height=5):
        ws.row_dimensions[R()].height = height
        row[0] += 1

    def style_cell(cell, font=None, fill=None, align=None, border=None, fmt=None):
        if font:   cell.font            = font
        if fill:   cell.fill            = fill
        if align:  cell.alignment       = align
        if border: cell.border          = border
        if fmt:    cell.number_format   = fmt

    def write_title_row(text, font_size=14, bold=True, height=26):
        ws.merge_cells(f"A{R()}:{cl(LAST_COL)}{R()}")
        c = ws.cell(R(), COL_LABEL, value=text)
        style_cell(c,
            font  = Font(name="Calibri", bold=bold, size=font_size, color="FFFFFF"),
            fill  = FILL_TITLE,
            align = Alignment(horizontal="center", vertical="center"),
        )
        # fill merged cells so borders/backgrounds render cleanly
        for col_idx in range(2, LAST_COL + 1):
            ws.cell(R(), col_idx).fill = FILL_TITLE
        next_row(height)

    def write_col_headers():
        for col_idx in range(COL_LABEL, LAST_COL + 1):
            ws.cell(R(), col_idx).fill = FILL_COL_HEADER
        # month labels
        for i, m in enumerate(ALL_MONTHS):
            c = ws.cell(R(), COL_FIRST_MONTH + i, value=MONTH_LABELS[m])
            style_cell(c,
                font   = Font(bold=True, size=10),
                fill   = FILL_COL_HEADER,
                align  = Alignment(horizontal="center"),
                border = BORDER_BOTTOM,
            )
        # summary labels
        for label, col_idx in [("FY 2025", COL_FY2025), ("2026 YTD", COL_YTD2026), ("Total", COL_TOTAL)]:
            c = ws.cell(R(), col_idx, value=label)
            style_cell(c,
                font   = Font(bold=True, size=10),
                fill   = FILL_COL_HEADER,
                align  = Alignment(horizontal="center"),
                border = BORDER_BOTTOM,
            )
        next_row(18)

    def write_section_header(label, height=16):
        ws.merge_cells(f"A{R()}:{cl(LAST_COL)}{R()}")
        c = ws.cell(R(), COL_LABEL, value=label)
        style_cell(c,
            font  = Font(bold=True, size=11, color="FFFFFF"),
            fill  = FILL_SECTION_HDR,
            align = Alignment(horizontal="left", vertical="center", indent=1),
        )
        for col_idx in range(2, LAST_COL + 1):
            ws.cell(R(), col_idx).fill = FILL_SECTION_HDR
        next_row(height)

    def write_data_row(label, data_by_month, display_sign=1, indent=2,
                       bold=False, italic=False, fill=FILL_NONE,
                       fmt=FMT_MONEY_BW, border=None, height=None):
        """
        Write a row with hard-coded monthly values.
        FY 2025, 2026 YTD, and Total columns use SUM / addition formulas.
        display_sign=-1 converts negative source amounts to positive costs.
        Returns the row number written.
        """
        r = R()
        # Label cell
        lc = ws.cell(r, COL_LABEL, value=label)
        style_cell(lc,
            font   = Font(bold=bold, italic=italic, size=10),
            fill   = fill,
            align  = Alignment(horizontal="left", vertical="center", indent=indent),
            border = border,
        )
        # Monthly values
        for i, m in enumerate(ALL_MONTHS):
            col_idx = COL_FIRST_MONTH + i
            raw = data_by_month.get(m, 0.0) * display_sign
            val = raw if raw != 0.0 else None
            c = ws.cell(r, col_idx, value=val)
            style_cell(c, font=Font(bold=bold, italic=italic, size=10),
                       fill=fill, align=Alignment(horizontal="right"),
                       fmt=fmt, border=border)
        # FY 2025  =SUM(B{r}:M{r})
        c = ws.cell(r, COL_FY2025,
                    value=f"=SUM({cl(COL_FIRST_MONTH)}{r}:{cl(COL_LAST_2025)}{r})")
        style_cell(c, font=Font(bold=bold, italic=italic, size=10),
                   fill=fill, align=Alignment(horizontal="right"),
                   fmt=fmt, border=border)
        # 2026 YTD  =SUM(N{r}:P{r})
        c = ws.cell(r, COL_YTD2026,
                    value=f"=SUM({cl(COL_FIRST_2026)}{r}:{cl(COL_LAST_2026)}{r})")
        style_cell(c, font=Font(bold=bold, italic=italic, size=10),
                   fill=fill, align=Alignment(horizontal="right"),
                   fmt=fmt, border=border)
        # Total  =Q{r}+R{r}
        c = ws.cell(r, COL_TOTAL,
                    value=f"={cl(COL_FY2025)}{r}+{cl(COL_YTD2026)}{r}")
        style_cell(c, font=Font(bold=bold, italic=italic, size=10),
                   fill=fill, align=Alignment(horizontal="right"),
                   fmt=fmt, border=border)
        next_row(height)
        return r

    def write_formula_row(label, formula_fn, indent=2,
                          bold=False, italic=False, fill=FILL_NONE,
                          fmt=FMT_MONEY_BW, border=None, height=None):
        """
        Write a row where every numeric cell is a formula.
        formula_fn(col_idx) -> formula string for that column.
        Returns the row number written.
        """
        r = R()
        lc = ws.cell(r, COL_LABEL, value=label)
        style_cell(lc,
            font   = Font(bold=bold, italic=italic, size=10),
            fill   = fill,
            align  = Alignment(horizontal="left", vertical="center", indent=indent),
            border = border,
        )
        for col_idx in range(COL_FIRST_MONTH, LAST_COL + 1):
            c = ws.cell(r, col_idx, value=formula_fn(col_idx))
            style_cell(c, font=Font(bold=bold, italic=italic, size=10),
                       fill=fill, align=Alignment(horizontal="right"),
                       fmt=fmt, border=border)
        next_row(height)
        return r

    # -----------------------------------------------------------------------
    # Build the sheet
    # -----------------------------------------------------------------------

    # Title block
    write_title_row("Meridian Consulting", font_size=15, height=28)
    write_title_row("Profit & Loss Statement  |  January 2025 – March 2026",
                    font_size=10, bold=False, height=18)
    spacer(8)

    # Column headers
    header_row = R()
    write_col_headers()

    # ---- REVENUE ----
    write_section_header("REVENUE")
    rev_row = write_data_row("Revenue", income,
                             display_sign=1, indent=2, height=15)
    spacer()

    # ---- GROSS PROFIT ----
    gp_row = write_formula_row(
        "GROSS PROFIT",
        formula_fn  = lambda c: f"={cl(c)}{rev_row}",
        indent=1, bold=True,
        fill=FILL_SUBTOTAL, fmt=FMT_MONEY_BW,
        border=BORDER_THIN, height=16,
    )
    spacer(8)

    # ---- EXPENSES ----
    write_section_header("EXPENSES")

    total_exp_rows = []   # row numbers that feed into TOTAL EXPENSES

    for cat in EXPENSE_CATS:
        cat_data = expenses.get(cat, {})
        if not any(cat_data.get(m, 0.0) for m in ALL_MONTHS):
            continue

        if cat == "Meals & Entertainment":
            # Gross M&E row (data)
            me_row = write_data_row(
                "Meals & Entertainment", cat_data,
                display_sign=-1, indent=2, height=15,
            )
            # 50% limitation sub-row (formula = gross / 2)
            adj_row = write_formula_row(
                "  50% Meals Limitation  (non-deductible)",
                formula_fn = lambda c, me=me_row: f"={cl(c)}{me}/2",
                indent=4, italic=True,
                fill=FILL_SUBROW, fmt=FMT_MONEY_BW,
            )
            # Deductible sub-row (formula = gross - adj)
            ded_row = write_formula_row(
                "  Meals & Entertainment  (deductible)",
                formula_fn = lambda c, me=me_row, adj=adj_row:
                               f"={cl(c)}{me}-{cl(c)}{adj}",
                indent=4, italic=True,
                fill=FILL_SUBROW, fmt=FMT_MONEY_BW,
            )
            total_exp_rows.append(ded_row)   # only the deductible half

        else:
            r = write_data_row(cat, cat_data,
                               display_sign=-1, indent=2, height=15)
            total_exp_rows.append(r)

    spacer()

    # ---- TOTAL EXPENSES ----
    def total_exp_formula(c):
        parts = "+".join(f"{cl(c)}{r}" for r in total_exp_rows)
        return f"={parts}"

    total_exp_row = write_formula_row(
        "TOTAL EXPENSES", total_exp_formula,
        indent=1, bold=True,
        fill=FILL_SUBTOTAL, fmt=FMT_MONEY_BW,
        border=BORDER_THIN, height=16,
    )
    spacer(8)

    # ---- NET INCOME ----
    write_formula_row(
        "NET INCOME",
        formula_fn = lambda c: f"={cl(c)}{gp_row}-{cl(c)}{total_exp_row}",
        indent=1, bold=True,
        fill=FILL_NET_INCOME, fmt=FMT_MONEY,
        border=BORDER_THIN, height=18,
    )

    # Freeze header rows and label column
    ws.freeze_panes = f"B{header_row + 1}"

    wb.save(OUTPUT_FILE)

    # Console summary
    fy_inc  = sum(income.get(m, 0.0) for m in MONTHS_2025)
    fy_exp  = sum(expenses[cat].get(m, 0.0) for cat in EXPENSE_CATS for m in MONTHS_2025)
    fy_me   = sum(expenses["Meals & Entertainment"].get(m, 0.0) for m in MONTHS_2025)
    fy_net  = fy_inc + fy_exp - (fy_me * 0.5)   # adjust for 50% M&E

    ytd_inc = sum(income.get(m, 0.0) for m in MONTHS_2026)
    ytd_exp = sum(expenses[cat].get(m, 0.0) for cat in EXPENSE_CATS for m in MONTHS_2026)
    ytd_me  = sum(expenses["Meals & Entertainment"].get(m, 0.0) for m in MONTHS_2026)
    ytd_net = ytd_inc + ytd_exp - (ytd_me * 0.5)

    print(f"Written: {OUTPUT_FILE}\n")
    print(f"{'':32} {'FY 2025':>12}  {'2026 YTD':>12}")
    print(f"{'Revenue':32} ${fy_inc:>11,.2f}  ${ytd_inc:>11,.2f}")
    print(f"{'Total Deductible Expenses':32} ${-fy_exp + fy_me*0.5:>11,.2f}  ${-ytd_exp + ytd_me*0.5:>11,.2f}")
    print(f"{'Net Income':32} ${fy_net:>11,.2f}  ${ytd_net:>11,.2f}")
    fy_margin  = f"{fy_net/fy_inc*100:>10.1f}%"  if fy_inc  else "         n/a"
    ytd_margin = f"{ytd_net/ytd_inc*100:>10.1f}%" if ytd_inc else "         n/a"
    print(f"{'Net Margin':32} {fy_margin}  {ytd_margin}")


if __name__ == "__main__":
    build_pl()
