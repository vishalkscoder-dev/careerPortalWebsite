from unittest.mock import patch, MagicMock
from django.test import SimpleTestCase, TestCase
from companies.models import Company
from companies.verification import (
    extract_domain,
    is_safe_url,
    safe_fetch_website_intelligence,
    verifyCompany,
)


class AICompanyIntelligenceUnitTests(SimpleTestCase):
    """
    In-memory unit tests for domain extraction, SSRF security, website intelligence,
    and verification scoring without database dependency.
    """

    def test_domain_extraction(self):
        self.assertEqual(extract_domain("https://www.google.com/about"), "google.com")
        self.assertEqual(extract_domain("http://stripe.com:443/careers"), "stripe.com")
        self.assertEqual(extract_domain("recruiter@stripe.com", is_email=True), "stripe.com")
        self.assertEqual(extract_domain("user@gmail.com", is_email=True), "gmail.com")

    def test_ssrf_protection_blocks_localhost_and_private_ips(self):
        # Localhost strings
        is_safe, reason, _ = is_safe_url("http://localhost:8000/admin")
        self.assertFalse(is_safe)
        self.assertIn("blocked", reason.lower())

        is_safe, reason, _ = is_safe_url("http://127.0.0.1:5000/internal")
        self.assertFalse(is_safe)
        self.assertIn("blocked", reason.lower())

        # Malformed scheme
        is_safe, reason, _ = is_safe_url("file:///etc/passwd")
        self.assertFalse(is_safe)
        self.assertIn("unsupported", reason.lower())

    def test_invalid_website_url_handles_gracefully(self):
        # Invalid URL syntax should not crash
        intel = safe_fetch_website_intelligence("invalid://malformed_url!@#", company_name="Test")
        self.assertFalse(intel['is_reachable'])
        self.assertFalse(intel['is_valid_url'])

    def test_missing_website_handles_gracefully(self):
        intel = safe_fetch_website_intelligence("", company_name="Test")
        self.assertFalse(intel['is_provided'])
        self.assertFalse(intel['is_reachable'])
        self.assertEqual(intel['url'], '')

    @patch('companies.verification.check_domain_dns')
    @patch('companies.verification.safe_fetch_website_intelligence')
    def test_verification_free_email_not_fraud(self, mock_web_intel, mock_dns):
        mock_web_intel.return_value = {
            'is_provided': False,
            'is_valid_url': False,
            'is_reachable': False,
            'status_code': None,
            'uses_https': False,
            'domain': '',
            'url': '',
            'title': '',
            'description': '',
            'has_about_page': False,
            'about_url': '',
            'has_contact_page': False,
            'contact_url': '',
            'has_careers_page': False,
            'careers_url': '',
            'founding_year': None,
            'name_in_content': False,
            'ssrf_safe': True,
            'error_message': 'No website provided',
        }
        mock_dns.return_value = (False, "Free email")

        company = MagicMock()
        company.id = 1
        company.companyName = "Apex Studio"
        company.email = "apexstudio@gmail.com"
        company.website = ""
        company.address = "123 Market Street, Suite 400, San Francisco, CA"
        company.phone = "+1-555-0199"
        company.description = "A creative design and engineering studio building modern web platforms."
        company.logo = None
        company.isApproved = False
        company.isBlocked = False
        company.save = MagicMock()

        report = verifyCompany(company)

        # Must flag free email provider
        self.assertTrue(report['email_check']['is_free_mail'])
        # Must NOT classify company as automatic High Risk / Fraud
        self.assertIn(report['status'], ['Needs Review', 'Low Risk'])
        # Recommendation must not say 'fake' or 'fraud'
        self.assertNotIn("fake", report['recommendation'].lower())
        self.assertNotIn("fraud", report['recommendation'].lower())

    @patch('companies.verification.check_domain_dns')
    @patch('companies.verification.safe_fetch_website_intelligence')
    def test_very_little_public_information_low_coverage(self, mock_web_intel, mock_dns):
        mock_web_intel.return_value = {
            'is_provided': False,
            'is_valid_url': False,
            'is_reachable': False,
            'status_code': None,
            'uses_https': False,
            'domain': '',
            'url': '',
            'title': '',
            'description': '',
            'has_about_page': False,
            'about_url': '',
            'has_contact_page': False,
            'contact_url': '',
            'has_careers_page': False,
            'careers_url': '',
            'founding_year': None,
            'name_in_content': False,
            'ssrf_safe': True,
            'error_message': 'No website',
        }
        mock_dns.return_value = (False, "No DNS")

        company = MagicMock()
        company.id = 2
        company.companyName = "X"
        company.email = "x@yahoo.com"
        company.website = ""
        company.address = ""
        company.phone = ""
        company.description = ""
        company.logo = None
        company.isApproved = False
        company.isBlocked = False
        company.save = MagicMock()

        report = verifyCompany(company)

        # Coverage should be very low (<45%)
        self.assertLess(report['evidence_coverage'], 45)
        # Recommendation must highlight insufficient public evidence
        self.assertIn("insufficient public evidence", report['recommendation'].lower())

    @patch('companies.verification.check_domain_dns')
    @patch('companies.verification.safe_fetch_website_intelligence')
    def test_strong_company_credentials_high_score(self, mock_web_intel, mock_dns):
        mock_web_intel.return_value = {
            'is_provided': True,
            'is_valid_url': True,
            'is_reachable': True,
            'status_code': 200,
            'uses_https': True,
            'domain': 'stripe.com',
            'url': 'https://stripe.com',
            'title': 'Stripe | Financial Infrastructure for the Internet',
            'description': 'Stripe powers online and in-person financial transactions globally.',
            'has_about_page': True,
            'about_url': 'https://stripe.com/about',
            'has_contact_page': True,
            'contact_url': 'https://stripe.com/contact',
            'has_careers_page': True,
            'careers_url': 'https://stripe.com/careers',
            'founding_year': 2010,
            'name_in_content': True,
            'ssrf_safe': True,
            'error_message': None,
        }
        mock_dns.return_value = (True, "Public DNS active")

        company = MagicMock()
        company.id = 3
        company.companyName = "Stripe"
        company.email = "recruiter@stripe.com"
        company.website = "https://stripe.com"
        company.address = "354 Oyster Point Blvd, South San Francisco, CA 94080"
        company.phone = "+1-888-926-2289"
        company.description = "Stripe is a technology company that builds economic infrastructure for the internet."
        company.logo = MagicMock()
        company.isApproved = True
        company.isBlocked = False
        company.save = MagicMock()

        report = verifyCompany(company)

        # High verification score and high evidence coverage
        self.assertGreaterEqual(report['score'], 80)
        self.assertGreaterEqual(report['evidence_coverage'], 80)
        self.assertEqual(report['status'], "Low Risk")
        self.assertEqual(report['status_label'], "Verified")
        # Check that founding year was captured from website
        self.assertEqual(report['history_records']['founding_year'], 2010)
        # Check that real sources are provided
        self.assertGreaterEqual(len(report['sources']), 3)
        # Check category scores are calculated
        self.assertGreaterEqual(report['categories']['identity']['score'], 15)
        self.assertGreaterEqual(report['categories']['website']['score'], 15)
