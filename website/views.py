"""The public website (mehranprints.vercel.app/).

Visitors see the homepage and a page for each printing method (/services/<slug>/). Signed-in staff who open "/"
go straight into the ERP as before; they can still look at the website with /?site.
The text lives in content.py.
"""
import json
from urllib.parse import quote

from django.conf import settings
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import escape
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST

from erp.access import first_screen, get_member
from erp.models import ProductType, Technique
from erp.models_finance import BusinessProfile

from . import enquiry as enq
from .content import BY_SLUG, CHECKS, COMPARE_ROWS, FINDER, PRODUCTS, SOCIAL, STEPS, STRIP, TECHNIQUES, general_faq

# ERP addresses search engines should stay out of (all of them need a login anyway)
PRIVATE = ["admin", "accounts", "billing", "bills", "challan", "customers", "dashboard", "enquiry", "expenses", "invoices",
           "j", "kiosk", "ledger", "login", "logout", "machines", "number", "offline", "orders", "payments", "pipeline",
           "quick", "reports", "rfq", "store", "team", "vendors", "media"]


def home(request):
    member = get_member(request.user)
    if member and "site" not in request.GET and "sent" not in request.GET:
        return redirect(first_screen(member))
    return _home(request)


def service(request, slug):
    t = BY_SLUG.get(slug)
    if not t:
        raise Http404("No such printing method")
    return _service(request, t)


# ---------------------------------------------------------------------------------------------------- pages
def _home(request, errors=None, post=None, status=200):
    ctx = _common(request, errors, post)
    bp = ctx["bp"]
    faq = general_faq(bp)
    ctx.update({
        "page": "home", "home_url": "", "faq": faq, "steps": STEPS, "checks": CHECKS,
        "hero_videos": [getattr(settings, "SITE_HERO_VIDEO", "") or static("website/video/hero.mp4")],
        "compare": _compare(None),
        "map_link": "https://www.google.com/maps/search/?api=1&query=" + quote(bp.full_address or bp.name),
        "map_query": quote(bp.full_address or bp.name),
        "ld_json": _ld([_website(request, bp), _business(request, bp), _faq_ld(faq)]),
    })
    return render(request, "website/homepage.html", ctx, status=status)


def _service(request, t, errors=None, post=None, status=200):
    ctx = _common(request, errors, post, preselect=t)
    bp = ctx["bp"]
    faq = t["faq"] + general_faq(bp)[:3]
    url = request.build_absolute_uri(reverse("service", args=[t["slug"]]))
    i = TECHNIQUES.index(t)
    ctx.update({
        "page": t["slug"], "home_url": "/", "t": t, "n": i + 1, "faq": faq,
        "others": [x for x in TECHNIQUES if x is not t],
        "next": TECHNIQUES[(i + 1) % len(TECHNIQUES)], "prev": TECHNIQUES[i - 1],
        # its own clip if one is added as static/website/video/<slug>.mp4, otherwise the homepage clip
        "hero_videos": [static(f"website/video/{t['slug']}.mp4"),
                        getattr(settings, "SITE_HERO_VIDEO", "") or static("website/video/hero.mp4")],
        "compare": _compare(t), "facts": [(label, t["facts"][key]) for key, label in COMPARE_ROWS],
        "og_image": request.build_absolute_uri(static(t["photo"])), "og_image_alt": t["photo_alt"],
        "ld_json": _ld([
            _website(request, bp),
            _business(request, bp),
            {"@type": "Service", "@id": url + "#service", "name": t["name"], "serviceType": t["name"],
             "description": t["seo_desc"], "url": url, "provider": {"@id": _home_url(request) + "#business"},
             "areaServed": {"@type": "Country", "name": "Pakistan"},
             "image": [request.build_absolute_uri(static(x)) for x in t["slides"]],
             "audience": {"@type": "BusinessAudience", "audienceType": "Garment and textile businesses"}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": _home_url(request)},
                {"@type": "ListItem", "position": 2, "name": "Services", "item": _home_url(request) + "#services"},
                {"@type": "ListItem", "position": 3, "name": t["name"], "item": url}]},
            _faq_ld(faq),
        ]),
    })
    return render(request, "website/service.html", ctx, status=status)


PHOTO_DIR = settings.BASE_DIR / "static" / "website" / "img" / "photos"


