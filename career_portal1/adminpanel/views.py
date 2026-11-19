from django.shortcuts import render,get_object_or_404,redirect
from django.contrib import messages
from students.models import Student
from companies.models import Company
from companies.verification import verifyCompany
from jobs.models import Job, Application,Contact
from django.db.models import Count

# Create your views here.


def adminDashboard(request):
    totalStudents = Student.objects.count()

    totalCompanies = Company.objects.count()

    totalJobs = Job.objects.count()

    totalApplications = Application.objects.count()

    mostAppliedJobs = Job.objects.annotate(
        totalApplications = Count('application')
    ).order_by('-totalApplications').first()

    totalShortlisted = Application.objects.filter(
        status = 'Shortlisted'
    ).count()

    totalRejected = Application.objects.filter(
        status = 'Rejected'
    ).count()


    recentJobs = Job.objects.order_by(
        '-id'
    )[:5]

    recentApplications = Application.objects.order_by(
        '-id'
    )[:5]

    context = {
        'totalStudents': totalStudents,
        'totalCompanies': totalCompanies,
        'totalJobs': totalJobs,
        'totalApplications': totalApplications,
        'recentJobs': recentJobs,
        'recentApplications': recentApplications,
        'mostAppliedJobs': mostAppliedJobs,
        'totalShortlisted': totalShortlisted,
        'totalRejected': totalRejected
    }

    return render(request, 'adminpanel/dashboard.html', context)


def manageCompanies(request):
    companies = Company.objects.all().order_by('-id')

    return render(request, 'adminpanel/manageCompanies.html', {'companies': companies})

def approveCompany(request,company_id):

    company = get_object_or_404(
        Company,
        id = company_id
    )

    company.isApproved = True
    company.save()
    messages.success(request, f"Company '{company.companyName}' has been approved successfully.")

    next_url = request.GET.get('next', '/manage-companies/')
    return redirect(next_url)



def blockCompany(request, company_id):
    
    company = get_object_or_404(
        Company,
        id=company_id
    )

    company.isBlocked = True
    company.save()
    messages.error(request, f"Company '{company.companyName}' has been blocked.")

    next_url = request.GET.get('next', '/manage-companies/')
    return redirect(next_url)


def unblockCompany(request,company_id):
    company = get_object_or_404(
        Company,
        id = company_id
    )

    company.isBlocked = False
    company.save()
    messages.success(request, f"Company '{company.companyName}' has been unblocked.")

    next_url = request.GET.get('next', '/manage-companies/')
    return redirect(next_url)

def rejectApproveCompany(request, company_id):
    company = get_object_or_404(
        Company,
        id = company_id
    )

    company.isApproved = False
    company.save()
    messages.warning(request, f"Approval for company '{company.companyName}' has been revoked.")

    next_url = request.GET.get('next', '/manage-companies/')
    return redirect(next_url)


def contactMessages(request):
    contactMessages = Contact.objects.order_by(
        '-createdAt'
    )

    return render(request, 'adminpanel/contactMessages.html', {'contactMessages': contactMessages})


def companyVerification(request, company_id):
    try:
        company = Company.objects.get(id=company_id)
    except Company.DoesNotExist:
        messages.error(request, "The requested company does not exist.")
        return redirect('/manage-companies/')
    except Exception as e:
        messages.error(request, f"Error accessing company verification: {str(e)}")
        return redirect('/manage-companies/')

    if request.GET.get('refresh') == '1':
        messages.info(request, "AI Verification report has been refreshed with the latest company data.")

    try:
        report = verifyCompany(company)
    except Exception as e:
        messages.warning(request, f"AI verification encountered an issue while evaluating credentials: {str(e)}")
        report = {
            'score': company.aiVerificationScore or 0,
            'evidence_coverage': 0,
            'status': company.aiVerificationStatus or 'Needs Review',
            'status_label': 'Review Required',
            'status_badge_class': 'warning',
            'summary': 'Verification analysis encountered a system issue while performing online checks. Manual review recommended.',
            'recommendation': 'Additional admin review is recommended because automated online verification could not be completed.',
            'recommendation_class': 'warning',
            'categories': {
                'identity': {'name': 'Identity Consistency', 'score': 0, 'max': 20, 'pct': 0},
                'website': {'name': 'Website Presence', 'score': 0, 'max': 20, 'pct': 0},
                'public_presence': {'name': 'Public Company Presence', 'score': 0, 'max': 20, 'pct': 0},
                'career_activity': {'name': 'Career Activity', 'score': 0, 'max': 20, 'pct': 0},
                'consistency': {'name': 'Information Consistency', 'score': 0, 'max': 20, 'pct': 0},
            },
            'why_this_score': {
                'positive_factors': [],
                'attention_factors': ['Verification analysis interrupted by network/system condition']
            },
            'consistency': {
                'matching': [],
                'conflicting': [],
                'missing': [],
                'unverified': ['Online verification analysis could not be completed.']
            },
            'website_intelligence': {
                'is_provided': bool(company.website),
                'is_reachable': False,
                'uses_https': False,
                'url': company.website or '',
                'title': '',
                'description': '',
                'ssrf_safe': True,
                'error_message': str(e),
                'has_careers_page': False,
                'has_contact_page': False,
                'has_about_page': False,
            },
            'career_activity': {'has_platform_jobs': False, 'total_jobs': 0, 'active_jobs': 0, 'recent_titles': []},
            'history_records': {
                'founding_year': 'Not independently verified from available public sources.',
                'has_verified_year': False,
                'dns_status': 'Unavailable',
                'date_checked': '',
            },
            'verified_indicators': [],
            'warning_indicators': ['Automated inspection could not reach external coordinates.'],
            'missing_indicators': [],
            'sources': [],
        }

    return render(
        request,
        'adminpanel/companyVerification.html',
        {
            'company': company,
            'report': report,
        }
    )