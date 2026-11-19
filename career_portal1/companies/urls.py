from django.urls import path,include
from .views import *

urlpatterns = [
    path('company-register/',companyRegister,name='companyRegister'),
    path('company-login/', companyLogin, name='companyLogin'),
    path('company-dashboard/', companyDashboard, name='companyDashboard'),
    path('company-logout/', companyLogout, name='companyLogout'),
    path('company-profile/', companyProfile, name="companyProfile"),
    
]
