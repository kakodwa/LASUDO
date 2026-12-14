from django.contrib import admin
from .models import (
    OrganizationConfig, ImpactMetric, Cause,
    Event, TeamMember, VolunteerApplication, ContactMessage,
    Vacancy, JobApplication,Donation, CoreValue, WorkPrinciple
)

admin.site.register(OrganizationConfig)
admin.site.register(ImpactMetric)
admin.site.register(TeamMember)
admin.site.register(Event)


@admin.register(CoreValue)
class CoreValueAdmin(admin.ModelAdmin):
    list_display = ("title", "order")
    list_editable = ("order",)

@admin.register(WorkPrinciple)
class WorkPrincipleAdmin(admin.ModelAdmin):
    list_display = ("title", "order")
    list_editable = ("order",)


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = ("payment_reference", "donor_name", "cause", "amount", "currency", "payment_method", "status", "created_at")
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("payment_reference", "donor_name", "donor_email", "phone_number")
    readonly_fields = ("payment_reference", "created_at")

@admin.register(Cause)
class CauseAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "raised_amount", "goal_amount", "is_featured")
    prepopulated_fields = {"slug": ("title",)}

@admin.register(VolunteerApplication)
class VolunteerAdmin(admin.ModelAdmin):
    list_display = ("full_name", "email", "area_of_interest", "submitted_at")
    readonly_fields = ("submitted_at",)

@admin.register(ContactMessage)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "created_at")
    readonly_fields = ("created_at",)

@admin.register(Vacancy)
class VacancyAdmin(admin.ModelAdmin):
    list_display = ("title", "department", "location", "job_type", "deadline", "is_active")
    list_filter = ("is_active", "job_type", "department")
    search_fields = ("title", "description", "location")
    prepopulated_fields = {"slug": ("title",)}

@admin.register(JobApplication)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ("full_name", "vacancy", "email", "phone", "submitted_at")
    list_filter = ("vacancy", "submitted_at")
    search_fields = ("full_name", "email", "vacancy__title")
    readonly_fields = ("submitted_at",)