from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import (
    include,
    path,
)

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)


from apps.stores.api.photos import directory_photo


urlpatterns = [
    path("directory-photos/<uuid:photo_id>/", directory_photo, name="directory-photo"),
    path(
        "admin/",
        admin.site.urls,
    ),

    path(
        "api/v1/",
        include(
            (
                "apps.api.v1.urls",
                "v1",
            ),
            namespace="v1",
        ),
    ),

    path(
        "api/schema/",
        SpectacularAPIView.as_view(),
        name="schema",
    ),

    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(
            url_name="schema"
        ),
        name="swagger-ui",
    ),

    path(
        "api/redoc/",
        SpectacularRedocView.as_view(
            url_name="schema"
        ),
        name="redoc",
    ),
]

if settings.DEBUG and getattr(settings, "SERVE_LOCAL_PUBLIC_MEDIA", False):
    urlpatterns += static(settings.PUBLIC_MEDIA_URL, document_root=settings.PUBLIC_MEDIA_ROOT)
