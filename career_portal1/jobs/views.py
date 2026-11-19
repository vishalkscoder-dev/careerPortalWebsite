from django.shortcuts import render, redirect, get_object_or_404
from .models import *
from companies.models import Company
from students.models import Student
from django.contrib import messages
from django.core.paginator import Paginator
from django.core.mail import send_mail
from django.http import FileResponse
from django.db.models import Q
from datetime import date
from .matching import calculate_job_match

# Create your views here.

def createJob(request):
    companyId = request.session.get('company_id')

    if not companyId:
        return redirect('/company-login/')

    company = Company.objects.get(id=companyId)

    if request.method == "POST":
        Job.objects.create(
            company = company,
            title = request.POST['title'],
            description = request.POST['description'],
            salary = request.POST['salary'],
            location = request.POST['location'],
            lastDateApply = request.POST['lastDateApply']
        )

        return redirect('/company-dashboard/')
    
    return render(request, 'jobs/createJob.html')

def manageJobs(request):
    companyId = request.session.get('company_id')

    if not companyId:
        return redirect('/company-login/')
    
    jobs = Job.objects.filter(
        company_id = companyId
    )

    return render(request, 'jobs/manageJobs.html', {'jobs':jobs})


def editJob(request, job_id):
    companyId = request.session.get('company_id')

    if not companyId:
        return redirect('/company-login/')
    
    job = get_object_or_404(
        Job,
        id=job_id,
        company_id = companyId
    )

    if request.method == "POST":
        job.title = request.POST['title']
        job.description = request.POST['description']
        job.salary = request.POST['salary']
        job.location = request.POST['location']
        job.lastDateApply = request.POST['lastDateApply']

        job.save()

        return redirect('/company-dashboard/')

    return render(request, 'jobs/editJob.html', {'job':job})


def deleteJob(request, job_id):
    companyId = request.session.get('company_id')

    if not companyId:
        return redirect('/company-login/')
    
    job = get_object_or_404(
        Job,
        id=job_id,
        company_id = companyId
    )

    job.isActive = False
    job.save()

    return redirect('/company-dashboard/')




def jobDetail(request, job_id):
    studentId = request.session.get(
        'student_id'
    )

    if not studentId:
        return redirect('/login/')
    
    job = get_object_or_404(
        Job,
        id=job_id
    )

    try:
        student = Student.objects.get(id=studentId)
        match_analysis = calculate_job_match(student, job)
    except Student.DoesNotExist:
        student = None
        match_analysis = None

    return render(
        request,
        'jobs/jobDetail.html',
        {
            'job': job,
            'student': student,
            'match': match_analysis,
            'today': date.today()
        }
    )

def applyJob(request, job_id):
    studentId = request.session.get('student_id')

    if not studentId:
        return redirect('/login/')

    student = Student.objects.get(id=studentId)

    job = get_object_or_404(
        Job,
        id=job_id
    )

    # Check if job is active
    if job.status != 'Active':
        return render(
            request,
            'jobs/jobDetail.html',
            {
                'job':job,
                'error': 'Applications are closed for this job!'
            }
        )


    # Check application deadline
    if job.lastDateApply and date.today() > job.lastDateApply:

        return render(
            request,
            'jobs/jobDetail.html',
            {
                'job':job,
                'error': 'Application deadline has expired.'
            }
        )

    alreadyApplied = Application.objects.filter(student=student, job=job).exists()

    if not alreadyApplied:

        Application.objects.create(
            student=student,
            job = job
        )

        Notification.objects.create(student=student, message = f"You Applied for {job.title}")


        messages.success(request, 'Job Applied Successfully')
    
    else:
        messages.warning(request, 'Already Applied')
        
    return redirect('/jobs/')


def viewApplicants(request, job_id):
    companyId = request.session.get(
        'company_id'
    )

    if not companyId:
        return redirect('/company-login/')
    
    job = get_object_or_404(
        Job,
        id=job_id
    )

    applications = Application.objects.filter(
        job = job
    )

    return render(
        request,
        'jobs/viewApplicants.html',
        {'job': job,
        'applications': applications
        }
    )



def shortListApplicant(request,application_id):
    companyId = request.session.get(
        'company_id'
    )

    if not companyId:
        return redirect('/company-login/')


    application = get_object_or_404(
        Application,
        id=application_id,
        job__company_id = companyId
    )


    application.status = "Shortlisted"

    application.save()

    Notification.objects.create(student=application.student, message=f"You have been shortlisted for {application.job.title}")

    send_mail(
        'Application Shortlisted',
        f'''
        Congratulations.
        You have been shortlisted for
        {application.job.title}
        ''',

        None,
        [
            application.student.email
        ],

        fail_silently=False
    )

    return redirect(f'/view-applicants/{application.job.id}/')



def rejectApplicant(request, application_id):
    companyId =request.session.get(
        'company_id'
    )


    if not companyId:
        return redirect('/company-login/')
    
    application = get_object_or_404(
        Application,
        id=application_id,
        job__company_id = companyId
    )

    application.status = "Rejected"

    application.save()

    Notification.objects.create(
        student = application.student,
        message = f"Your Application for {application.job.title} was rejected."
    )

    send_mail(
        'Application Update',
        f'''
        Your application for
        {application.job.title}
        was not selected.
        ''',

        None,

        [
            application.student.email
        ],

        fail_silently=False
    )

    return redirect(f'/view-applicants/{application.job.id}/')


