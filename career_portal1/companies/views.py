from django.shortcuts import render,redirect, get_object_or_404
from .models import Company
from django.contrib.auth.hashers import make_password,check_password
from jobs.models import *
from .verification import verifyCompany




# Create your views here.


def companyRegister(request):
    if request.method == "POST":
        
        company = Company.objects.create(
            companyName = request.POST['companyName'],
            email = request.POST['email'],
            website = request.POST['website'],
            password = make_password(request.POST['password'])
        )

        verifyCompany(company)

        return redirect('/company-login/')
    
    return render(request, 'companies/companyRegister.html')




def companyLogin(request):

    if request.method == "POST":

        email = request.POST['email']
        password = request.POST['password']

        try:
            company = Company.objects.get(
                email=email
            )

            if not company.isApproved:
                return render(
                    request,
                    'companies/companyLogin.html',
                    {
                        'error': 'Waiting for Admin Approval'
                    }
                )
            
            if check_password(password, company.password):
                
                if company.isBlocked:

                    return render(
                        request,
                        'companies/companyLogin.html',
                        {
                            'error': 'Your account has been blocked'
                        }
                )

                request.session['company_id'] = company.id

                return redirect('/company-dashboard/')
            
        except:
            pass

        return render(request, 'companies/companyLogin.html',{'error': 'Invalid Credentials'})
    
    return render(
        request,
        'companies/companyLogin.html'
    )




from django.db.models import Count

def companyDashboard(request):
    companyId = request.session.get('company_id')

    if not companyId:
        return redirect('/company-login/')
    
    company = Company.objects.get(id=companyId)

    totalJobs = Job.objects.filter(
        company_id = companyId
    ).count()

    totalApplicants = Application.objects.filter(
        job__company_id = companyId
    ).count()

    shortListedCount = Application.objects.filter(
        job__company_id = companyId,
        status = 'Shortlisted'
    ).count()

    rejectedCount = Application.objects.filter(
        job__company_id = companyId,
        status = 'Rejected'
    ).count()

    pendingCount = Application.objects.filter(
        job__company_id = companyId,
        status = 'Applied'
    ).count()

    recentApplicants = Application.objects.filter(
        job__company_id = companyId,
    ).order_by('-id')[:5]

    recentJobs = Job.objects.filter(
        company_id = companyId,
        isActive = True
    ).order_by('-id')[:5]

    deletedJobs = Job.objects.filter(
        company_id = companyId,
        isActive = False
    ).order_by('-id')

    jobAnalytics = Job.objects.filter(
        company_id = companyId
    ).annotate(
        applicationCount = Count('application')
    ).order_by('-applicationCount')

    return render(
        request,
        'companies/companyDashboard.html', 
        {
            'company':company,
            'totalJobs': totalJobs,
            'totalApplicants': totalApplicants,
            'shortListedCount': shortListedCount,
            'rejectedCount': rejectedCount,
            'pendingCount': pendingCount,
            'recentApplications': recentApplicants,
            'recentJobs': recentJobs,
            'deletedJobs':deletedJobs,
            'jobAnalytics':jobAnalytics,
        }
    )





def companyProfile(request):
    companyId = request.session.get(
        'company_id'
    )

    if not companyId:
        return redirect('/company-login/')
    
    company = get_object_or_404(
        Company,
        id=companyId
    )

    if request.method == "POST":
        company.companyName = request.POST['companyName']
        company.phone = request.POST['phone']
        company.website = request.POST['website']
        company.address = request.POST['address']
        company.description = request.POST['description']

        if 'logo' in request.FILES:
            company.logo = request.FILES['logo']

        company.save()
        verifyCompany(company)

        return redirect('/company-dashboard/')
    
    return render(
        request,
        'companies/companyProfile.html',
        {
            'company':company
        }
    )




def companyLogout(request):
    request.session.flush()

    return redirect('/')

