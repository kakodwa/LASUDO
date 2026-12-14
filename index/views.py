import json
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.utils import timezone
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse

from .models import (
    Cause, ImpactMetric, TeamMember, Event,
    VolunteerApplication, ContactMessage, Vacancy, JobApplication, Donation, CoreValue, WorkPrinciple
)
from .paychangu_service import PayChanguService


def home(request):
    featured_causes = Cause.objects.filter(is_featured=True)[:3]
    if not featured_causes.exists():
        featured_causes = Cause.objects.all()[:3]
    metrics = ImpactMetric.objects.all()
    upcoming_events = Event.objects.all()[:2]
    return render(request, "index/index.html", {
        "causes": featured_causes,
        "metrics": metrics,
        "events": upcoming_events,
    })


def about(request):
    team = TeamMember.objects.all()
    metrics = ImpactMetric.objects.all()
    core_values = CoreValue.objects.all()
    work_principles = WorkPrinciple.objects.all()
    return render(request, "index/about-us.html", {
        "team": team,
        "metrics": metrics,
        "core_values": core_values,
        "work_principles": work_principles,
    })


def what_we_do(request):
    programs = Cause.objects.all()
    return render(request, "index/what-we-do.html", {"programs": programs})


def what_we_do_detail(request, slug):
    program = get_object_or_404(Cause, slug=slug)
    other_programs = Cause.objects.exclude(pk=program.pk)[:3]
    return render(request, "index/what-we-do-detail.html", {
        "program": program,
        "other_programs": other_programs,
    })


def events(request):
    all_events = Event.objects.all()
    return render(request, "index/events.html", {"events": all_events})


def volunteer(request):
    if request.method == "POST":
        VolunteerApplication.objects.create(
            full_name=request.POST.get("full_name"),
            email=request.POST.get("email"),
            phone=request.POST.get("phone"),
            area_of_interest=request.POST.get("area_of_interest"),
            availability=request.POST.get("availability"),
            message=request.POST.get("message", ""),
        )
        messages.success(request, "Thank you for applying to volunteer! Our coordinator will reach out soon.")
        return redirect("volunteer")
    return render(request, "index/volunteer.html")


def contact(request):
    if request.method == "POST":
        ContactMessage.objects.create(
            name=request.POST.get("name"),
            email=request.POST.get("email"),
            subject=request.POST.get("subject"),
            message=request.POST.get("message"),
        )
        messages.success(request, "Your message has been sent. We will respond shortly.")
        return redirect("contact")
    return render(request, "index/contacts.html")


def careers(request):
    today = timezone.now().date()
    vacancies = Vacancy.objects.filter(is_active=True, deadline__gte=today)
    return render(request, "index/careers.html", {"vacancies": vacancies})


def vacancy_detail(request, slug):
    vacancy = get_object_or_404(Vacancy, slug=slug, is_active=True)
    if request.method == "POST":
        cv_file = request.FILES.get("cv")
        if not cv_file:
            messages.error(request, "Please upload your CV before submitting.")
            return redirect("vacancy_detail", slug=slug)

        JobApplication.objects.create(
            vacancy=vacancy,
            full_name=request.POST.get("full_name"),
            email=request.POST.get("email"),
            phone=request.POST.get("phone"),
            cv=cv_file,
            cover_letter=request.POST.get("cover_letter", ""),
        )
        messages.success(request, f"Your application for '{vacancy.title}' has been submitted successfully!")
        return redirect("vacancy_detail", slug=slug)

    return render(request, "index/vacancy-detail.html", {"vacancy": vacancy})


def donate(request):
    causes_list = Cause.objects.all()

    if request.method == "POST":
        cause_id = request.POST.get("cause")
        donor_name = request.POST.get("donor_name") or "Anonymous Donor"
        donor_email = request.POST.get("donor_email")
        phone_number = request.POST.get("phone_number", "")
        amount = request.POST.get("amount")
        payment_method = request.POST.get("payment_method", "mobile_money")

        cause = Cause.objects.filter(id=cause_id).first() if cause_id and cause_id != "general" else None

        donation = Donation.objects.create(
            cause=cause,
            donor_name=donor_name,
            donor_email=donor_email,
            phone_number=phone_number,
            amount=amount,
            currency="MWK",
            payment_method=payment_method,
        )

        service = PayChanguService()

        if payment_method == "mobile_money":
            result = service.initiate_mobile_money(donation, phone_number)
            if result.get("success"):
                return redirect("donation_verify", reference=donation.payment_reference)
            else:
                donation.status = "failed"
                donation.save(update_fields=["status"])
                error_msg = result.get("error", {})
                if isinstance(error_msg, dict):
                    error_msg = error_msg.get("message", "Mobile money prompt failed.")
                messages.error(request, f"Payment failed: {error_msg}")
                return redirect("donate")

        else:
            callback_url = request.build_absolute_uri(
                reverse("donation_verify", kwargs={"reference": donation.payment_reference})
            )
            result = service.initiate_card_payment(donation, redirect_url=callback_url)
            if result.get("success"):
                checkout_url = result.get("data", {}).get("data", {}).get("checkout_url")
                if checkout_url:
                    return redirect(checkout_url)
            donation.status = "failed"
            donation.save(update_fields=["status"])
            messages.error(request, "Unable to initialize PayChangu card checkout. Please try again.")
            return redirect("donate")

    return render(request, "index/donate.html", {"causes": causes_list})


def donation_verify(request, reference):
    donation = get_object_or_404(Donation, payment_reference=reference)
    service = PayChanguService()

    if donation.status == "pending":
        if donation.payment_method == "mobile_money":
            result = service.verify_payment(donation.payment_reference)
        else:
            result = service.verify_hosted_payment(donation.payment_reference)

        if result.get("success"):
            tx_status = str(result.get("data", {}).get("data", {}).get("status", "")).lower()
            if tx_status in ["success", "successful", "completed"]:
                donation.mark_as_completed()

    return render(request, "index/donation-status.html", {"donation": donation})


@csrf_exempt
def paychangu_webhook(request):
    """Receives server-to-server payment confirmation from PayChangu."""
    if request.method == "POST":
        try:
            payload = json.loads(request.body)
            data = payload.get("data", payload)
            tx_ref = data.get("tx_ref") or data.get("charge_id")
            status = str(data.get("status", "")).lower()

            if tx_ref and status in ["success", "successful", "completed"]:
                donation = Donation.objects.filter(payment_reference=tx_ref).first()
                if donation:
                    donation.mark_as_completed()
            return JsonResponse({"status": "received"}, status=200)
        except Exception:
            return JsonResponse({"status": "invalid payload"}, status=400)
    return JsonResponse({"detail": "Method not allowed"}, status=405)