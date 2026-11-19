from django.db import models

# Create your models here.

class Student(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15)
    password = models.CharField(max_length=100)
    skills = models.TextField(blank=True)
    college = models.CharField(max_length=200,blank=True, null=True)
    degree = models.CharField(max_length=100, blank=True, null=True)
    department = models.CharField(max_length=100, blank=True, null=True)
    cgpa = models.DecimalField(max_digits=4, decimal_places=2, blank=True, null=True)
    passoutYear = models.IntegerField(blank=True, null=True)
    linkedIn = models.URLField(blank=True, null=True)
    github = models.URLField(blank=True, null=True)
    resumeDownloadCount = models.PositiveIntegerField(default=0)
    resumeViewCount = models.PositiveIntegerField(default=0)

    resume = models.FileField(
        upload_to='resumes/',
        blank=True,
        null=True
    )

    profilePhoto = models.ImageField(
        upload_to='profile_photos/',
        blank=True,
        null=True
    )


    def __str__(self):
        return self.name
    
    