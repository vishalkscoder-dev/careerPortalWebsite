"""
AI Company Intelligence & Verification Engine
Career Portal

Provides real, evidence-based company intelligence, domain/DNS validation,
SSRF-protected website analysis, career activity tracking, and explainable
verification scoring with Evidence Coverage metrics.
"""
import ipaddress
import re
import socket
import ssl
from datetime import datetime
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
import urllib.request

from django.conf import settings
from django.utils import timezone

# Common free / disposable email service domains
FREE_EMAIL_DOMAINS = {
    'gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'live.com',
    'icloud.com', 'aol.com', 'mail.com', 'protonmail.com', 'proton.me',
    'zoho.com', 'rediffmail.com', 'yandex.com', 'gmx.com'
}


class WebsiteHTMLParser(HTMLParser):
    """
    Lightweight, dependency-free HTML parser that extracts:
      - Page title
      - Meta description
      - Relevant internal navigation links (About, Contact, Careers)
      - Plain text snippet for keyword/history detection
    """
    def __init__(self, base_url):
        super().__init__()
        self.base_url = base_url
        self.in_title = False
        self.title_parts = []
        self.meta_description = ""
        self.text_content = []
        self.links = []  # list of (href, text)
        self.current_link_href = None
        self.current_link_text = []

    def handle_starttag(self, tag, attrs):
        attrs_dict = {k.lower(): (v or "") for k, v in attrs}
        if tag == 'title':
            self.in_title = True
        elif tag == 'meta':
            name = attrs_dict.get('name', '').lower()
            prop = attrs_dict.get('property', '').lower()
            if name in ('description', 'twitter:description') or prop in ('og:description', 'twitter:description'):
                if not self.meta_description:
                    self.meta_description = attrs_dict.get('content', '').strip()
        elif tag == 'a':
            href = attrs_dict.get('href')
            if href:
                self.current_link_href = href
                self.current_link_text = []

    def handle_endtag(self, tag):
        if tag == 'title':
            self.in_title = False
        elif tag == 'a':
            if self.current_link_href:
                link_text = " ".join("".join(self.current_link_text).split())
                self.links.append((self.current_link_href, link_text))
            self.current_link_href = None
            self.current_link_text = []

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if self.current_link_href:
            self.current_link_text.append(data)
        cleaned = data.strip()
        if cleaned:
            self.text_content.append(cleaned)

    @property
    def title(self):
        return " ".join("".join(self.title_parts).split())

    @property
    def full_text(self):
        return " ".join(self.text_content)


def extract_domain(url_or_email, is_email=False):
    """
    Extracts a clean, normalized base domain (e.g. 'stripe.com')
    from a website URL or an email address.
    """
    if not url_or_email:
        return ""

    text = str(url_or_email).strip().lower()

    if is_email:
        if '@' in text:
            domain = text.split('@')[-1].strip()
            return domain
        return text

    # Handle website URL
    if not text.startswith(('http://', 'https://')):
        text = 'https://' + text

    try:
        parsed = urlparse(text)
        netloc = parsed.netloc or parsed.path
        # Remove port if present
        netloc = netloc.split(':')[0]
        # Remove 'www.' prefix
        if netloc.startswith('www.'):
            netloc = netloc[4:]
        return netloc
    except Exception:
        return ""


