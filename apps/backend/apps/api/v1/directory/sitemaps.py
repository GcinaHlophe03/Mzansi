from math import ceil
from urllib.parse import urlencode
from xml.etree.ElementTree import Element, SubElement, tostring

from django.conf import settings
from django.http import Http404, HttpResponse
from django.views.decorators.http import require_safe

from apps.stores.api.serializers import PublicStoreSerializer
from apps.stores.api.views import public_stores

PAGE_SIZE = 1000


def occupied_locations():
    return public_stores().filter(category__is_active=True).exclude(city="").exclude(province="").values_list(
        "city", "province", "category__slug",
    ).order_by("city", "province", "category__slug").distinct()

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
    for page in range(1, ceil(occupied_locations().count() / PAGE_SIZE) + 1):
        SubElement(SubElement(root, "sitemap"), "loc").text = f"{origin}/sitemap-locations-{page}.xml"
    return xml_response(root)


@require_safe
def location_sitemap(request, page):
    if page < 1:
        raise Http404
    start = (page - 1) * PAGE_SIZE
    locations = list(occupied_locations()[start:start + PAGE_SIZE])
    if not locations:
        raise Http404
    origin = settings.WEB_URL.rstrip("/")
    root = Element("urlset", xmlns=SITEMAP_NAMESPACE)
    for city, province, category in locations:
        query = urlencode({"city": city, "province": province})
        SubElement(SubElement(root, "url"), "loc").text = f"{origin}/directory/{category}/?{query}"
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
