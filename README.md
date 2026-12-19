# Horizon-AI

An MSME loan application assistant: it builds the document checklist for a
given loan and lender type, analyses the gaps in a business's file, scores
application readiness, and generates a one-page application package
summary a loan officer could read.

Independent prototype; not affiliated with any company of a similar name.

## What it does

- **Business profile input** — registration type (unregistered, business
  name, limited company), years operating, monthly revenue and expenses,
  existing monthly debt service, bank account age, tax clearance status,
  collateral type, and documents already held.
- **Document checklist engine** — required documents vary by loan type
  (working capital, asset finance, invoice discounting) and by lender
  type (microfinance bank, commercial bank, fintech lender): CAC
  certificate and status report, TIN, 6- or 12-month bank statements,
  financial statements, tax clearance, BVN, owner ID, utility bill,
  collateral documents, asset invoices, receivables schedules, guarantor
  papers and more. Documents a profile implies — a limited company holds
  its CAC certificate, 14 months of bank account implies 12-month
  statements — are credited automatically.
- **Gap analysis** — every missing document is graded blocker or
  nice-to-have, with how to fix it and a typical number of days that fix
  takes, so the fastest realistic ready date can be estimated.
- **Readiness score** — a 0–100 blend of document completeness (blockers
  weighted three times nice-to-haves) and trading strength (years
  operating, bank history, debt-service coverage).
- **Application package summary** — business snapshot, requested amount
  versus revenue multiple, amortising monthly payment, debt-service
  coverage from monthly cashflow, a held/missing document table, and the
  gap list, as plain text.

## Run it

```bash
python3 app.py
python3 -m unittest discover tests -v
```

Python 3 standard library only. No installs, no API keys, fully offline.

The demo profiles a Kano grain-trading company applying for ₦5,000,000
of working capital from a commercial bank, prints its gaps, readiness and
full package summary, then contrasts the same business at a microfinance
bank — less paper, higher assumed pricing.

## Scope and limitations

- This is a **preparation and checklist tool, not a lender**. It does not
  submit applications, check credit bureaus, or guarantee approval;
  readiness is an organisational score, not a credit decision.
- Document requirements are **typical patterns** for Nigerian lender
  types. Actual requirements vary by lender, product, amount and the
  borrower's risk profile, and change over time — always confirm the
  current checklist with the lender.
- Debt-service coverage uses the profile's stated monthly revenue and
  expenses and an assumed interest rate for the payment calculation;
  real pricing, fees and repayment structures will differ.
- Fix-time estimates (for example ~21 days for tax clearance) are rough
  planning figures, not commitments from any agency.
