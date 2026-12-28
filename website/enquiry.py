"""The website's "Get a quotation" form → a new enquiry (RFQ) in the ERP, channel "Website".

Spam guards (no captcha, nothing for a real visitor to do):
* a hidden trap field that people never see but bots fill in,
* a signed timestamp – forms sent back in under 3 seconds, or older than a day, are refused,
* the same phone number can't send twice within 2 minutes, and at most 40 website enquiries an hour.
"""
import logging
import re
from datetime import timedelta

from django.core import signing
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from erp.helpers import AVATAR_COLORS, to_date, to_int
from erp.models import Customer, Enquiry, EnquiryItem, ProductType, Technique

log = logging.getLogger(__name__)
SALT = "website-enquiry"
MAX_ART = 4 * 1024 * 1024  # Vercel refuses requests over 4.5 MB; the page shrinks big photos first


def form_token():
    return signing.dumps(timezone.now().timestamp(), salt=SALT)


def normalise_phone(v):
    digits = re.sub(r"\D", "", v or "")
    if digits.startswith("00"):
        digits = digits[2:]
    if digits.startswith("0"):
        digits = "92" + digits[1:]
    return digits


def validate(p, files):
    """Return (clean data, errors). errors: {field: message}; "form" for the whole form."""
    errors, d = {}, {}
    if p.get("nickname"):  # the hidden trap
        errors["form"] = "Sorry, that didn't go through. Please WhatsApp us instead."
    try:
        age = timezone.now().timestamp() - float(signing.loads(p.get("ts", ""), salt=SALT))
        if age < 3 or age > 86400:
            raise ValueError
    except (signing.BadSignature, ValueError, TypeError):
        errors["form"] = "The form timed out – please check your details and send it again."
    d["name"] = " ".join(p.get("name", "").split())[:80]
    if len(d["name"]) < 2:
        errors["name"] = "Please tell us your name."
    d["company"] = " ".join(p.get("company", "").split())[:120]
    d["phone"] = normalise_phone(p.get("phone"))
    if not 10 <= len(d["phone"]) <= 15:
        errors["phone"] = "Enter a WhatsApp / phone number we can reach you on, e.g. 0300 1234567."
    d["email"] = p.get("email", "").strip()[:120]
    if d["email"]:
        try:
            validate_email(d["email"])
        except ValidationError:
            errors["email"] = "That email address doesn't look right."
    d["city"] = p.get("city", "").strip()[:60]
    d["technique"] = Technique.objects.filter(is_active=True, pk=to_int(p.get("technique"))).first()
    d["product"] = ProductType.objects.filter(is_active=True, pk=to_int(p.get("product"))).first()
    if not d["product"]:
        errors["product"] = "Pick what we'll be printing on."
    d["qty"] = to_int(p.get("qty"), 0)
    if d["qty"] < 1:
        errors["qty"] = "Roughly how many pieces? An estimate is fine."
    d["required_by"] = to_date(p.get("required_by"))
    if d["required_by"] and d["required_by"] < timezone.localdate():
        errors["required_by"] = "That date has already passed."
    d["message"] = p.get("message", "").strip()[:1500]
    art = files.get("artwork")
    if art:
        if art.size > MAX_ART:
            errors["artwork"] = "That file is over 4 MB – please send a smaller picture, or WhatsApp it."
        elif not (art.content_type or "").startswith("image/"):
            errors["artwork"] = "Please attach a picture (JPG or PNG) of the design."
    d["artwork"] = art
    if not errors:
        since = timezone.now()
        if Enquiry.objects.filter(channel="website", created_at__gte=since - timedelta(hours=1)).count() >= 40:
            errors["form"] = "We're receiving a lot of enquiries right now – please WhatsApp us instead."
        elif Enquiry.objects.filter(channel="website", created_at__gte=since - timedelta(minutes=2),
                                    notes__contains=f"Phone: +{d['phone']}").exists():
            errors["form"] = "We've just received an enquiry from this number – we'll be in touch soon."
    return d, errors


def save(d):
    """Create the enquiry. Returns (enquiry, artwork_saved)."""
    who = d["company"] or d["name"]
    customer = Customer.objects.filter(name__iexact=who).first() or Customer.objects.create(
        name=who, contact_person=d["name"] if d["company"] else "", whatsapp=d["phone"][:20], city=d["city"],
        color=AVATAR_COLORS[Customer.objects.count() % len(AVATAR_COLORS)])
    notes = "\n".join(x for x in [
        "Sent from the website" + (f" ({d['page']} page)." if d.get("page") else "."), f"Phone: +{d['phone']}", d["email"] and f"Email: {d['email']}",
        d["city"] and f"City: {d['city']}", d["message"]] if x)
    e = Enquiry.objects.create(customer=customer, contact_person=d["name"], channel="website",
                               required_by=d["required_by"], notes=notes)
    technique = d["technique"] or Technique.objects.filter(is_active=True).first()
    item = EnquiryItem.objects.create(enquiry=e, product_type=d["product"], technique=technique,
                                      design_name=f"{d['product'].name} – website enquiry"[:120], quantity=d["qty"],
                                      notes="" if d["technique"] else "Printing method: not sure – please advise")
    saved = True
    if d["artwork"]:
        try:  # a storage problem must not lose the enquiry itself
            with transaction.atomic():
                item.reference = d["artwork"]
                item.save(update_fields=["reference"])
        except Exception:  # noqa: BLE001
            log.exception("Website enquiry %s: artwork upload failed", e.rfq_no)
            item.reference = ""
            e.notes += "\nThe customer attached artwork, but it couldn't be saved – ask for it on WhatsApp."
            e.save(update_fields=["notes"])
            saved = False
    return e, saved
