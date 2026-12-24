import datetime
from decimal import Decimal

from django.contrib import admin
from django.contrib.admin import AdminSite
from django.db.models import Q, Sum
from django.shortcuts import render
from django.urls import path
from django.utils import timezone

from .models import (
    Cause,
    ContactMessage,
    CoreValue,
    Donation,
    Event,
    ImpactMetric,
    JobApplication,
    MediaGallery,
    OrganizationConfig,
    TeamMember,
    Vacancy,
    VolunteerApplication,
    WorkPrinciple,
)


def get_admin_dashboard_stats():
    now = timezone.now()
    today = now.date()
    thirty_days_ago = now - datetime.timedelta(days=30)

    completed_qs = Donation.objects.filter(status="completed")
    total_raised = completed_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    raised_30d = completed_qs.filter(created_at__gte=thirty_days_ago).aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0.00")

    completed_count = completed_qs.count()
    pending_count = Donation.objects.filter(status="pending").count()
    failed_count = Donation.objects.filter(status="failed").count()

    mobile_total = completed_qs.filter(payment_method="mobile_money").aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0.00")
    card_total = completed_qs.filter(payment_method="card").aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0.00")

    month_buckets = []
    month_map = {}
    for i in range(5, -1, -1):
        total_months = now.year * 12 + (now.month - 1) - i
        year, month_zero = divmod(total_months, 12)
        month = month_zero + 1
        label = datetime.date(year, month, 1).strftime("%b %Y")
        month_buckets.append((year, month, label))
        month_map[(year, month)] = Decimal("0.00")

    oldest_year, oldest_month, _ = month_buckets[0]
    six_months_start = (
        timezone.make_aware(datetime.datetime(oldest_year, oldest_month, 1))
        if timezone.is_aware(now)
        else datetime.datetime(oldest_year, oldest_month, 1)
    )

    for created_at, amount in completed_qs.filter(created_at__gte=six_months_start).values_list(
        "created_at", "amount"
    ):
        local_dt = timezone.localtime(created_at) if timezone.is_aware(created_at) else created_at
        key = (local_dt.year, local_dt.month)
        if key in month_map:
            month_map[key] += amount or Decimal("0.00")

    months_labels = [label for _, _, label in month_buckets]
    months_totals = [float(month_map[(y, m)]) for y, m, _ in month_buckets]

    causes = Cause.objects.annotate(
        completed_sum=Sum("donations__amount", filter=Q(donations__status="completed"))
    ).order_by("-raised_amount", "title")[:6]

    program_labels = [c.title[:28] + ("…" if len(c.title) > 28 else "") for c in causes]
    program_totals = [float(c.completed_sum or c.raised_amount or 0) for c in causes]

    general_sum = completed_qs.filter(cause__isnull=True).aggregate(total=Sum("amount"))[
        "total"
    ] or Decimal("0.00")
    if general_sum > 0:
        program_labels.append("Where Most Needed")
        program_totals.append(float(general_sum))

    programs_count = Cause.objects.count()
    upcoming_events_count = Event.objects.filter(date__gte=now).count()
    volunteers_count = VolunteerApplication.objects.count()
    volunteers_30d = VolunteerApplication.objects.filter(submitted_at__gte=thirty_days_ago).count()
    open_vacancies_count = Vacancy.objects.filter(is_active=True, deadline__gte=today).count()
    job_apps_count = JobApplication.objects.count()
    messages_count = ContactMessage.objects.count()
    media_count = MediaGallery.objects.count()
    team_count = TeamMember.objects.count()

    recent_donations = Donation.objects.select_related("cause").order_by("-created_at")[:8]

    return {
        "total_raised": total_raised,
        "raised_30d": raised_30d,
        "completed_count": completed_count,
        "pending_count": pending_count,
        "failed_count": failed_count,
        "programs_count": programs_count,
        "upcoming_events_count": upcoming_events_count,
        "volunteers_count": volunteers_count,
        "volunteers_30d": volunteers_30d,
        "open_vacancies_count": open_vacancies_count,
        "job_apps_count": job_apps_count,
        "messages_count": messages_count,
        "media_count": media_count,
        "team_count": team_count,
        "recent_donations": recent_donations,
        "chart_data": {
            "months_labels": months_labels,
            "months_totals": months_totals,
            "method_labels": ["Mobile Money", "Card / Bank"],
            "method_totals": [float(mobile_total), float(card_total)],
            "status_counts": [completed_count, pending_count, failed_count],
            "program_labels": program_labels,
            "program_totals": program_totals,
            "engagement_labels": ["Volunteers", "Job CVs", "Messages", "Programs", "Events", "Media"],
            "engagement_counts": [
                volunteers_count,
                job_apps_count,
                messages_count,
                programs_count,
                upcoming_events_count,
                media_count,
            ],
        },
    }