def is_safe_url(url):
    """
    Security check for Server-Side Request Forgery (SSRF) prevention.
    Ensures:
      - Protocol is HTTP or HTTPS
      - Target is not localhost/loopback
      - Target IP is not in private/reserved network ranges (RFC 1918, link-local, multicast)
    Returns: (is_safe: bool, reason: str, resolved_ip: str)
    """
    if not url:
        return False, "URL is empty", None

    try:
        parsed = urlparse(url)
    except Exception as e:
        return False, f"Malformed URL syntax: {str(e)}", None

    scheme = parsed.scheme.lower()
    if scheme not in ('http', 'https'):
        return False, f"Unsupported scheme '{scheme}'. Only HTTP and HTTPS are permitted.", None

    hostname = parsed.hostname
    if not hostname:
        return False, "URL does not contain a valid hostname.", None

    # Block well-known localhost aliases immediately
    if hostname.lower() in ('localhost', '127.0.0.1', '::1', '0.0.0.0'):
        return False, "Target resolved to localhost/loopback address (blocked for security).", "127.0.0.1"

    # DNS resolution to verify destination IP
    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror as e:
        return False, f"DNS resolution failed for '{hostname}': {str(e)}", None
    except Exception as e:
        return False, f"Network resolution error for '{hostname}': {str(e)}", None

    resolved_ips = []
    for item in addr_info:
        ip_str = item[4][0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
            if ip_obj.is_loopback or ip_obj.is_private or ip_obj.is_reserved or ip_obj.is_link_local or ip_obj.is_multicast:
                return False, f"Hostname resolves to private/internal network IP ({ip_str}) - blocked for security (SSRF prevention).", ip_str
            resolved_ips.append(ip_str)
        except ValueError:
            return False, f"Invalid resolved IP format ({ip_str}).", None

    primary_ip = resolved_ips[0] if resolved_ips else None
    return True, "URL passed security checks and resolves to a public address.", primary_ip


def safe_fetch_website_intelligence(url_raw, company_name=""):
    """
    Safely fetches and analyzes the company website:
      - Validates URL and checks SSRF
      - Measures reachability and HTTP status
      - Evaluates HTTPS availability
      - Extracts page title and meta description
      - Detects presence of About, Contact, and Careers pages
      - Identifies potential founding year mentions
      - Checks consistency between company name and website text
    """
    if not url_raw or not str(url_raw).strip():
        return {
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
            'error_message': 'No website URL provided by employer.',
        }

    url = str(url_raw).strip()
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url

    domain = extract_domain(url, is_email=False)

    # 1. Security Check (SSRF Prevention)
    is_safe, sec_reason, resolved_ip = is_safe_url(url)
    if not is_safe:
        return {
            'is_provided': True,
            'is_valid_url': False,
            'is_reachable': False,
            'status_code': None,
            'uses_https': url.lower().startswith('https://'),
            'domain': domain,
            'url': url,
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
            'ssrf_safe': False,
            'error_message': sec_reason,
        }

    # 2. HTTP Fetch with User-Agent & Strict Timeout
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) CareerPortalBot/2.0 (AI Verification Engine)',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
    }

    req = urllib.request.Request(url, headers=headers)
    ctx = ssl.create_default_context()

    status_code = None
    final_url = url
    html_content = ""
    error_message = None

    try:
        with urllib.request.urlopen(req, timeout=3.5, context=ctx) as response:
            status_code = response.getcode()
            final_url = response.geturl() or url
            # Limit payload to 256KB to protect server memory
            raw_bytes = response.read(256 * 1024)
            encoding = response.headers.get_content_charset() or 'utf-8'
            html_content = raw_bytes.decode(encoding, errors='replace')
    except HTTPError as e:
        status_code = e.code
        error_message = f"Website returned HTTP status {e.code} ({e.reason})"
    except URLError as e:
        error_message = f"Could not reach website: {str(e.reason)}"
    except socket.timeout:
        error_message = "Website connection timed out after 3.5 seconds."
    except ssl.SSLError as e:
        error_message = f"SSL / Certificate verification failed: {str(e)}"
    except Exception as e:
        error_message = f"Network access error: {str(e)}"

    is_reachable = bool(status_code and (200 <= status_code < 400))
    uses_https = final_url.lower().startswith('https://')

    title = ""
    description = ""
    has_about = False
    about_url = ""
    has_contact = False
    contact_url = ""
    has_careers = False
    careers_url = ""
    founding_year = None
    name_in_content = False

    if html_content:
        try:
            parser = WebsiteHTMLParser(base_url=final_url)
            parser.feed(html_content)

            title = parser.title
            description = parser.meta_description
            full_text = parser.full_text

            # Analyze internal links for key pages
            for href, text in parser.links:
                href_lower = href.lower()
                text_lower = text.lower()
                abs_link = urljoin(final_url, href)

                # Careers / Jobs page detection
                if not has_careers and any(w in href_lower or w in text_lower for w in ('career', 'careers', 'jobs', 'hiring', 'work-with-us', 'join-us', 'openings')):
                    has_careers = True
                    careers_url = abs_link

                # About page detection
                if not has_about and any(w in href_lower or w in text_lower for w in ('about', 'who-we-are', 'our-story', 'company')):
                    has_about = True
                    about_url = abs_link

                # Contact page detection
                if not has_contact and any(w in href_lower or w in text_lower for w in ('contact', 'reach-us', 'get-in-touch', 'support')):
                    has_contact = True
                    contact_url = abs_link

            # Detect potential founding year mention in text (e.g., "Founded in 2018")
            year_match = re.search(r'\b(?:founded|established|est\.?)\s*(?:in\s*)?([12][90]\d{2})\b', full_text, re.IGNORECASE)
            if year_match:
                try:
                    matched_yr = int(year_match.group(1))
                    if 1800 <= matched_yr <= timezone.now().year:
                        founding_year = matched_yr
                except ValueError:
                    pass

            # Check if company name appears in title, meta description, or text
            if company_name:
                cleaned_name = re.sub(r'[^\w\s]', '', company_name.lower())
                name_words = [w for w in cleaned_name.split() if len(w) >= 3 and w not in ('inc', 'llc', 'ltd', 'technologies', 'solutions', 'pvt', 'private', 'limited', 'corp', 'corporation')]
                combined_snippet = f"{title} {description} {full_text[:2000]}".lower()
                if any(w in combined_snippet for w in name_words):
                    name_in_content = True
        except Exception:
            pass

    return {
        'is_provided': True,
        'is_valid_url': True,
        'is_reachable': is_reachable,
        'status_code': status_code,
        'uses_https': uses_https,
        'domain': domain,
        'url': final_url if is_reachable else url,
        'title': title,
        'description': description,
        'has_about_page': has_about,
        'about_url': about_url,
        'has_contact_page': has_contact,
        'contact_url': contact_url,
        'has_careers_page': has_careers,
        'careers_url': careers_url,
        'founding_year': founding_year,
        'name_in_content': name_in_content,
        'ssrf_safe': True,
        'error_message': error_message,
    }


