import uuid
from decimal import Decimal
from django.db import models
from django.utils.text import slugify
from django_ckeditor_5.fields import CKEditor5Field
from django.core.validators import FileExtensionValidator
from cloudinary_storage.storage import VideoMediaCloudinaryStorage, RawMediaCloudinaryStorage


class OrganizationConfig(models.Model):
    """Singleton configuration to rebrand the entire site for any NGO."""
    name = models.CharField(max_length=150, default="Hope Foundation")
    tagline = models.CharField(max_length=255, default="Empowering Communities, Changing Lives")
    who_we_are = models.TextField(blank=True, help_text="Main 'Who We Are' narrative shown on About & Home pages")
    mission_statement = models.TextField()
    vision_statement = models.TextField(blank=True)
    target_communities = models.TextField(blank=True, help_text="People and communities we serve")
    geographic_focus = models.TextField(blank=True, help_text="Geographic areas and expansion criteria")
    logo = models.ImageField(upload_to="branding/", blank=True, null=True)
    primary_color = models.CharField(max_length=7, default="#0F766E", help_text="Hex code e.g. #0F766E")
    accent_color = models.CharField(max_length=7, default="#F59E0B", help_text="Hex code e.g. #F59E0B")
    email = models.EmailField(default="info@example.org")
    phone = models.CharField(max_length=30, default="+1 234 567 890")
    address = models.CharField(max_length=255, default="123 Community Ave")
    facebook_url = models.URLField(blank=True)
    twitter_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)

    class Meta:
        verbose_name = "Organization Configuration"
        verbose_name_plural = "Organization Configuration"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class CoreValue(models.Model):
    title = models.CharField(max_length=120)
    description = models.TextField()
    icon_class = models.CharField(max_length=50, default="bi-check-circle-fill", help_text="Bootstrap icon class e.g. bi-shield-check")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.title


class WorkPrinciple(models.Model):
    title = models.CharField(max_length=120)
    description = models.TextField()
    order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "How We Work Principle"
        verbose_name_plural = "How We Work Principles"
        ordering = ["order"]

    def __str__(self):
        return self.title

class ImpactMetric(models.Model):
    label = models.CharField(max_length=100, help_text="e.g., Clean Water Wells Built")
    value = models.CharField(max_length=50, help_text="e.g., 140+ or $1.2M")
    icon_class = models.CharField(max_length=50, default="bi-heart-fill")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.value} - {self.label}"


class Cause(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    category = models.CharField(max_length=100, default="Community")
    summary = models.TextField(max_length=300)
    description = CKEditor5Field("Description", config_name="extends")
    image = models.ImageField(upload_to="causes/", blank=True, null=True)
    goal_amount = models.DecimalField(max_digits=10, decimal_places=2, default=10000.00)
    raised_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    is_featured = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    @property
    def progress_percentage(self):
        if self.goal_amount <= 0:
            return 0
        return min(int((self.raised_amount / self.goal_amount) * 100), 100)

    class Meta:
        verbose_name = "Program (What We Do)"
        verbose_name_plural = "What We Do (Programs)"

    def __str__(self):
        return self.title


class Event(models.Model):
    title = models.CharField(max_length=200)
    date = models.DateTimeField()
    location = models.CharField(max_length=200)
    description = models.TextField()
    registration_link = models.URLField(blank=True)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return self.title


class TeamMember(models.Model):
    name = models.CharField(max_length=120)
    role = models.CharField(max_length=120)
    bio = models.TextField(blank=True)
    photo = models.ImageField(upload_to="team/", blank=True, null=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.name} ({self.role})"


class MediaGallery(models.Model):
    MEDIA_TYPES = [
        ("image", "Photo"),
        ("video", "Video"),
    ]
    title = models.CharField(max_length=150)
    media_type = models.CharField(max_length=10, choices=MEDIA_TYPES, default="image")
    image = models.ImageField(upload_to="gallery/photos/", blank=True, null=True)
    video = models.FileField(
        upload_to="gallery/videos/",
        storage=VideoMediaCloudinaryStorage(),
        validators=[FileExtensionValidator(allowed_extensions=["mp4", "mov", "webm", "avi"])],
        blank=True,
        null=True,
        help_text="Upload MP4, MOV, or WebM videos",
    )
    caption = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Media Gallery"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.media_type})"


class VolunteerApplication(models.Model):
    full_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    area_of_interest = models.CharField(max_length=150)
    availability = models.CharField(max_length=100)
    message = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.full_name} - {self.area_of_interest}"


class ContactMessage(models.Model):
    name = models.CharField(max_length=150)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.subject} from {self.name}"


class Vacancy(models.Model):
    JOB_TYPE_CHOICES = [
        ("Full-Time", "Full-Time"),
        ("Part-Time", "Part-Time"),
        ("Contract", "Contract"),
        ("Internship", "Internship"),
    ]

    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    department = models.CharField(max_length=100, default="Programs")
    location = models.CharField(max_length=150, default="Balaka, Malawi")
    job_type = models.CharField(max_length=50, choices=JOB_TYPE_CHOICES, default="Full-Time")
    summary = models.TextField(max_length=300, help_text="Short overview shown on the careers list")
    description = CKEditor5Field("Description", config_name="extends")
    attachment = models.FileField(
        upload_to="vacancies/",
        storage=RawMediaCloudinaryStorage(),
        blank=True,
        null=True,
        help_text="Optional PDF/DOCX job advert or Terms of Reference",
    )
    deadline = models.DateField(help_text="Application closing date")
    is_active = models.BooleanField(default=True, help_text="Uncheck to hide this vacancy from the website")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "Vacancies"
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while Vacancy.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.location})"


class JobApplication(models.Model):
    vacancy = models.ForeignKey(Vacancy, on_delete=models.CASCADE, related_name="applications")
    full_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    cv = models.FileField(
        upload_to="applications/cvs/",
        storage=RawMediaCloudinaryStorage(),
    )
    cover_letter = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.full_name} — {self.vacancy.title}"


class Donation(models.Model):
    PAYMENT_METHODS = [
        ("mobile_money", "Mobile Money (Airtel / Mpamba)"),
        ("card", "Card / Bank (PayChangu Checkout)"),
    ]
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    ]

    cause = models.ForeignKey(
        Cause, on_delete=models.SET_NULL, null=True, blank=True, related_name="donations"
    )
    donor_name = models.CharField(max_length=150, default="Anonymous Donor")
    donor_email = models.EmailField()
    phone_number = models.CharField(max_length=20, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10, default="MWK")
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default="mobile_money")
    payment_reference = models.CharField(max_length=100, unique=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.payment_reference:
            self.payment_reference = f"DON-{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)

    def mark_as_completed(self):
        if self.status != "completed":
            self.status = "completed"
            self.save(update_fields=["status"])
            if self.cause:
                self.cause.raised_amount = (self.cause.raised_amount or Decimal("0.00")) + self.amount
                self.cause.save(update_fields=["raised_amount"])

    def __str__(self):
        return f"{self.donor_name} - {self.currency} {self.amount} ({self.status})"