"""The public website (mehranprints.vercel.app/).

Visitors see the homepage. Signed-in staff who open "/" go straight into the ERP as before;
they can still look at the website with /?site.
"""
import json
from urllib.parse import quote

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from django.templatetags.static import static
from django.utils import timezone
from django.utils.safestring import mark_safe

from erp.access import first_screen, get_member
from erp.models import ProductType, Technique
from erp.models_finance import BusinessProfile

from . import enquiry as enq

SERVICES = [
    {"key": "screen", "icon": "screens", "name": "Machine screen printing", "ask": "machine screen printing",
     "text": "Sharp, consistent multi-colour prints for bulk orders – the same result on the first piece and the last.",
     "best": "Bulk orders, solid colours, logos and text", "works": "Cotton, blends and fleece – T-shirts, hoodies, trousers",
     "finish": "Bright, opaque colour that lasts"},
    {"key": "table", "icon": "table", "name": "Table printing", "ask": "table printing",
     "text": "Hand-table printing for all-over and large designs, and for fabric by the metre.",
     "best": "All-over and oversized prints, fabric rolls, towels", "works": "Fabric by the metre, towels and garments",
     "finish": "Even coverage over large areas"},
    {"key": "sublimation", "icon": "sublimation", "name": "Sublimation", "ask": "sublimation",
     "text": "Full-colour, photo-quality prints that become part of polyester fabric – no feel, no cracking.",
     "best": "Photos, gradients and full-colour all-over designs", "works": "Polyester and poly-rich fabric in light colours",
     "finish": "Nothing to feel – the colour is in the fibre"},
    {"key": "heat", "icon": "heat", "name": "Heat transfer", "ask": "heat transfer",
     "text": "Fine detail, logos, labels and short runs pressed onto almost any garment.",
     "best": "Fine detail, small logos, labels, names and numbers", "works": "Most fabrics, including dark garments",
     "finish": "Crisp edges with a smooth, slightly raised feel"},
    {"key": "dtf", "icon": "printer", "name": "DTF printing", "ask": "DTF printing",
     "text": "Direct-to-film: full-colour designs printed on film and pressed onto the garment – no screens needed.",
     "best": "Detailed multi-colour logos and artwork, small to medium runs", "works": "Cotton, polyester and blends – light and dark garments",
     "finish": "Vivid colour with a soft, flexible feel"},
]
PRODUCTS = [("tshirt", "T-shirts"), ("hoodie", "Hoodies"), ("trousers", "Trousers"), ("jacket", "Jackets"),
            ("towel", "Towels"), ("fabric", "Fabric")]
STEPS = [
    ("design", "Send your design", "Share the artwork, garment, colours and quantity on WhatsApp or email."),
    ("receipt", "Get a quotation", "A clear rate per piece, screen charges and delivery time."),
    ("screens", "Screens & sample", "We make the screens in-house and print a sample on your fabric."),
    ("approved", "You approve", "Check the sample. Comments? We adjust and re-sample until it is right."),
    ("production", "Bulk production", "Your stock is printed on our machines, lot by lot, and tracked throughout."),
    ("truck", "Checked & delivered", "Quality checked, counted and delivered with a challan."),
]
CHECKS = [("wash", "Wash fastness"), ("crack", "Crack test"), ("durability", "Durability"), ("feel", "Hand feel")]


def faq(bp):
    """Answers follow the terms printed on our quotations."""
    return [
        ("How do I get a quotation?",
         "Fill in the form on this page or WhatsApp us with the garment, printing method, quantity and a picture of the "
         "design. Your quotation shows the rate per piece, screen charges and the delivery time."),
        ("Do you supply the garments or fabric?",
         "Usually you send us your garments or fabric and we print them. Tell us if you need something different."),
        ("Will I see a sample before bulk printing?",
         "Yes. We print a sample on your fabric first. If you have comments, we adjust and re-sample until you approve it."),
        ("How long does bulk printing take?",
         "It depends on the design and the quantity. Your quotation states the delivery time, counted from sample approval "
         "and receipt of your bulk stock."),
        ("What are the payment terms?",
         "Normally 50% advance and the balance on delivery. The terms are confirmed on your quotation."),
        ("Where do I send my purchase order?",
         f"Email your PO to {bp.email}." if bp.email else "Send your PO on WhatsApp or by email."),
        ("What artwork should I send?",
         "Any clear picture of the design is enough to get a quotation. For production we'll ask for the artwork file, "
         "or our design team prepares the colour separations for you."),
    ]


def home(request):
    member = get_member(request.user)
    if member and "site" not in request.GET and "sent" not in request.GET:
        return redirect(first_screen(member))
    return _render(request)


def _render(request, errors=None, post=None, status=200):
    bp = BusinessProfile.get()
    hello = "Assalam-o-Alaikum Mehran Prints, I'd like a quotation for printing."
    wa = f"{bp.whatsapp_link}?text={quote(hello)}" if bp.whatsapp_link else ""
    ld = {
        "@context": "https://schema.org", "@type": "LocalBusiness", "name": bp.name,
        "description": bp.tagline, "url": request.build_absolute_uri("/"),
        "logo": request.build_absolute_uri(static("erp/img/logo-full.png")),
        "telephone": bp.phone or None, "email": bp.email or None,
        "address": {"@type": "PostalAddress", "streetAddress": bp.address, "addressLocality": bp.city,
                    "addressCountry": "PK"} if bp.address else None,
    }
    ld = json.dumps({k: v for k, v in ld.items() if v}).replace("<", "\\u003c")
    return render(request, "website/homepage.html", {
        "bp": bp, "wa": wa, "services": SERVICES, "products": PRODUCTS, "steps": STEPS, "checks": CHECKS,
        "hero_video": getattr(settings, "SITE_HERO_VIDEO", "") or static("website/video/hero.mp4"),
        "map_link": "https://www.google.com/maps/search/?api=1&query=" + quote(bp.full_address or bp.name),
        "map_query": quote(bp.full_address or bp.name), "faq": faq(bp),
        "ld_json": mark_safe(ld), "year": timezone.localdate().year,
        "form_techniques": Technique.objects.filter(is_active=True), "form_products": ProductType.objects.filter(is_active=True),
        "form_token": enq.form_token(), "errors": errors or {}, "post": post or {},
        "sent": request.GET.get("sent", "")[:30], "art_failed": request.GET.get("art") == "0",
        "today": timezone.localdate(),
    }, status=status)


@require_POST
def enquiry(request):
    """The "Get a quotation" form. Answers JSON to the page's script, or a normal page without JavaScript."""
    wants_json = request.headers.get("X-Requested-With") == "fetch"
    d, errors = enq.validate(request.POST, request.FILES)
    if errors:
        if wants_json:
            return JsonResponse({"ok": False, "errors": errors}, status=400)
        return _render(request, errors=errors, post=request.POST, status=400)
    e, art_ok = enq.save(d)
    if wants_json:
        return JsonResponse({"ok": True, "ref": e.rfq_no, "artwork_saved": art_ok})
    return redirect(f"/?sent={e.rfq_no}{'' if art_ok else '&art=0'}#enquiry")