def admin_project_info(request):
    context = {
        **lasudo_admin_site.each_context(request),
        "title": "Project, Hosting & Access Details",
        "is_superuser": request.user.is_superuser,
        "developer": {
            "name": "IKPixels",
            "website": "www.ikpixels.org",
            "email": "ikpixels.py@gmail.com",
            "phone": "0993344416",
        },
        "project_email": "lasudo.py@gmail.com",
        "hosting": {
            "provider": "Ikpixels",
            "managed_by": "IKpixels",
            "monthly_due_note": "Pay hosting fee on time every month before the 27th.",
            "domain_renewal_note": "Domain is renewed every year in December before the 9th.",
            "billing_note": "All hosting and domain renewals are handled by IKPixels invoice.",
        },
        "stack": ["Python (Django)", "HTML", "CSS", "JavaScript"],
        "repo_label": "github.com/kakodwa/LASUDO",
        "storage_label": "Cloudinary",
    }
    return render(request, "admin/project_info.html", context)


class LasudoAdminSite(AdminSite):
    site_header = "LASUDO Administration"
    site_title = "LASUDO Admin Portal"
    index_title = "Manage Website Content, Programs & Donations"

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path("project-info/", self.admin_view(admin_project_info), name="project_info"),
        ]
        return custom_urls + urls

    def each_context(self, request):
        context = super().each_context(request)
        if request.user.is_authenticated and request.user.is_staff:
            if request.resolver_match and request.resolver_match.url_name == "index":
                context["dashboard"] = get_admin_dashboard_stats()
        return context


lasudo_admin_site = LasudoAdminSite(name="admin")

# Register models on lasudo_admin_site
lasudo_admin_site.register(OrganizationConfig)
lasudo_admin_site.register(ImpactMetric)
lasudo_admin_site.register(TeamMember)
lasudo_admin_site.register(Event)
lasudo_admin_site.register(MediaGallery)


@admin.register(CoreValue, site=lasudo_admin_site)
class CoreValueAdmin(admin.ModelAdmin):
    list_display = ("title", "order")
    list_editable = ("order",)


@admin.register(WorkPrinciple, site=lasudo_admin_site)
class WorkPrincipleAdmin(admin.ModelAdmin):
    list_display = ("title", "order")
    list_editable = ("order",)


@admin.register(Donation, site=lasudo_admin_site)
class DonationAdmin(admin.ModelAdmin):
    list_display = (
        "payment_reference",
        "donor_name",
        "cause",
        "amount",
        "currency",
        "payment_method",
        "status",
        "created_at",
    )
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("payment_reference", "donor_name", "donor_email", "phone_number")
    readonly_fields = ("payment_reference", "created_at")


@admin.register(Cause, site=lasudo_admin_site)
class CauseAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "raised_amount", "goal_amount", "is_featured")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(VolunteerApplication, site=lasudo_admin_site)
class VolunteerAdmin(admin.ModelAdmin):
    list_display = ("full_name", "email", "area_of_interest", "submitted_at")
    readonly_fields = ("submitted_at",)


@admin.register(ContactMessage, site=lasudo_admin_site)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "created_at")
    readonly_fields = ("created_at",)


@admin.register(Vacancy, site=lasudo_admin_site)
class VacancyAdmin(admin.ModelAdmin):
    list_display = ("title", "department", "location", "job_type", "deadline", "is_active")
    list_filter = ("is_active", "job_type", "department")
    search_fields = ("title", "description", "location")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(JobApplication, site=lasudo_admin_site)
class JobApplicationAdmin(admin.ModelAdmin):
    list_display = ("full_name", "vacancy", "email", "phone", "submitted_at")
    list_filter = ("vacancy", "submitted_at")
    search_fields = ("full_name", "email", "vacancy__title")
    readonly_fields = ("submitted_at",)