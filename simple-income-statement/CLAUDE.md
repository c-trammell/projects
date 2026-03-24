# Meridian Consulting

This file provides context for the `meridian-consulting` repository. It describes the business, its services, key relationships, and the structure of this repo to help orient any AI assistant or collaborator working within this workspace.

---

## Business Overview

**Business Name:** Meridian Consulting
**Structure:** Sole Proprietorship
**Type:** Executive Consulting Firm

Meridian Consulting provides high-level operational and strategic support to business leadership. The firm operates as an embedded executive resource, offering clients the expertise of a seasoned operator without the overhead of a full-time hire.

---

## Services Offered

- Executive Operations
- Chief of Staff Support
- Account Management
- Marketing & Brand Management
- Sales & CRM Control
- Document Control & Process Management

---

## Industries Served

- **Primary:** B2B Food Service
  - Specialty focus on private, family-owned manufacturers in the specialty food segment

---

## Owner & Principal Consultant

**Alex Rivera** — Founder & Owner
- Serves as the primary point of contact and lead consultant on all engagements
- Responsible for all client deliverables, operations, and business management

---

## Key Client Contacts

### Hartwell Food Group *(Primary Client)*

| Name | Title |
|---|---|
| Marcus Chen | Owner / Founder |
| Sarah Chen | Co-Owner |

---

## Repository Structure

```
meridian-consulting/
├── CLAUDE.md                   ← You are here. Business context and repo guide.
└── finance/
    ├── bofa-transactions/      ← Monthly credit card statements (CSV)
    │                              Documents business spending by month
    └── fidelity-transactions/  ← Year-to-date transaction extract (CSV)
                                   Records invoice payments received
```

### Finance Folder — Purpose & Goals

The `finance/` directory contains transaction history used to manage and analyze business financials.

**Data Sources:**
- `bofa-transactions/` — Bank of America monthly credit card statements exported as CSV files. These capture business expenses and spending activity on a month-by-month basis.
- `fidelity-transactions/` — Fidelity year-to-date extract exported as CSV. This captures incoming invoice payments and serves as the primary record of business income.
- `archive/` - do not use; old files that are not applicable to workflow.

**Goals:**
- Verify and reconcile income against invoice records
- Build a complete **Profit & Loss (P&L) Statement** for the business
  - Reported by month
  - Reported by year
