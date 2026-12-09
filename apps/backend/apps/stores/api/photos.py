from django.core import signing
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe

from apps.stores.models import DirectoryPhoto
from apps.stores.photo_storage import PHOTO_SALT, PHOTO_URL_LIFETIME


@require_safe
def directory_photo(request, photo_id):
    try:
        signed_id = signing.loads(
            request.GET.get("token", ""), salt=PHOTO_SALT, max_age=PHOTO_URL_LIFETIME,
        )
    except signing.BadSignature as exc:
        raise Http404 from exc
    if signed_id != str(photo_id):
        raise Http404
    photo = get_object_or_404(DirectoryPhoto, pk=photo_id)
    return HttpResponse(
        bytes(photo.data),
        content_type="image/webp",
        headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"},
    )
