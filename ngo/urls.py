from django.conf.urls import handler404, handler500  # noqa: F401
from django.conf.urls.static import static
from django.urls import include, path

from . import settings
from index.admin import lasudo_admin_site

urlpatterns = [
    path("admin/", lasudo_admin_site.urls),
    path("ckeditor5/", include("django_ckeditor_5.urls")),
    path("", include("index.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)