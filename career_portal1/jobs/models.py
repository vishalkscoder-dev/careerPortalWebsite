from django.db import models
from companies.models import Company
from students.models import Student


# Create your models here.

class Job(models.Model):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="application")
    title = models.CharField(max_length=100)
    description = models.TextField()
    salary = models.CharField(max_length=50)
    location = models.CharField(max_length=100)
    createdAt = models.DateTimeField(auto_now_add=True)
    lastDateApply = models.DateField(null=True, blank=True)
    isActive = models.BooleanField(default=True)

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Closed', 'Closed'),
        ('Deleted', 'Deleted')
    ]

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='Active'
    )

    def __str__(self):
        return self.title
    

    
class Application(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    job = models.ForeignKey(Job, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, default='Applied')
    appliedAt = models.DateTimeField(auto_now_add=True)
    interviewDate = models.DateField(null=True, blank=True)
    interviewTime = models.TimeField(null=True, blank=True)
    interviewLocation = models.CharField(max_length=300, null=True, blank=True)
    

    def __str__(self):
        return f"{self.student.name} - {self.job.title}"



class SavedJob(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    job = models.ForeignKey(Job, on_delete=models.CASCADE)
    savedAt = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.student.name} - {self.job.title}"


class Notification(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    message = models.TextField()
    isRead = models.BooleanField(default=False)
    createdAt = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.student.name

class Contact(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    createdAt = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.subject
    
    





