def _slides(t):
    """A method's photos, shown one after another: <slug>.jpg, then <slug>-2.jpg, <slug>-3.jpg … if they exist."""
    extra = []
    for f in PHOTO_DIR.glob(f"{t['slug']}-*"):
        num = f.stem[len(t["slug"]) + 1:]
        if num.isdigit() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            extra.append((int(num), f"website/img/photos/{f.name}"))
    return [t["photo"]] + [path for _, path in sorted(extra)]


def _common(request, errors=None, post=None, preselect=None):
    bp = BusinessProfile.get()
    for t in TECHNIQUES:
        t["slides"] = _slides(t)
    hello = "Assalam-o-Alaikum Mehran Prints, I'd like a quotation for printing" + (
        f" ({preselect['ask']})." if preselect else ".")
    techniques = list(Technique.objects.filter(is_active=True))
    if post is not None:
        tech_checked = post.get("technique", "")
    else:  # on a method's own page its chip starts ticked
        match = preselect and next((x for x in techniques if x.name.lower() == preselect["db"].lower()), None)
        tech_checked = str(match.pk) if match else ""
    return {
        "bp": bp, "wa": f"{bp.whatsapp_link}?text={quote(hello)}" if bp.whatsapp_link else "",
        "techniques": TECHNIQUES, "products": PRODUCTS, "strip": STRIP, "canonical": request.build_absolute_uri(request.path),
        "social": SOCIAL,
        # the picture shown when the page is shared (WhatsApp, Facebook, LinkedIn …): a real factory photo
        "og_image": request.build_absolute_uri(static(TECHNIQUES[0]["photo"])),
        "og_image_alt": f"{bp.name} – {TECHNIQUES[0]['photo_alt']}",
        "form_techniques": techniques, "form_products": ProductType.objects.filter(is_active=True),
        "tech_checked": tech_checked, "form_from": preselect["slug"] if preselect else "",
        "form_token": enq.form_token(), "errors": errors or {}, "post": post or {},
        "sent": request.GET.get("sent", "")[:30], "art_failed": request.GET.get("art") == "0",
        "today": timezone.localdate(), "year": timezone.localdate().year,
        "finder": FINDER, "finder_methods": [
            {k: t[k] for k in ("slug", "name", "short", "ask", "db", "accent")}
            | {"url": reverse("service", args=[t["slug"]]), "icon": static(f"erp/icons/color/{t['icon']}.svg")}
            for t in TECHNIQUES],
    }


def _compare(current):
    """Rows for the "compare the methods" table; the page's own method is highlighted."""
    return [{"label": label, "cells": [{"v": t["facts"][key], "on": t is current, "slug": t["slug"]} for t in TECHNIQUES]}
            for key, label in COMPARE_ROWS]


# ---------------------------------------------------------------------------------------------------- SEO data
def _home_url(request):
    return request.build_absolute_uri("/")


def _business(request, bp):
    home = _home_url(request)
    d = {
        "@type": "LocalBusiness", "@id": home + "#business", "name": bp.name, "description": bp.tagline,
        "url": home, "logo": request.build_absolute_uri(static("erp/img/logo-full.png")),
        "telephone": bp.phone or None, "email": bp.email or None,
        "areaServed": {"@type": "Country", "name": "Pakistan"},
        "address": {"@type": "PostalAddress", "streetAddress": bp.address, "addressLocality": bp.city,
                    "addressCountry": "PK"} if bp.address else None,
        "sameAs": [url for _, url, _ in SOCIAL],
        "slogan": bp.tagline or None,
        "image": [request.build_absolute_uri(static(t["photo"])) for t in TECHNIQUES],
        "knowsAbout": [t["name"] for t in TECHNIQUES] + [name for name, *_ in PRODUCTS],
        "hasOfferCatalog": {"@type": "OfferCatalog", "name": "Fabric printing", "itemListElement": [
            {"@type": "Offer", "itemOffered": {"@type": "Service", "name": t["name"],
                                               "url": request.build_absolute_uri(reverse("service", args=[t["slug"]]))}}
            for t in TECHNIQUES]},
    }
    return {k: v for k, v in d.items() if v}


def _website(request, bp):
    return {"@type": "WebSite", "@id": _home_url(request) + "#website", "url": _home_url(request), "name": bp.name,
            "inLanguage": "en-PK", "publisher": {"@id": _home_url(request) + "#business"}}


