from django.urls import path,include
from .views import (
    createJob,
    manageJobs,
    editJob,
    deleteJob,
    jobList,
    jobDetail,
    applyJob,
    viewApplicants,
    shortListApplicant,
    rejectApplicant,
    myApplications,
    savedJob,
    saveJob,
    scheduleInterview,
    notifications,
    downloadResume,
    contact,
    restoreJob,
    closeJob,
    viewResume,
    removeSavedJob
)


urlpatterns = [
    path('create-job/',createJob, name="createJob"),
    path('manage-jobs/', manageJobs, name="manageJobs"),

    path('edit-job/<int:job_id>/', editJob, name="editJob"),
    path('delete-job/<int:job_id>/', deleteJob, name="deleteJob"),
    
    path('jobs/', jobList, name="jobList"),
    path('job-detail/<int:job_id>/',jobDetail, name="jobDetail"),
    path('apply-job/<int:job_id>/', applyJob, name="applyJob"),
    path('view-applicants/<int:job_id>/', viewApplicants, name="viewApplicants"),
    path('shortlist/<int:application_id>/', shortListApplicant, name="shortListApplicant"),
    path('reject/<int:application_id>/', rejectApplicant, name="rejectApplicant"),
    path('my-applications/', myApplications, name='myApplications'),
    path('save-job/<int:job_id>/', saveJob, name="saveJob"),
    path('saved-jobs/', savedJob, name="savedJob"),
    path('schedule-interview/<int:application_id>/',scheduleInterview, name="scheduleInterview"),
    path('notifications/', notifications, name="notifications"),
    path('download-resume/<int:student_id>/', downloadResume, name="downloadResume"),
    path('contact/', contact, name="contact"),  

    path('restore-job/<int:job_id>/', restoreJob, name="restoreJob"),
    path('close-job/<int:job_id>/',closeJob, name="closeJob"),
    path('view-resume/<int:student_id>/',viewResume, name="viewResume"),

    path('remove-saved-job/<int:job_id>/', removeSavedJob, name="removeSavedJob"),
    
    
    
]