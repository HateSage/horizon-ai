"""Horizon-AI: MSME loan application package, document checklist and gaps.

Given a business profile and a loan request, the engine works out which
documents a given lender type typically requires for a given loan type,
flags what is missing (blocker vs nice-to-have, how to fix it, how many
days that usually takes), scores application readiness, and renders a
one-page package summary a loan officer could read: business snapshot,
requested amount vs revenue multiple, debt-service coverage from monthly
cashflow, and a document status table.

Preparation tool only -- it does not lend and cannot guarantee approval.
Standard library only, fully offline.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# --------------------------------------------------------------- catalogue
# document key -> (label, how to fix if missing, typical days to obtain)
DOCUMENTS: dict[str, tuple[str, str, int]] = {
    "cac_certificate": ("CAC certificate (business name / incorporation)",
                        "Register the business name or company with the Corporate Affairs Commission", 14),
    "cac_status_report": ("CAC status report / particulars of directors",
                          "Request a status report from CAC for the registered entity", 7),
    "tin": ("Tax Identification Number (TIN)",
            "Register for a TIN with FIRS / state internal revenue service", 5),
    "tax_clearance": ("Tax clearance certificate (last 3 years)",
                      "File outstanding returns and request clearance from the tax authority", 21),
    "bank_statements_6m": ("Bank statements, last 6 months",
                           "Download stamped statements from the business bank account", 2),
    "bank_statements_12m": ("Bank statements, last 12 months",
                            "Download stamped statements from the business bank account", 2),
    "financial_statements": ("Financial statements (management accounts / audited)",
                             "Have an accountant prepare at least 1 year of management accounts", 14),
    "bvn": ("BVN of owner / directors",
            "Enrol for BVN at any bank branch with a valid ID", 1),
    "owner_id": ("Valid ID of owner / directors (NIN slip, passport, licence)",
                 "Renew or obtain a government-issued ID", 7),
    "utility_bill": ("Utility bill for business address (<=3 months old)",
                     "Get a recent PHCN/water/waste bill showing the business address", 3),
    "collateral_docs": ("Collateral documents (C of O / deed / vehicle papers)",
                        "Perfect title documents for the asset offered as security", 30),
    "asset_invoice": ("Pro-forma invoice for the asset to be financed",
                      "Get a pro-forma invoice from the equipment/vehicle supplier", 3),
    "invoices_receivables": ("Invoices / receivables schedule to be discounted",
                             "Compile signed invoices and an ageing schedule of receivables", 4),
    "guarantor": ("Guarantor form + guarantor ID and statement",
                  "Identify a creditworthy guarantor and collect their documents", 5),
    "business_plan": ("Business plan / cashflow projection",
                      "Write a short plan with 12-month cashflow projections", 7),
    "tenancy_agreement": ("Tenancy agreement / proof of business premises",
                          "Get a signed tenancy agreement or landlord consent letter", 5),
    "passport_photos": ("Passport photographs of owner / directors",
                        "Take passport photographs at any studio", 1),
}

REGISTRATION_TYPES = ("unregistered", "business_name", "limited_company")
LOAN_TYPES = ("working_capital", "asset_finance", "invoice_discounting")
LENDER_TYPES = ("microfinance_bank", "commercial_bank", "fintech_lender")

# Documents every lender wants for every loan type.
BASE_DOCS = ["bvn", "owner_id", "utility_bill", "passport_photos", "tin"]

# Extra documents by loan type.
LOAN_DOCS = {
    "working_capital": ["bank_statements_6m", "business_plan"],
    "asset_finance": ["bank_statements_6m", "asset_invoice", "collateral_docs"],
    "invoice_discounting": ["bank_statements_6m", "invoices_receivables",
                            "financial_statements"],
}

# Extra documents by lender type (commercial banks ask for the most paper).
LENDER_DOCS = {
    "microfinance_bank": ["guarantor", "tenancy_agreement"],
    "commercial_bank": ["bank_statements_12m", "financial_statements",
                        "tax_clearance", "collateral_docs"],
    "fintech_lender": ["bank_statements_6m"],
}

# Documents that are nice-to-have rather than blockers when missing.
NICE_TO_HAVE = {"business_plan", "passport_photos", "tenancy_agreement",
                "cac_status_report"}


# ------------------------------------------------------------------- input
@dataclass
class BusinessProfile:
    name: str
    location: str
    sector: str
    registration_type: str            # one of REGISTRATION_TYPES
    years_operating: float
    monthly_revenue: float            # naira
    monthly_expenses: float           # naira, incl. stock, rent, wages
    existing_monthly_debt_service: float = 0.0   # naira/month already owed
    bank_account_months: int = 0      # months the business account has run
    tax_clearance: bool = False
    collateral_type: str = "none"     # none | land | building | vehicle | equipment | stock
    documents_held: set[str] = field(default_factory=set)

    def __post_init__(self):
        if self.registration_type not in REGISTRATION_TYPES:
            raise ValueError(f"registration_type must be one of {REGISTRATION_TYPES}")
        if self.monthly_revenue < 0 or self.monthly_expenses < 0:
            raise ValueError("revenue/expenses cannot be negative")

    @property
    def monthly_cashflow(self) -> float:
        return self.monthly_revenue - self.monthly_expenses


@dataclass
class LoanRequest:
    loan_type: str                    # one of LOAN_TYPES
    lender_type: str                  # one of LENDER_TYPES
    amount: float                     # naira
    tenor_months: int
    annual_rate_pct: float = 30.0     # assumed pricing for DSCR maths

    def __post_init__(self):
        if self.loan_type not in LOAN_TYPES:
            raise ValueError(f"loan_type must be one of {LOAN_TYPES}")
        if self.lender_type not in LENDER_TYPES:
            raise ValueError(f"lender_type must be one of {LENDER_TYPES}")
        if self.amount <= 0 or self.tenor_months <= 0:
            raise ValueError("amount and tenor must be positive")

    @property
    def monthly_payment(self) -> float:
        """Amortising monthly payment at the assumed rate."""
        r = self.annual_rate_pct / 100.0 / 12.0
        if r == 0:
            return self.amount / self.tenor_months
        return self.amount * r / (1 - (1 + r) ** -self.tenor_months)


# ------------------------------------------------------------------ engine
@dataclass
class Gap:
    document: str
    label: str
    severity: str                     # blocker | nice_to_have
    fix: str
    est_days: int


def required_documents(profile: BusinessProfile, loan: LoanRequest) -> list[str]:
    """Ordered, de-duplicated checklist for this profile + loan + lender."""
    docs: list[str] = []

    def add(key: str) -> None:
        if key not in docs:
            docs.append(key)

    for key in BASE_DOCS + LOAN_DOCS[loan.loan_type] + LENDER_DOCS[loan.lender_type]:
        add(key)
    # Registration drives CAC paper: an unregistered business must register
    # first for any formal lender; a limited company also shows directors.
    add("cac_certificate")
    if profile.registration_type == "limited_company":
        add("cac_status_report")
    # A 12-month statement requirement satisfies the 6-month one.
    if "bank_statements_12m" in docs and "bank_statements_6m" in docs:
        docs.remove("bank_statements_6m")
    return docs


def held_documents(profile: BusinessProfile) -> set[str]:
    """Documents the business effectively holds, including implied ones:
    a registered business holds its CAC certificate, tax clearance status
    implies the certificate, and enough bank history implies statements."""
    held = set(profile.documents_held)
    if profile.registration_type != "unregistered":
        held.add("cac_certificate")
    if profile.tax_clearance:
        held.add("tax_clearance")
        held.add("tin")
    if profile.bank_account_months >= 6:
        held.add("bank_statements_6m")
    if profile.bank_account_months >= 12:
        held.add("bank_statements_12m")
    return held


def gap_analysis(profile: BusinessProfile, loan: LoanRequest) -> list[Gap]:
    held = held_documents(profile)
    gaps: list[Gap] = []
    for key in required_documents(profile, loan):
        if key in held:
            continue
        label, fix, days = DOCUMENTS[key]
        # Collateral paper is only a blocker if there is no collateral at
        # all behind a secured product; with an asset named it is fixable
        # paperwork, still a blocker for disbursement either way.
        severity = "nice_to_have" if key in NICE_TO_HAVE else "blocker"
        if key == "collateral_docs" and profile.collateral_type == "none":
            fix = ("No collateral offered: identify land, a building, vehicle "
                   "or equipment to secure the facility, or target an "
                   "unsecured product instead")
        gaps.append(Gap(key, label, severity, fix, days))
    # Blockers first, longest fix first within each severity.
    gaps.sort(key=lambda g: (g.severity != "blocker", -g.est_days))
    return gaps


def readiness_score(profile: BusinessProfile, loan: LoanRequest) -> dict:
    """0-100 readiness: document completeness (blockers weighted x3) blended
    with trading strength (years, bank history, cashflow headroom)."""
    required = required_documents(profile, loan)
    held = held_documents(profile)
    weight = {k: (1 if k in NICE_TO_HAVE else 3) for k in required}
    doc_pct = (100.0 * sum(w for k, w in weight.items() if k in held)
               / sum(weight.values())) if required else 100.0

    strength = 0.0
    strength += min(profile.years_operating, 5) / 5 * 30        # track record
    strength += min(profile.bank_account_months, 12) / 12 * 30  # bank history
    dscr = debt_service_coverage(profile, loan)
    strength += max(0.0, min(dscr, 2.0)) / 2.0 * 40             # repayment cover

    score = round(0.65 * doc_pct + 0.35 * strength)
    verdict = ("ready to apply" if score >= 80 else
               "close -- clear the blockers first" if score >= 55 else
               "not ready -- build the file before applying")
    return {"score_pct": score, "document_pct": round(doc_pct),
            "strength_pct": round(strength), "verdict": verdict}


def debt_service_coverage(profile: BusinessProfile, loan: LoanRequest) -> float:
    """Monthly cashflow / (existing + new monthly debt service)."""
    total_service = profile.existing_monthly_debt_service + loan.monthly_payment
    if total_service <= 0:
        return float("inf")
    return profile.monthly_cashflow / total_service


def naira(amount: float) -> str:
    return f"₦{amount:,.0f}"


def package_summary(profile: BusinessProfile, loan: LoanRequest) -> str:
    """The one-page text package a loan officer could read."""
    required = required_documents(profile, loan)
    held = held_documents(profile)
    gaps = gap_analysis(profile, loan)
    ready = readiness_score(profile, loan)
    dscr = debt_service_coverage(profile, loan)
    revenue_multiple = loan.amount / (profile.monthly_revenue * 12) \
        if profile.monthly_revenue else float("inf")
    months_of_revenue = loan.amount / profile.monthly_revenue \
        if profile.monthly_revenue else float("inf")

    lines = [
        "=" * 68,
        "HORIZON-AI LOAN APPLICATION PACKAGE SUMMARY",
        "=" * 68,
        "BUSINESS SNAPSHOT",
        f"  Business        : {profile.name} ({profile.sector}, {profile.location})",
        f"  Registration    : {profile.registration_type.replace('_', ' ')}",
        f"  Years operating : {profile.years_operating:g}",
        f"  Monthly revenue : {naira(profile.monthly_revenue)}",
        f"  Monthly expenses: {naira(profile.monthly_expenses)}",
        f"  Monthly cashflow: {naira(profile.monthly_cashflow)}",
        f"  Bank account age: {profile.bank_account_months} months",
        f"  Tax clearance   : {'yes' if profile.tax_clearance else 'no'}",
        f"  Collateral      : {profile.collateral_type}",
        "",
        "FACILITY REQUESTED",
        f"  Type / lender   : {loan.loan_type.replace('_', ' ')} / "
        f"{loan.lender_type.replace('_', ' ')}",
        f"  Amount          : {naira(loan.amount)} over {loan.tenor_months} months "
        f"at an assumed {loan.annual_rate_pct:g}% p.a.",
        f"  Monthly payment : {naira(loan.monthly_payment)}",
        f"  Amount vs annual revenue: {revenue_multiple:.2f}x "
        f"({months_of_revenue:.1f} months of revenue)",
        f"  Existing debt service   : {naira(profile.existing_monthly_debt_service)}/month",
        f"  Debt-service coverage   : {dscr:.2f}x "
        f"({'comfortable' if dscr >= 1.5 else 'tight' if dscr >= 1.0 else 'INSUFFICIENT'})",
        "",
        f"DOCUMENT CHECKLIST ({len([k for k in required if k in held])}/"
        f"{len(required)} held)",
    ]
    for key in required:
        mark = "HELD   " if key in held else "MISSING"
        lines.append(f"  [{mark}] {DOCUMENTS[key][0]}")
    lines += ["", f"GAPS TO CLEAR ({len(gaps)})"]
    if not gaps:
        lines.append("  None -- file is complete for this lender type.")
    for gap in gaps:
        lines.append(f"  - [{gap.severity.replace('_', ' ')}] {gap.label}: "
                     f"{gap.fix} (~{gap.est_days} days)")
    if gaps:
        # Fixes can run in parallel; the critical path is the longest one.
        lines.append(f"  Fastest realistic ready date: ~{max(g.est_days for g in gaps)} "
                     f"days if fixes run in parallel.")
    lines += [
        "",
        f"READINESS: {ready['score_pct']}% "
        f"(documents {ready['document_pct']}%, trading strength "
        f"{ready['strength_pct']}%) -- {ready['verdict']}",
        "=" * 68,
    ]
    return "\n".join(lines)


# -------------------------------------------------------------------- demo
def demo() -> None:
    profile = BusinessProfile(
        name="Alhaji Musa Grains Ltd",
        location="Kano",
        sector="grain trading (maize, sorghum, millet)",
        registration_type="limited_company",
        years_operating=6,
        monthly_revenue=4_200_000,
        monthly_expenses=3_450_000,
        existing_monthly_debt_service=120_000,
        bank_account_months=14,
        tax_clearance=False,
        collateral_type="building",
        documents_held={"bvn", "owner_id", "utility_bill", "passport_photos",
                        "tin", "financial_statements"},
    )
    loan = LoanRequest(loan_type="working_capital",
                       lender_type="commercial_bank",
                       amount=5_000_000, tenor_months=12, annual_rate_pct=28.0)

    print("Horizon-AI demo: Kano grain trader applying for ₦5,000,000 "
          "working capital from a commercial bank\n")
    print(package_summary(profile, loan))

    # Contrast: the same business at a microfinance bank needs less paper.
    mfb_loan = LoanRequest(loan_type="working_capital",
                           lender_type="microfinance_bank",
                           amount=5_000_000, tenor_months=12, annual_rate_pct=36.0)
    mfb_ready = readiness_score(profile, mfb_loan)
    mfb_gaps = gap_analysis(profile, mfb_loan)
    print(f"\nSame business, microfinance bank instead: readiness "
          f"{mfb_ready['score_pct']}% with {len(mfb_gaps)} gap(s) "
          f"({', '.join(g.document for g in mfb_gaps) or 'none'}), "
          f"but payment rises to {naira(mfb_loan.monthly_payment)}/month "
          f"at 36% p.a.")
    ready = readiness_score(profile, loan)
    print(f"\nHeadline: commercial-bank readiness {ready['score_pct']}%, "
          f"DSCR {debt_service_coverage(profile, loan):.2f}x on a "
          f"{naira(loan.monthly_payment)}/month payment; blockers are "
          f"{', '.join(g.document for g in gap_analysis(profile, loan) if g.severity == 'blocker')}.")


if __name__ == "__main__":
    demo()
