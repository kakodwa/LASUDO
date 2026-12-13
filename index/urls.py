from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("what-we-do/", views.what_we_do, name="what_we_do"),
    path("what-we-do/<slug:slug>/", views.what_we_do_detail, name="what_we_do_detail"),
    path("events/", views.events, name="events"),
    path("volunteer/", views.volunteer, name="volunteer"),
    path("careers/", views.careers, name="careers"),
    path("careers/<slug:slug>/", views.vacancy_detail, name="vacancy_detail"),
    path("donate/", views.donate, name="donate"),
    path("donate/verify/<str:reference>/", views.donation_verify, name="donation_verify"),
    path("donate/webhook/paychangu/", views.paychangu_webhook, name="paychangu_webhook"),
    path("contact/", views.contact, name="contact"),
]