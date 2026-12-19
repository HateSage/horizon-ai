import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import (BusinessProfile, LoanRequest, debt_service_coverage,
                 gap_analysis, held_documents, package_summary,
                 readiness_score, required_documents)


def kano_profile(**overrides):
    base = dict(
        name="Alhaji Musa Grains Ltd", location="Kano",
        sector="grain trading", registration_type="limited_company",
        years_operating=6, monthly_revenue=4_200_000,
        monthly_expenses=3_450_000, existing_monthly_debt_service=120_000,
        bank_account_months=14, tax_clearance=False,
        collateral_type="building",
        documents_held={"bvn", "owner_id", "utility_bill",
                        "passport_photos", "tin", "financial_statements"},
    )
    base.update(overrides)
    return BusinessProfile(**base)


def commercial_loan():
    return LoanRequest("working_capital", "commercial_bank",
                       5_000_000, 12, annual_rate_pct=28.0)


class TestHorizon(unittest.TestCase):
    def test_commercial_bank_wants_more_paper_than_fintech(self):
        profile = kano_profile()
        commercial = required_documents(profile, commercial_loan())
        fintech = required_documents(
            profile, LoanRequest("working_capital", "fintech_lender",
                                 5_000_000, 12))
        self.assertGreater(len(commercial), len(fintech))
        self.assertIn("tax_clearance", commercial)
        self.assertIn("bank_statements_12m", commercial)
        self.assertNotIn("bank_statements_6m", commercial)  # 12m supersedes 6m

    def test_loan_type_changes_checklist(self):
        profile = kano_profile()
        asset = required_documents(
            profile, LoanRequest("asset_finance", "microfinance_bank",
                                 3_000_000, 24))
        invoice = required_documents(
            profile, LoanRequest("invoice_discounting", "microfinance_bank",
                                 3_000_000, 6))
        self.assertIn("asset_invoice", asset)
        self.assertIn("invoices_receivables", invoice)
        self.assertNotIn("asset_invoice", invoice)

    def test_gap_analysis_flags_blockers_with_fixes(self):
        gaps = gap_analysis(kano_profile(), commercial_loan())
        by_doc = {g.document: g for g in gaps}
        self.assertIn("tax_clearance", by_doc)
        self.assertEqual(by_doc["tax_clearance"].severity, "blocker")
        self.assertGreater(by_doc["tax_clearance"].est_days, 0)
        self.assertTrue(all(g.fix for g in gaps))
        # Blockers sort before nice-to-haves.
        severities = [g.severity for g in gaps]
        self.assertEqual(severities, sorted(severities, key=lambda s: s != "blocker"))

    def test_implied_documents_from_profile(self):
        held = held_documents(kano_profile())
        self.assertIn("cac_certificate", held)        # limited company
        self.assertIn("bank_statements_12m", held)    # 14 months of account
        self.assertNotIn("tax_clearance", held)
        unregistered = held_documents(kano_profile(
            registration_type="unregistered", bank_account_months=2))
        self.assertNotIn("cac_certificate", unregistered)
        self.assertNotIn("bank_statements_6m", unregistered)

    def test_dscr_and_payment_maths(self):
        profile, loan = kano_profile(), commercial_loan()
        self.assertGreater(loan.monthly_payment, 5_000_000 / 12)  # interest on top
        dscr = debt_service_coverage(profile, loan)
        expected = 750_000 / (120_000 + loan.monthly_payment)
        self.assertAlmostEqual(dscr, expected, places=6)
        self.assertGreater(dscr, 1.0)
        zero_rate = LoanRequest("working_capital", "fintech_lender",
                                1_200_000, 12, annual_rate_pct=0)
        self.assertEqual(zero_rate.monthly_payment, 100_000)

    def test_readiness_rewards_complete_files(self):
        loan = commercial_loan()
        incomplete = readiness_score(kano_profile(), loan)["score_pct"]
        complete_profile = kano_profile(
            tax_clearance=True,
            documents_held=set(required_documents(kano_profile(), loan)))
        complete = readiness_score(complete_profile, loan)
        self.assertGreater(complete["score_pct"], incomplete)
        self.assertEqual(complete["document_pct"], 100)
        self.assertEqual(gap_analysis(complete_profile, loan), [])

    def test_package_summary_contains_key_numbers(self):
        text = package_summary(kano_profile(), commercial_loan())
        self.assertIn("Alhaji Musa Grains Ltd", text)
        self.assertIn("₦5,000,000", text)
        self.assertIn("Debt-service coverage", text)
        self.assertIn("DOCUMENT CHECKLIST", text)
        self.assertIn("MISSING", text)
        self.assertIn("READINESS:", text)

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            kano_profile(registration_type="cooperative")
        with self.assertRaises(ValueError):
            LoanRequest("overdraft", "commercial_bank", 1000, 12)
        with self.assertRaises(ValueError):
            LoanRequest("working_capital", "commercial_bank", -5, 12)


if __name__ == "__main__":
    unittest.main()
