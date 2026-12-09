from math import ceil
from xml.etree.ElementTree import Element, SubElement, tostring

from django.conf import settings
from django.http import Http404, HttpResponse
from django.views.decorators.http import require_safe

from apps.stores.api.serializers import PublicStoreSerializer
from apps.stores.api.views import public_stores

PAGE_SIZE = 1000
SITEMAP_NAMESPACE = "http://www.sitemaps.org/schemas/sitemap/0.9"


def xml_response(root):
    return HttpResponse(tostring(root, encoding="utf-8", xml_declaration=True), content_type="application/xml")


@require_safe
def sitemap_index(request):
    number = max(1, ceil(public_stores().count() / PAGE_SIZE))
    origin = settings.WEB_URL.rstrip("/")
    root = Element("sitemapindex", xmlns=SITEMAP_NAMESPACE)
    for page in range(1, number + 1):
        SubElement(SubElement(root, "sitemap"), "loc").text = f"{origin}/sitemap-{page}.xml"
    return xml_response(root)


@require_safe
def sitemap_page(request, page):
    if page < 1:
        raise Http404
    origin = settings.WEB_URL.rstrip("/")
    root = Element("urlset", xmlns=SITEMAP_NAMESPACE)
    if page == 1:
        for path in ("/", "/directory/", "/businesses/"):
            SubElement(SubElement(root, "url"), "loc").text = origin + path
    start = (page - 1) * PAGE_SIZE
    stores = list(public_stores().order_by("pk")[start:start + PAGE_SIZE])
    if page > 1 and not stores:
        raise Http404
    paths = PublicStoreSerializer()
    for store in stores:
        SubElement(SubElement(root, "url"), "loc").text = origin + paths.get_directory_path(store)
    return xml_response(root)