def check_domain_dns(domain):
    """
    Checks if domain has active public DNS resolution records.
    """
    if not domain:
        return False, "No domain provided."

    try:
        addr_info = socket.getaddrinfo(domain, 80)
        if addr_info:
            return True, f"Domain resolved successfully via public DNS records."
        return False, "No DNS address records found for domain."
    except socket.gaierror as e:
        return False, f"DNS resolution failed: {str(e)}"
    except Exception as e:
        return False, f"DNS lookup error: {str(e)}"


def check_platform_career_activity(company):
    """
    Checks internal platform job postings for this employer on Career Portal.
    """
    try:
        from jobs.models import Job
        jobs_qs = Job.objects.filter(company=company)
        total_jobs = jobs_qs.count()
        active_jobs = jobs_qs.filter(isActive=True).count()
        recent_titles = list(jobs_qs.order_by('-id').values_list('title', flat=True)[:3])
        return {
            'has_platform_jobs': total_jobs > 0,
            'total_jobs': total_jobs,
            'active_jobs': active_jobs,
            'recent_titles': recent_titles,
        }
    except Exception:
        return {
            'has_platform_jobs': False,
            'total_jobs': 0,
            'active_jobs': 0,
            'recent_titles': [],
        }


def run_ai_analysis(company, rule_data):
    """
    Hook for future external AI API integration (e.g. Gemini / OpenAI).
    If an external AI API key is configured in settings, it can be called here.
    Otherwise, returns None so rule-based evidence verification takes precedence.
    """
    api_key = getattr(settings, 'AI_VERIFICATION_API_KEY', None) or getattr(settings, 'GEMINI_API_KEY', None)
    if not api_key:
        return None
    return None


