import json
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.utils import timezone
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from decimal import Decimal, InvalidOperation
from django.conf import settings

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
        donor_name = (request.POST.get("donor_name") or "").strip() or "Anonymous Donor"
        donor_email = (request.POST.get("donor_email") or "").strip()
        phone_number = (request.POST.get("phone_number") or "").strip()
        raw_amount = (request.POST.get("amount") or "").strip()
        payment_method = request.POST.get("payment_method", "mobile_money")

        # Validate secret key is configured before creating records
        secret_key = (getattr(settings, "PAYCHANGU_SECRET_KEY", "") or "").strip()
        if not secret_key or secret_key.startswith("SEC-..."):
            messages.error(
                request,
                "Payment gateway keys are not configured yet. Set PAYCHANGU_SECRET_KEY in your environment variables."
            )
            return redirect("donate")

        try:
            amount = Decimal(raw_amount)
            if amount < Decimal("100"):
                messages.error(request, "Minimum donation amount is MWK 100.")
                return redirect("donate")
        except (InvalidOperation, TypeError):
            messages.error(request, "Please enter a valid donation amount.")
            return redirect("donate")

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
                messages.info(
                    request,
                    "A payment prompt has been sent to your phone. Enter your Mobile Money PIN to complete the donation."
                )
                return redirect("donation_verify", reference=donation.payment_reference)

            donation.status = "failed"
            donation.save(update_fields=["status"])
            messages.error(request, f"Mobile Money payment failed: {result.get('error', 'Unable to send prompt.')}")
            return redirect("donate")

        else:
            callback_url = request.build_absolute_uri(
                reverse("donation_verify", kwargs={"reference": donation.payment_reference})
            )
            if not settings.DEBUG and callback_url.startswith("http://"):
                callback_url = callback_url.replace("http://", "https://", 1)

            result = service.initiate_card_payment(donation, redirect_url=callback_url)
            if result.get("success"):
                payload_data = result.get("data", {})
                checkout_url = (
                    payload_data.get("data", {}).get("checkout_url")
                    or payload_data.get("checkout_url")
                )
                if checkout_url:
                    return redirect(checkout_url)

            donation.status = "failed"
            donation.save(update_fields=["status"])
            messages.error(
                request,
                f"Unable to initialize card checkout: {result.get('error', 'Please try again.')}"
            )
            return redirect("donate")

    return render(request, "index/donate.html", {"causes": causes_list})


def donation_verify(request, reference):
    # PayChangu Standard Checkout appends ?tx_ref=... on return; fall back to path reference
    tx_ref = request.GET.get("tx_ref") or reference
    donation = get_object_or_404(Donation, payment_reference=tx_ref)
    service = PayChanguService()

    if donation.status == "pending":
        if donation.payment_method == "mobile_money":
            result = service.verify_payment(donation.payment_reference)
        else:
            result = service.verify_hosted_payment(donation.payment_reference)

        if result.get("success"):
            outer_data = result.get("data", {})
            inner_data = outer_data.get("data", {}) if isinstance(outer_data.get("data"), dict) else {}
            tx_status = str(inner_data.get("status") or outer_data.get("status") or "").lower()

            if tx_status in ("success", "successful", "completed", "paid"):
                donation.mark_as_completed()
            elif tx_status in ("failed", "cancelled", "canceled", "expired"):
                donation.status = "failed"
                donation.save(update_fields=["status"])

    if request.GET.get("json") == "1":
        return JsonResponse({"status": donation.status, "reference": donation.payment_reference})

    return render(request, "index/donation-status.html", {"donation": donation})


@csrf_exempt
def paychangu_webhook(request):
    """Receives server-to-server payment confirmation from PayChangu."""
    if request.method == "POST":
        try:
            payload = json.loads(request.body)
            data = payload.get("data", payload)
            tx_ref = data.get("tx_ref") or data.get("charge_id") or payload.get("tx_ref") or payload.get("charge_id")
            if not tx_ref:
                return JsonResponse({"status": "missing reference"}, status=400)

            donation = Donation.objects.filter(payment_reference=tx_ref).first()
            if donation and donation.status != "completed":
                # Always verify server-side with PayChangu before marking completed
                service = PayChanguService()
                if donation.payment_method == "mobile_money":
                    verify_res = service.verify_payment(tx_ref)
                else:
                    verify_res = service.verify_hosted_payment(tx_ref)

                if verify_res.get("success"):
                    outer = verify_res.get("data", {})
                    inner = outer.get("data", {}) if isinstance(outer.get("data"), dict) else {}
                    verified_status = str(inner.get("status") or outer.get("status") or "").lower()
                    if verified_status in ("success", "successful", "completed", "paid"):
                        donation.mark_as_completed()

            return JsonResponse({"status": "received"}, status=200)
        except Exception:
            return JsonResponse({"status": "invalid payload"}, status=400)
    return JsonResponse({"detail": "Method not allowed"}, status=405)



