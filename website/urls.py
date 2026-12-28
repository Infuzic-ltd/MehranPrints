from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("enquiry/", views.enquiry, name="site_enquiry"),
]
