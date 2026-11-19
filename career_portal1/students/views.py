from django.shortcuts import render,redirect,get_object_or_404
from .models import Student
from jobs.models import Job, Application

from django.contrib.auth.hashers import make_password,check_password
from django.contrib import messages
from jobs.models import Notification
from jobs.matching import calculate_job_match

# Create your views here.


def register(request):
    if request.method == "POST":

        name = request.POST['name']
        email = request.POST['email']
        phone = request.POST['phone']
        password = request.POST['password']

        Student.objects.create(
            name = name,
            email = email,
            phone = phone,
            password = make_password(password)
        ) 

        return redirect('/login/')
    
    return render(request, 'students/register.html')




def loginView(request):
    if request.method == "POST":

        email = request.POST['email']
        password = request.POST['password']

        try:
            student = Student.objects.get(
                email = email
            )


            if check_password(password,student.password):
                
                request.session['student_id'] = student.id

                return redirect('/dashboard/')

        except:
            pass

        return render(
            request,
            'students/login.html',
            {'error':'Invalid Credentials'}
        )
    
    return render(request, 'students/login.html')


def dashboard(request):

    studentId = request.session.get('student_id')

    if not studentId:
        return redirect('/login/')
    
    student = Student.objects.get(id=studentId)

    profileFields = [
        student.profilePhoto,
        student.skills,
        student.resume,
        student.college,
        student.degree,
        student.department,
        student.cgpa,
        student.passoutYear,
        student.linkedIn,
        student.github
    ]

    completedFields = sum(
        1 for field in profileFields if field
    )

    profileCompletion = int((completedFields / len(profileFields)) * 100)

    totalJobs = Job.objects.count()

    notifications = Notification.objects.filter(
        student_id = studentId
    ).order_by('-createdAt')[:5]

    appliedJobs = Application.objects.filter(
        student_id = studentId
    ).count()

    shortListedCount = Application.objects.filter(
        student_id = studentId,
        status = 'Shortlisted'
    ).count()

    rejectedStudent = Application.objects.filter(
        student_id = studentId,
        status = 'Rejected'
    ).count()

    pendingCount = Application.objects.filter(
        student_id = studentId,
        status = 'Applied'
    ).count()
    
    recentApplications = Application.objects.filter(
        student_id = studentId
    ).order_by('-id')[:5]

    unreadNotifications = Notification.objects.filter(
        student_id = studentId,
        isRead = False
    ).count()

    # Top recommended job matches
    active_jobs = Job.objects.filter(isActive=True, status='Active').order_by('-id')[:4]
    job_matches = []
    for job_obj in active_jobs:
        match_info = calculate_job_match(student, job_obj)
        job_matches.append({
            'job': job_obj,
            'score': match_info['score'],
            'match_level': match_info['match_level'],
            'level_class': match_info['level_class'],
            'level_icon': match_info['level_icon']
        })

    return render(
        request,
        'students/dashboard.html',
        {
            'student':student,
            'profileCompletion': profileCompletion,
            'totalJobs': totalJobs,
            'appliedJobs':appliedJobs,
            'shortListedCount': shortListedCount,
            'rejectedCount': rejectedStudent,
            'pendingCount': pendingCount,
            'recentApplications': recentApplications,
            'notifications':notifications,
            'unreadNotifications':unreadNotifications,
            'job_matches': job_matches,
        }
    )


def logoutView(request):    
    request.session.flush()

    return redirect('/')


def profile(request):

    # print(request.session.items())
    
    studentId = request.session.get(
        'student_id'
    )

    if not studentId:
        return redirect('/login/')
    
    student = Student.objects.get(
        id=studentId
    )

    if request.method == "POST":
        student.skills = request.POST['skills']
        student.college = request.POST['college']
        student.degree = request.POST['degree']
        student.department = request.POST['department']
        student.cgpa = request.POST['cgpa']
        student.passoutYear = request.POST['passoutYear']
        student.linkedIn = request.POST['linkedIn']
        student.github = request.POST['github']


        if 'resume' in request.FILES:

            student.resume = request.FILES[
                'resume'
            ]
        
        if 'profilePhoto' in request.FILES:
            
            student.profilePhoto = request.FILES[
                'profilePhoto'
            ]

        student.save()

        return redirect('/dashboard/')

    return render(
        request,
        'students/profile.html',
        {'student': student}
    )
    
def forgotPassword(request):
    if request.method == "POST":

        email = request.POST['email']
        newPassword = request.POST['password']

        try:
            student = Student.objects.get(
                email = email
            )

            student.password = make_password(newPassword)
            student.save()

            messages.success(request, "Password Updated Successfully")
            
            return redirect('/login/')
        
        except Student.DoesNotExist:

            messages.error(request, "Email Not Found")

    return render(request, 'students/forgotPassword.html')


def markNotificationRead(request, notification_id):
    studentId = request.session.get(
        'student_id'
    )

    if not studentId:
        return redirect('/login/')

    notification = get_object_or_404(
        Notification,
        id=notification_id,
        student_id=studentId
    )

    notification.isRead = True

    notification.save()

    return redirect('/dashboard/')


