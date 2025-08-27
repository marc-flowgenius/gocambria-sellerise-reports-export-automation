"""
URL configuration for gocambria_bot project.
"""
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('selenium_automation.urls')),
]