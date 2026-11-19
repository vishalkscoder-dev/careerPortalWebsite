from django.db import models

# Create your models here.


class Company(models.Model):
    companyName = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=255)
    phone = models.CharField(max_length=15, null=True, blank=True)
    website = models.URLField(blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    logo = models.ImageField(upload_to='company_logos/', null=True, blank=True)

    isApproved = models.BooleanField(default=False)
    isBlocked = models.BooleanField(default=False)

    aiVerificationStatus = models.CharField(
        max_length=20,
        choices=[
            ('Pending','Pending'),
            ('Low Risk', 'Low Risk'),
            ('Needs Review', 'Needs Review'),
            ('High Risk', 'High Risk'),
        ],
        default='Pending'
    )
    aiVerificationScore = models.PositiveIntegerField(default=0)
    aiVerificationReason = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return self.companyName