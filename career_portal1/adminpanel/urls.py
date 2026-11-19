from django.urls import path
from .views import *

urlpatterns = [
    path('adminpanel/', adminDashboard, name="adminDashboard"),
    path('manage-companies/', manageCompanies, name="manageCompanies"),
    path('approve-company/<int:company_id>/', approveCompany, name="approveCompany"),
    path('block-company/<int:company_id>/', blockCompany, name="blockCompany"),
    path('unblock-company/<int:company_id>/', unblockCompany, name="unblockCompany"),
    path('reject-approve-company/<int:company_id>/', rejectApproveCompany, name="rejectApproveCompany"),
    path('reject-company/<int:company_id>/', rejectApproveCompany, name="rejectCompany"),
    path('contact-messages/', contactMessages, name="contactMessages"),
    
    path('company-verification/<int:company_id>/',companyVerification, name="companyVerification"),
    


]
