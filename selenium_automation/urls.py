from django.urls import path
from .views import run_browser, close_all_browsers, health_check, test_google_drive_upload

urlpatterns = [
    path("", health_check, name="health_check"),  # Add health check endpoint
    path("run-browser/", run_browser, name="run_browser"),
    path("close-browsers/", close_all_browsers, name="close_browsers"),
    path("test-google-drive/", test_google_drive_upload, name="test_google_drive_upload"),
]