def _faq_ld(faq):
    return {"@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}


def _ld(graph):
    return mark_safe(json.dumps({"@context": "https://schema.org", "@graph": graph}).replace("<", "\\u003c"))


def _pics(t):
    """Every photo of a method (its slideshow and showcase), for the image sitemap."""
    return _slides(t) + [f"website/img/portfolio/{t['slug']}/{f}" for f, _ in t.get("portfolio", [])]


def sitemap(request):
    """Pages plus their photos, so the photos can show in Google Images too."""
    abs_ = request.build_absolute_uri
    pages = [(_home_url(request), "1.0", [x for t in TECHNIQUES for x in _slides(t)] + [p for p, _ in STRIP])] + [
        (abs_(reverse("service", args=[t["slug"]])), "0.8", _pics(t)) for t in TECHNIQUES]
    body = "".join(f"<url><loc>{u}</loc><changefreq>monthly</changefreq><priority>{pr}</priority>"
                   + "".join(f"<image:image><image:loc>{escape(abs_(static(img)))}</image:loc></image:image>"
                             for img in dict.fromkeys(imgs))
                   + "</url>" for u, pr, imgs in pages)
    return HttpResponse('<?xml version="1.0" encoding="UTF-8"?>\n'
                        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                        f'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">{body}</urlset>',
                        content_type="application/xml")


def llms(request):
    """/llms.txt – a plain summary of the business for AI assistants (ChatGPT, Claude, Perplexity, Gemini …)."""
    bp = BusinessProfile.get()
    abs_ = request.build_absolute_uri
    out = [f"# {bp.name}", "",
           f"> {bp.name} is a fabric and garment printing factory in {bp.city or 'Karachi'}, Pakistan, with 20+ years of "
           "experience printing for customers across Pakistan. Export-quality prints, fast turnaround, a sample for "
           "approval before every bulk order and quality checks on every lot.", ""]
    contact = [("Website", _home_url(request)), ("Phone / WhatsApp", bp.phone), ("Email", bp.email),
               ("Address", bp.full_address)] + [(n, u) for n, u, _ in SOCIAL]
    out += ["## Contact", ""] + [f"- {k}: {v}" for k, v in contact if v] + ["", "## Printing services", ""]
    for t in TECHNIQUES:
        out.append(f"- [{t['name']}]({abs_(reverse('service', args=[t['slug']]))}): {t['seo_desc']}")
    for t in TECHNIQUES:
        out += ["", f"### {t['name']}", "", t["intro"], ""]
        if t.get("equipment"):
            out += [f"- {n}: {label}" for n, label in t["equipment"]["stats"]]
        out += [f"- Best for: {', '.join(t['best_for'])}", f"- Works on: {', '.join(t['works_on'])}"]
        out += [f"- {label}: {t['facts'][key]}" for key, label in COMPARE_ROWS]
    out += ["", "## Questions customers ask", ""]
    for q, a in general_faq(bp):
        out += [f"- {q} {a}"]
    return HttpResponse("\n".join(out) + "\n", content_type="text/plain; charset=utf-8")


def robots(request):
    lines = ["User-agent: *", "Allow: /"] + [f"Disallow: /{p}/" for p in PRIVATE] + [
        "Disallow: /manifest.webmanifest", "Disallow: /sw.js", "",
        f"Sitemap: {request.build_absolute_uri(reverse('sitemap'))}", ""]
    return HttpResponse("\n".join(lines), content_type="text/plain")


# ---------------------------------------------------------------------------------------------------- the form
@require_POST
def enquiry(request):
    """The "Get a quotation" form. Answers JSON to the page's script, or a normal page without JavaScript."""
    wants_json = request.headers.get("X-Requested-With") == "fetch"
    src = BY_SLUG.get(request.POST.get("from", ""))
    d, errors = enq.validate(request.POST, request.FILES)
    if errors:
        if wants_json:
            return JsonResponse({"ok": False, "errors": errors}, status=400)
        if src:
            return _service(request, src, errors=errors, post=request.POST, status=400)
        return _home(request, errors=errors, post=request.POST, status=400)
    d["page"] = src["name"] if src else ""
    e, art_ok = enq.save(d)
    if wants_json:
        return JsonResponse({"ok": True, "ref": e.rfq_no, "artwork_saved": art_ok})
    back = reverse("service", args=[src["slug"]]) if src else "/"
    return redirect(f"{back}?sent={e.rfq_no}{'' if art_ok else '&art=0'}#enquiry")
