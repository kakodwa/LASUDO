from .models import OrganizationConfig


def organization_config(request):
    """Makes the OrganizationConfig singleton available as {{ org }} in all templates."""
    return {
        "org": OrganizationConfig.objects.first()
    }