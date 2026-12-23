import segno
from django import template
from django.templatetags.static import static
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from erp.models import STAGE_META

register = template.Library()


@register.simple_tag
def icon(name, size=40, cls=""):
    """Colourful illustration icon (Fluent Emoji / Streamline, stored locally)."""
    return format_html('<img class="ico {}" src="{}" width="{}" height="{}" alt="" loading="lazy">',
                       cls, static(f"erp/icons/color/{name}.svg"), size, size)


@register.simple_tag
def icon_url(name):
    return static(f"erp/icons/color/{name}.svg")


@register.simple_tag
def ui(name, cls=""):
    """Monochrome line icon that takes the text colour (CSS mask)."""
    return format_html('<span class="ui {}" style="--i:url({})" aria-hidden="true"></span>',
                       cls, static(f"erp/icons/ui/{name}.svg"))


@register.filter
def stage(key):
    return STAGE_META.get(key, {})


@register.filter
def pct(part, whole):
    try:
        return min(100, round(part * 100 / whole)) if whole else 0
    except (TypeError, ValueError):
        return 0


@register.simple_tag
def qr_svg(data, scale=4):
    qr = segno.make(data, error="m")
    return mark_safe(qr.svg_inline(scale=scale, dark="#0b1020", light="#ffffff", border=2))


@register.filter
def split(value, sep=","):
    return [v for v in str(value).split(sep) if v]


@register.filter
def get_item(d, key):
    return d.get(key) if hasattr(d, "get") else None


@register.filter
def rs(value, decimals=2):
    """Rs 12,345.00 · negative shown as -Rs 1,200.00"""
    from decimal import Decimal, InvalidOperation
    try:
        v = Decimal(str(value or 0))
    except (InvalidOperation, ValueError):
        return value
    txt = f"{abs(v):,.{int(decimals)}f}"
    return f"-Rs {txt}" if v < 0 else f"Rs {txt}"


@register.filter
def money(value):
    """12,345.00 without the currency (table cells)."""
    return rs(value)[3:] if not str(rs(value)).startswith("-") else "-" + rs(value)[4:]


@register.filter
def in_words(value):
    from erp.helpers import amount_in_words
    return amount_in_words(value)


@register.filter
def qty(value):
    """Store quantities: 2.500 → '2.5', 1250.000 → '1,250'."""
    from decimal import Decimal
    try:
        d = Decimal(value or 0).quantize(Decimal("0.001"))
    except Exception:  # noqa: BLE001
        return value
    whole = f"{int(d):,}" if d >= 0 else f"-{int(-d):,}"
    frac = f"{abs(d) % 1:.3f}"[1:].rstrip("0").rstrip(".")
    return whole + frac


# ---------------------------------------------------------------- Urdu labels (glossary in erp/urdu.py)
@register.simple_tag
def bi(text, cls=""):
    """English label followed by its Urdu, kiosk style: {% bi "Invoice date" %}."""
    from erp.urdu import urdu
    u = urdu(text)
    if not u:
        return text
    return format_html('{} <span class="urdu ur-sub {}">{}</span>', text, cls, u)


@register.simple_tag
def ur(text, cls=""):
    """Only the Urdu for a label (empty when the glossary has none)."""
    from erp.urdu import urdu
    u = urdu(text)
    return format_html('<span class="urdu ur-sub {}">{}</span>', cls, u) if u else ""


@register.inclusion_tag("erp/_doc_band.html")
def doc_band(pin=False, slim=False):
    """The blue footer band on printed documents: factory address, contact / WhatsApp and email
    from the business profile (Bank & billing setup)."""
    from erp.models_finance import BusinessProfile
    return {"bp": BusinessProfile.get(), "pin": pin, "slim": slim}


@register.simple_tag(takes_context=True)
def docno(context, kind, obj, text=""):
    """A ✎ button that opens the "change number" dialog (static/erp/js/app.js), shown only to people
    who may edit that kind of document and only once the document has a number."""
    from django.middleware.csrf import get_token
    from django.urls import reverse
    from erp.numbering import KINDS
    model_name, field, feature, label = KINDS[kind]
    me, request = context.get("me"), context.get("request")
    value = getattr(obj, field, "") or ""
    if not (me and me.has(feature) and value and request):
        return ""
    max_len = type(obj)._meta.get_field(field).max_length
    return format_html(
        '<button type="button" class="docno-pen{}" data-docno="{}" data-value="{}" data-label="{}" data-max="{}" '
        'data-csrf="{}" data-next="{}" title="Change {}">✎{}</button>',
        " with-text" if text else "", reverse("change_docno", args=[kind, obj.pk]), value, label, max_len,
        get_token(request), _back_here(request), label.lower(), f" {text}" if text else "")


def _back_here(request):
    """This page's address without the one-time flags (auto-print, "saved!" banner)."""
    q = request.GET.copy()
    for k in ("print", "saved", "just_saved", "autoprint"):
        q.pop(k, None)
    return request.path + (f"?{q.urlencode()}" if q else "")