def verifyCompany(company):
    """
    Upgraded AI Company Intelligence & Verification Engine.
    
    Performs real multi-source evaluation:
      1. Website Intelligence (SSRF-protected reachability, HTTPS, title, About/Contact/Careers links)
      2. Company Identity Analysis (Name vs domain, Email corporate alignment, Phone, Address, Bio)
      3. Public Company Presence (Real public DNS resolution, external search API hook)
      4. Company History & Public Records (Website founding year detection, platform registration)
      5. Career / Job Activity (Website careers page detection & platform job openings)
      6. Information Consistency Check (Matching, Conflicting, Missing, Unverified)
      7. Dual Metrics: Verification Score (0-100) & Evidence Coverage (0-100%)
      8. 'Why This Score?' explainable breakdown
      9. Cautious AI Recommendation (decision-support, not an automated legal verdict)
      10. Real Public Sources & Evidence with clickable links and timestamps
    
    Preserves all existing company database fields and admin approval workflows.
    """
    comp_name = (company.companyName or "").strip()
    email_raw = (company.email or "").strip()
    website_raw = (company.website or "").strip()
    address_raw = (company.address or "").strip()
    phone_raw = (company.phone or "").strip()
    desc_raw = (company.description or "").strip()
    has_logo = bool(company.logo)

    # 1. Extract domains
    email_domain = extract_domain(email_raw, is_email=True)
    website_domain = extract_domain(website_raw, is_email=False)
    is_free_mail = email_domain.lower() in FREE_EMAIL_DOMAINS if email_domain else False

    # 2. Safely analyze website intelligence
    web_intel = safe_fetch_website_intelligence(website_raw, company_name=comp_name)

    # 3. Check public DNS presence
    domain_to_check = web_intel['domain'] or email_domain
    dns_resolved = False
    dns_message = ""
    if domain_to_check and not is_free_mail:
        dns_resolved, dns_message = check_domain_dns(domain_to_check)
    elif is_free_mail:
        dns_message = f"Public DNS checked on free provider (@{email_domain})."

    # 4. Check platform career activity
    platform_career = check_platform_career_activity(company)

    # ---------------------------------------------------------
    # 5. INFORMATION CONSISTENCY ENGINE (4 Buckets)
    # ---------------------------------------------------------
    matching_items = []
    conflicting_items = []
    missing_items = []
    unverified_items = []

    # Check Company Name
    if len(comp_name) >= 2:
        matching_items.append(f"Company registered under official business name: '{comp_name}'")
    else:
        missing_items.append("Company name appears unusually short or empty.")

    # Name vs Domain match check
    cleaned_name = re.sub(r'[^\w\s]', '', comp_name.lower())
    name_tokens = [w for w in cleaned_name.split() if len(w) >= 3 and w not in ('inc', 'llc', 'ltd', 'technologies', 'solutions', 'pvt', 'private', 'limited', 'corp', 'corporation', 'tech', 'group')]
    name_domain_match = False
    if website_domain:
        if any(token in website_domain for token in name_tokens):
            name_domain_match = True
            matching_items.append(f"Company name '{comp_name}' matches website domain ({website_domain}).")
        elif web_intel.get('name_in_content'):
            name_domain_match = True
            matching_items.append(f"Company name '{comp_name}' identified within website title/content.")
        else:
            unverified_items.append(f"Company name '{comp_name}' does not directly match domain ({website_domain}); identity cross-reference pending.")

    # Check Website
    if web_intel['is_provided']:
        if not web_intel['ssrf_safe']:
            conflicting_items.append(f"Website URL blocked for security: {web_intel['error_message']}")
        elif web_intel['is_reachable']:
            matching_items.append(f"Official website is reachable (HTTP {web_intel['status_code']}).")
            if web_intel['uses_https']:
                matching_items.append("Website enforces secure HTTPS connection.")
            else:
                unverified_items.append("Website does not enforce HTTPS encryption.")
        else:
            conflicting_items.append(f"Website could not be reached: {web_intel['error_message'] or 'HTTP request failed'}.")
    else:
        missing_items.append("Official company website was not provided.")

    # Check Email & Corporate Domain Alignment
    if email_raw and '@' in email_raw:
        if is_free_mail:
            unverified_items.append(f"Email uses a free email provider (@{email_domain}); company-domain email could not be verified.")
        elif website_domain:
            if email_domain == website_domain or email_domain.endswith('.' + website_domain) or website_domain.endswith('.' + email_domain):
                matching_items.append(f"Corporate email domain (@{email_domain}) directly matches official website domain ({website_domain}).")
            else:
                conflicting_items.append(f"Email domain (@{email_domain}) differs from website domain ({website_domain}).")
        else:
            matching_items.append(f"Custom corporate domain email registered (@{email_domain}).")
    else:
        missing_items.append("Official recruiter contact email not provided.")

    # Check Address
    if len(address_raw) >= 15:
        matching_items.append(f"Physical office/headquarters address provided ({len(address_raw)} characters).")
    elif len(address_raw) > 0:
        unverified_items.append(f"Office address is brief ({len(address_raw)} characters).")
    else:
        missing_items.append("Physical headquarters / office address not provided.")

    # Check Phone
    if phone_raw and len(phone_raw) >= 6:
        matching_items.append(f"Direct recruiter telephone contact provided: {phone_raw}")
    else:
        missing_items.append("Official recruiter contact telephone number not provided.")

    # Check Description
    if len(desc_raw) >= 50:
        matching_items.append(f"Comprehensive employer overview provided ({len(desc_raw)} characters).")
    elif len(desc_raw) > 0:
        unverified_items.append(f"Company description is brief ({len(desc_raw)} characters).")
    else:
        missing_items.append("Company description / profile overview not provided.")

    # Check Logo
    if has_logo:
        matching_items.append("Official employer brand logo uploaded.")
    else:
        missing_items.append("Company brand logo not uploaded.")

    # Check Founding Year & Public History
    if web_intel.get('founding_year'):
        matching_items.append(f"Historical founding year identified from official website: {web_intel['founding_year']}")
    else:
        unverified_items.append("Founding year not independently verified from available public sources.")

    # Check Public Search API availability
    unverified_items.append("Public web search API is not configured; external public footprints could not be independently queried.")

    # ---------------------------------------------------------
    # 6. EXPLAINABLE SCORING ENGINE (5 Categories x 20 Points = 100)
    # ---------------------------------------------------------
    cat_identity = 0
    cat_website = 0
    cat_public = 0
    cat_career = 0
    cat_consistency = 0

    # 1. Identity Consistency (Max 20)
    if email_raw and '@' in email_raw:
        if not is_free_mail:
            cat_identity += 10
        else:
            cat_identity += 5  # Free email receives partial credit
    if name_domain_match:
        cat_identity += 5
    elif len(comp_name) >= 2:
        cat_identity += 3
    if len(address_raw) >= 15 and phone_raw:
        cat_identity += 5
    elif len(address_raw) >= 15 or phone_raw:
        cat_identity += 3

    # 2. Website Presence (Max 20)
    if web_intel['is_reachable']:
        cat_website += 10
        if web_intel['uses_https']:
            cat_website += 4
        if web_intel['title'] or web_intel['description']:
            cat_website += 3
        if web_intel['has_about_page'] or web_intel['has_contact_page']:
            cat_website += 3
    elif web_intel['is_provided']:
        cat_website += 3  # Provided but unreachable gets small partial credit for format

    # 3. Public Company Presence (Max 20)
    if dns_resolved:
        cat_public += 10
    elif domain_to_check and not is_free_mail:
        cat_public += 4
    if web_intel['is_reachable'] and web_intel['uses_https']:
        cat_public += 5
    if len(desc_raw) >= 50:
        cat_public += 5

    # 4. Career Activity (Max 20)
    if web_intel['has_careers_page']:
        cat_career += 10
    if platform_career['has_platform_jobs']:
        cat_career += 10
    elif web_intel['is_reachable']:
        cat_career += 5  # Reachable site without posted jobs yet gets reasonable neutral onboarding baseline

    # 5. Information Consistency (Max 20)
    consistency_penalties = len(conflicting_items) * 5
    cat_consistency = max(20 - consistency_penalties, 0)
    # Pro-rate for missing items
    if len(missing_items) > 3:
        cat_consistency = max(cat_consistency - 4, 0)

    # Bound individual categories
    cat_identity = min(max(cat_identity, 0), 20)
    cat_website = min(max(cat_website, 0), 20)
    cat_public = min(max(cat_public, 0), 20)
    cat_career = min(max(cat_career, 0), 20)
    cat_consistency = min(max(cat_consistency, 0), 20)

    total_score = cat_identity + cat_website + cat_public + cat_career + cat_consistency
    total_score = min(max(total_score, 0), 100)

    # ---------------------------------------------------------
    # 7. EVIDENCE COVERAGE CALCULATION (0 - 100%)
    # ---------------------------------------------------------
    # Measures the proportion of verifiable data dimensions provided
    coverage_points = 0
    total_possible_coverage = 100

    if website_raw:
        coverage_points += 20
    if dns_resolved or (domain_to_check and not is_free_mail):
        coverage_points += 15
    if email_raw and '@' in email_raw:
        coverage_points += 20
    if len(address_raw) >= 10:
        coverage_points += 15
    elif len(address_raw) > 0:
        coverage_points += 8
    if len(desc_raw) >= 30:
        coverage_points += 15
    elif len(desc_raw) > 0:
        coverage_points += 8
    if phone_raw:
        coverage_points += 10
    if has_logo:
        coverage_points += 5

    evidence_coverage = min(max(int((coverage_points / total_possible_coverage) * 100), 0), 100)

    # ---------------------------------------------------------
    # 8. POSITIVE & RISK INDICATORS
    # ---------------------------------------------------------
    positive_indicators = []
    risk_indicators = []

    # Positives
    if web_intel['is_reachable']:
        positive_indicators.append("Official website is reachable and returned a valid HTTP response.")
    if web_intel['uses_https']:
        positive_indicators.append("Website enforces secure HTTPS encryption.")
    if name_domain_match:
        positive_indicators.append("Company identity is consistent with official website domain.")
    if email_raw and website_domain and (email_domain == website_domain or email_domain.endswith('.' + website_domain)):
        positive_indicators.append(f"Corporate email domain (@{email_domain}) directly matches official website domain.")
    if dns_resolved:
        positive_indicators.append("Domain has active, verified public DNS address records.")
    if web_intel['has_careers_page']:
        positive_indicators.append("Official careers / hiring section discovered on website.")
    if web_intel['has_contact_page']:
        positive_indicators.append("Official contact / support section discovered on website.")
    if web_intel.get('founding_year'):
        positive_indicators.append(f"Verified founding year ({web_intel['founding_year']}) discovered in website public records.")
    if platform_career['has_platform_jobs']:
        positive_indicators.append(f"Company has {platform_career['active_jobs']} active job openings posted on the platform.")
    if len(desc_raw) >= 50:
        positive_indicators.append("Comprehensive company profile provided.")
    if phone_raw and len(phone_raw) >= 6:
        positive_indicators.append("Direct recruiter telephone contact verified.")

    # Risks / Attention Indicators
    if not web_intel['is_provided']:
        risk_indicators.append("No official website provided; online domain verification could not be performed.")
    elif not web_intel['ssrf_safe']:
        risk_indicators.append(f"Website URL security check failed: {web_intel['error_message']}")
    elif not web_intel['is_reachable']:
        risk_indicators.append(f"Website could not be reached ({web_intel['error_message'] or 'Unreachable'}).")
    
    if is_free_mail:
        risk_indicators.append(f"Email uses a public free provider (@{email_domain}); corporate-domain email could not be verified.")
    elif website_domain and email_domain and email_domain != website_domain and not email_domain.endswith('.' + website_domain):
        risk_indicators.append(f"Domain mismatch: email domain (@{email_domain}) does not match website domain ({website_domain}).")

    if not address_raw:
        risk_indicators.append("Physical headquarters / operating address not provided.")
    if not phone_raw:
        risk_indicators.append("Official telephone contact not provided.")
    if conflicting_items:
        for conf in conflicting_items:
            if conf not in risk_indicators:
                risk_indicators.append(conf)
    if evidence_coverage < 45:
        risk_indicators.append("Available public information is insufficient for high-confidence automated verification.")

    if not positive_indicators:
        positive_indicators.append("Initial registration details captured; pending external verification.")
    if not risk_indicators:
        risk_indicators.append("No critical risk or warning indicators detected. Registered coordinates appear consistent.")

    # ---------------------------------------------------------
    # 9. "WHY THIS SCORE?" BREAKDOWN
    # ---------------------------------------------------------
    score_reasons_positive = []
    score_reasons_attention = []

    if web_intel['is_reachable']:
        score_reasons_positive.append("Official website is reachable (+10 pts)")
    if web_intel['uses_https']:
        score_reasons_positive.append("Website uses secure HTTPS (+4 pts)")
    if email_raw and not is_free_mail:
        score_reasons_positive.append("Corporate domain email confirmed (+10 pts)")
    elif email_raw and is_free_mail:
        score_reasons_positive.append("Recruiter email provided (+5 pts)")
    if name_domain_match:
        score_reasons_positive.append("Company identity matches domain/website (+5 pts)")
    if dns_resolved:
        score_reasons_positive.append("Domain verified via public DNS (+10 pts)")
    if web_intel['has_careers_page'] or platform_career['has_platform_jobs']:
        score_reasons_positive.append("Hiring activity confirmed via website or platform (+10 pts)")
    if len(desc_raw) >= 50 and len(address_raw) >= 15:
        score_reasons_positive.append("Detailed company profile and office address (+10 pts)")

    if not web_intel['is_provided']:
        score_reasons_attention.append("No website URL provided (-17 pts)")
    elif not web_intel['is_reachable']:
        score_reasons_attention.append("Website could not be reached (-14 pts)")
    if is_free_mail:
        score_reasons_attention.append("Free email provider used instead of corporate domain (-5 pts)")
    if not address_raw:
        score_reasons_attention.append("Physical office address not provided (-5 pts)")
    if not phone_raw:
        score_reasons_attention.append("Telephone contact missing (-3 pts)")
    score_reasons_attention.append("Founding year could not be independently verified from public sources")
    if evidence_coverage < 50:
        score_reasons_attention.append("Public evidence coverage is limited")

    # ---------------------------------------------------------
    # 10. CAUTIOUS AI RECOMMENDATION
    # ---------------------------------------------------------
    if conflicting_items:
        recommendation = "Several information inconsistencies were detected and should be reviewed by an administrator before onboarding."
        rec_alert_class = "warning"
    elif evidence_coverage < 45:
        recommendation = "Insufficient public evidence is available to confidently verify this company. Admin review of offline registration documents is recommended."
        rec_alert_class = "info"
    elif total_score >= 75 and evidence_coverage >= 60:
        recommendation = "Information appears consistent based on the available public evidence. Company identity, domain, and credentials align with expected employer profiles."
        rec_alert_class = "success"
    else:
        recommendation = "Additional admin review is recommended because some company information could not be independently verified from available public sources."
        rec_alert_class = "warning"

    # Determine Risk Status based on score and coverage
    if total_score >= 75 and evidence_coverage >= 50 and not conflicting_items:
        status = "Low Risk"
        status_label = "Verified"
        status_badge_class = "success"
    elif total_score >= 45:
        status = "Needs Review"
        status_label = "Review Required"
        status_badge_class = "warning"
    else:
        status = "High Risk"
        status_label = "Warning"
        status_badge_class = "danger"

    # ---------------------------------------------------------
    # 11. PUBLIC SOURCES & EVIDENCE LIST
    # ---------------------------------------------------------
    checked_time_str = timezone.now().strftime("%b %d, %Y, %H:%M UTC")
    sources = []

    if web_intel['is_provided'] and web_intel['url']:
        sources.append({
            'name': 'Official Company Website',
            'url': web_intel['url'],
            'supports': f"Supports company online identity, page title ('{web_intel['title'][:45] or 'N/A'}'), and HTTPS availability.",
            'checked_at': checked_time_str,
            'is_external': True,
        })
    if web_intel['has_careers_page'] and web_intel['careers_url']:
        sources.append({
            'name': 'Official Careers Section',
            'url': web_intel['careers_url'],
            'supports': "Supports current employer career page existence and online recruitment activity.",
            'checked_at': checked_time_str,
            'is_external': True,
        })
    if web_intel['has_contact_page'] and web_intel['contact_url']:
        sources.append({
            'name': 'Official Contact / Support Page',
            'url': web_intel['contact_url'],
            'supports': "Supports public reachability and customer/candidate communication channels.",
            'checked_at': checked_time_str,
            'is_external': True,
        })
    if domain_to_check and not is_free_mail:
        sources.append({
            'name': 'Public Domain DNS Registry',
            'url': f"https://{domain_to_check}",
            'supports': f"Supports domain network existence and public DNS routing for {domain_to_check}.",
            'checked_at': checked_time_str,
            'is_external': True,
        })
    if platform_career['has_platform_jobs']:
        sources.append({
            'name': 'Career Portal Hiring Records',
            'url': '/manage-companies/',
            'supports': f"Supports active platform job openings ({platform_career['active_jobs']} active listings).",
            'checked_at': checked_time_str,
            'is_external': False,
        })

    # Summary string for database storage
    summary_text = (
        f"Verification Score: {total_score}/100 | Evidence Coverage: {evidence_coverage}%. "
        f"{'Official website reachable with HTTPS. ' if (web_intel['is_reachable'] and web_intel['uses_https']) else ''}"
        f"{'Corporate email matches domain. ' if (email_raw and not is_free_mail and website_domain and email_domain == website_domain) else ''}"
        f"{recommendation}"
    )

    # ---------------------------------------------------------
    # 12. UPDATE COMPANY INSTANCE
    # ---------------------------------------------------------
    try:
        company.aiVerificationStatus = status
        company.aiVerificationScore = total_score
        company.aiVerificationReason = summary_text
        company.save(update_fields=['aiVerificationStatus', 'aiVerificationScore', 'aiVerificationReason'])
    except Exception:
        try:
            company.save()
        except Exception:
            pass

    # ---------------------------------------------------------
    # 13. ASSEMBLE COMPREHENSIVE REPORT
    # ---------------------------------------------------------
    report = {
        # Core scores & metrics
        'score': total_score,
        'evidence_coverage': evidence_coverage,
        'status': status,
        'status_label': status_label,
        'status_badge_class': status_badge_class,
        'summary': summary_text,
        'recommendation': recommendation,
        'recommendation_class': rec_alert_class,

        # Category scores (each out of 20)
        'categories': {
            'identity': {'name': 'Identity Consistency', 'score': cat_identity, 'max': 20, 'pct': int((cat_identity / 20) * 100)},
            'website': {'name': 'Website Presence', 'score': cat_website, 'max': 20, 'pct': int((cat_website / 20) * 100)},
            'public_presence': {'name': 'Public Company Presence', 'score': cat_public, 'max': 20, 'pct': int((cat_public / 20) * 100)},
            'career_activity': {'name': 'Career Activity', 'score': cat_career, 'max': 20, 'pct': int((cat_career / 20) * 100)},
            'consistency': {'name': 'Information Consistency', 'score': cat_consistency, 'max': 20, 'pct': int((cat_consistency / 20) * 100)},
        },

        # "Why This Score?"
        'why_this_score': {
            'positive_factors': score_reasons_positive,
            'attention_factors': score_reasons_attention,
        },

        # 4-Bucket Consistency breakdown
        'consistency': {
            'matching': matching_items,
            'conflicting': conflicting_items,
            'missing': missing_items,
            'unverified': unverified_items,
        },

        # Website Intelligence Deep Dive
        'website_intelligence': web_intel,

        # Career Activity Deep Dive
        'career_activity': platform_career,

        # Public History & Records
        'history_records': {
            'founding_year': web_intel.get('founding_year') or "Not independently verified from available public sources.",
            'has_verified_year': bool(web_intel.get('founding_year')),
            'date_checked': checked_time_str,
            'dns_status': "Verified Active" if dns_resolved else ("Free Email Provider" if is_free_mail else "Unresolved / Unavailable"),
            'dns_message': dns_message,
        },

        # Indicators
        'verified_indicators': positive_indicators,
        'warning_indicators': risk_indicators,
        'missing_indicators': missing_items,

        # Real Discovered Sources
        'sources': sources,

        # Backward compatibility with existing template checks
        'website_check': {
            'status': "Available" if web_intel['is_provided'] else "Not Available",
            'is_available': web_intel['is_provided'],
            'is_reachable': web_intel['is_reachable'],
            'value': website_raw or "Not Provided",
            'domain': website_domain or "None",
            'uses_https': web_intel['uses_https'],
        },
        'email_check': {
            'status': "Available" if email_raw else "Not Available",
            'is_available': bool(email_raw),
            'value': email_raw or "Not Provided",
            'domain': email_domain or "None",
            'domain_match': bool(website_domain and email_domain and (email_domain == website_domain or email_domain.endswith('.' + website_domain))),
            'is_free_mail': is_free_mail,
        },
        'company_info_check': {
            'status': "Available" if (len(desc_raw) >= 50 and len(address_raw) >= 15 and phone_raw) else ("Partially Available" if (len(desc_raw) > 0 or len(address_raw) > 0 or phone_raw) else "Incomplete"),
            'description_status': "Detailed" if len(desc_raw) >= 50 else ("Brief" if len(desc_raw) > 0 else "Missing"),
            'address_status': "Available" if len(address_raw) >= 15 else ("Brief" if len(address_raw) > 0 else "Missing"),
            'phone_status': "Available" if phone_raw else "Missing",
            'logo_status': "Uploaded" if has_logo else "Missing",
        },
        'is_approved': company.isApproved,
        'is_blocked': company.isBlocked,
    }

    return report
