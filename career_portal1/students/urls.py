from django.urls import path,include
from .views import *

urlpatterns = [
    path('register/', register, name='register'),

    path('login/', loginView, name='loginView'),

    path('dashboard/', dashboard, name='dashboard'),

    path('logout/', logoutView, name='logoutView'),

    path('profile/', profile, name='profile'),

    path('forgot-password/', forgotPassword, name='forgotPassword'),

    path('notification/read/<int:notification_id>/',markNotificationRead,name="markNotificationRead"),

    
]