def myApplications(request):
    studentId = request.session.get(
        'student_id'
    )

    if not studentId:
        return redirect('/login/')
    
    applications = Application.objects.filter(
        student_id = studentId
    )

    return render(request, 'jobs/myApplications.html', {'applications': applications})



from django.core.paginator import Paginator



def jobList(request):

    studentId = request.session.get(
        'student_id'
    )

    if not studentId:
        return redirect('/login/')

    jobs = Job.objects.filter(isActive=True, status='Active')

    search = request.GET.get('search')
    location = request.GET.get('location')

    if search :
        jobs = jobs.filter(
            Q(title__icontains=search)

            |

            Q(company__companyName__icontains=search)

            |

            Q(location__icontains=search)
        )

    paginator = Paginator(
        jobs,
        5
    )

    page = request.GET.get('page')

    jobs = paginator.get_page(page)

    try:
        student = Student.objects.get(id=studentId)
        for job_item in jobs:
            res = calculate_job_match(student, job_item)
            job_item.match_score = res['score']
            job_item.match_level = res['match_level']
            job_item.match_level_class = res['level_class']
            job_item.match_level_icon = res['level_icon']
    except Student.DoesNotExist:
        pass

    return render(
        request,
        'jobs/jobList.html',
        {
            'jobs': jobs,
            'search': search,
            'location': location
        }
    )


def saveJob(request, job_id):
    studentId = request.session.get(
        'student_id'
    )

    if not studentId:
        return redirect('/login/')
    
    alreadySaved = SavedJob.objects.filter(
        student_id = studentId,
        job_id = job_id
    )

    if not alreadySaved:
        SavedJob.objects.create(
            student_id = studentId,
            job_id = job_id 
        )

    return redirect('/jobs/')


def savedJob(request):
    studentId = request.session.get(
        'student_id'
    )

    if not studentId:
        return redirect('/login/')
     
    savedJobs = SavedJob.objects.filter(
        student_id = studentId
    ).order_by('-id')

    context = {
        'savedJobs': savedJobs
    }

    return render(request, 'jobs/savedJobs.html', context)



def scheduleInterview(request, application_id):
    companyId = request.session.get(
        'company_id'
    )

    if not companyId:
        return redirect('/company-login/')
    
    application = get_object_or_404(
        Application,
        id = application_id,
        job__company_id = companyId
    )

    if request.method == "POST":
        application.interviewDate = request.POST['date']
        application.interviewTime = request.POST['time']
        application.interviewLocation = request.POST['location']
        application.status = ("Interview Scheduled")

        application.save()

        Notification.objects.create(
            student = application.student,
            message = f"Interview Scheduled for {application.job.title} on {application.interviewDate}"
        )

        send_mail(
            'Interview Scheduled',
            f'''

                Congratulations.
                
                Your Interview has been scheduled.

                Job: {application.job.title}

                Date: {application.interviewDate}

                Time: {application.interviewTime}

                Location: {application.interviewLocation}

            ''',

            None,
            [
                application.student.email
            ],

            fail_silently=False
        )

        return redirect(f'/view-applicants/{application.job.id}/')
    
    return render(request, 'jobs/scheduleInterview.html', {'application':application})


def notifications(request):
    studentId = request.session.get(
        'student_id'
    )

    if not studentId:
        return redirect('/login/')
    
    notifications = Notification.objects.filter(
        student_id = studentId
    ).order_by('-createdAt')

    return render(request, 'jobs/notifications.html', {'notifications': notifications})

def downloadResume(request, student_id):
    companyId = request.session.get(
        'company_id'
    )

    if not companyId:
        return redirect('/company-login/')
    
    student = get_object_or_404(
        Student,
        id=student_id
    )

    student.resumeDownloadCount += 1
    student.save()

    return FileResponse(
        student.resume.open('rb'),
        as_attachment=True
    )


def contact(request):
    if request.method == "POST":
        name = request.POST['name']
        email = request.POST['email']
        subject = request.POST['subject']
        message = request.POST['message']

        Contact.objects.create(
            name = name,
            email = email,
            subject = subject,
            message = message
        )

        return render(request, 'jobs/contact.html',{'success': 'Message sent successfully!'})
    
    return render(request, 'jobs/contact.html')


def restoreJob(request, job_id):
    companyId = request.session.get('company_id')

    if not companyId:
        return redirect('/company-login/')
    
    job = get_object_or_404(
        Job,
        id=job_id,
        company_id = companyId
    )

    job.isActive = True
    job.save()

    return redirect('/company-dashboard/')



def closeJob(request, job_id):
    companyId = request.session.get(
        'company_id'
    )

    if not companyId:
        return redirect(
            '/company-login/'
        )

    job = get_object_or_404(
        Job,
        id=job_id,
        company_id = companyId
    )

    job.status = 'Closed'

    job.save()

    return redirect('/company-dashboard/')

def viewResume(request, student_id):
    companyId = request.session.get(
        'company_id'
    )

    if not companyId:
        return redirect('/company-login/')

    student = get_object_or_404(
        Student,
        id=student_id
    )

    if not student.resume:
        return redirect(f'/view-applicants/')

    student.resumeViewCount += 1

    student.save()

    return FileResponse(
        student.resume.open('rb'),
        as_attachment=False
    )

def removeSavedJob(request, job_id):
    studentId = request.session.get('student_id')

    if not studentId:
        return redirect('/login/')

    SavedJob.objects.filter(
        student_id = studentId,
        job_id = job_id
    ).delete()

    return redirect('/saved-jobs/')
