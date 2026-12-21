"""Instant "＋ Add new" from any dropdown or tile list – no leaving the screen.

POST /quick/<kind>/ with a name (and a few optional details) → JSON describing the new (or already
existing, same name) record, which the page adds to its list and selects straight away.
"""
from django.http import JsonResponse
from django.templatetags.static import static
from django.views.decorators.http import require_POST

from .access import require
from .helpers import AVATAR_COLORS
from .models import Customer, ProductType, Technique
from .models_finance import ExpenseCategory
from .models_store import Material, Vendor, qfmt


def _color(model):
    return AVATAR_COLORS[model.objects.count() % len(AVATAR_COLORS)]


def _person(obj):
    sub = " · ".join(x for x in (obj.city, obj.contact_person) if x)
    return {"id": obj.pk, "text": obj.name, "sub": sub, "color": obj.color, "initials": obj.initials}


def _customer(p):
    name = p.get("name", "").strip()[:120]
    c = Customer.objects.filter(name__iexact=name).first()
    if not c:
        c = Customer.objects.create(name=name, city=p.get("city", "").strip()[:60],
                                    contact_person=p.get("contact", "").strip()[:80],
                                    whatsapp="".join(ch for ch in p.get("phone", "") if ch.isdigit())[:20],
                                    color=_color(Customer))
    return c, _person(c)


def _vendor(p):
    name = p.get("name", "").strip()[:120]
    v = Vendor.objects.filter(name__iexact=name).first()
    if not v:
        v = Vendor.objects.create(name=name, city=p.get("city", "").strip()[:60] or "Karachi",
                                  contact_person=p.get("contact", "").strip()[:80],
                                  phone=p.get("phone", "").strip()[:40], color=_color(Vendor))
    return v, _person(v)


def _material(p):
    name = p.get("name", "").strip()[:100]
    m = Material.objects.filter(name__iexact=name).first()
    if not m:
        kind = p.get("kind") if p.get("kind") in Material.KIND_META else "other"
        unit = p.get("unit") if p.get("unit") in dict(Material.UNITS) else "kg"
        m = Material.objects.create(name=name, urdu=p.get("urdu", "").strip()[:100], kind=kind, unit=unit,
                                    sort=Material.objects.count())
    m.active = True
    m.save(update_fields=["active"])
    return m, {"id": m.pk, "name": m.name, "urdu": m.urdu, "kind": m.kind, "kind_label": m.meta["label"],
               "unit": m.get_unit_display(), "stock": qfmt(m.stock), "rate": "", "icon": static(f"erp/icons/color/{m.icon}.svg")}


def _simple(model, icon, extra=None):
    def make(p):
        name = p.get("name", "").strip()[:60]
        obj = model.objects.filter(name__iexact=name).first()
        if not obj:
            fields = {"name": name, "icon": icon}
            if extra:
                fields.update(extra(p))
            obj = model.objects.create(**fields)
        for flag in ("is_active", "active"):          # re-typing a hidden one brings it back
            if hasattr(obj, flag) and not getattr(obj, flag):
                setattr(obj, flag, True)
                obj.save(update_fields=[flag])
        return obj, {"id": obj.pk, "text": obj.name, "urdu": getattr(obj, "urdu", ""),
                     "color": getattr(obj, "color", ""), "icon": static(f"erp/icons/color/{obj.icon}.svg")}
    return make


KINDS = {
    "customer": (("new_order", "rfq", "invoices", "payments", "customers", "jobs", "ledgers"), _customer),
    "vendor": (("store_receive", "store", "vendor_bills", "vendor_payments"), _vendor),
    "material": (("store_receive", "store_issue", "issue_material", "store", "vendor_bills"), _material),
    "product": (("new_order", "rfq"), _simple(ProductType, "tshirt")),
    "technique": (("new_order", "rfq"), _simple(Technique, "printer",
                                                 lambda p: {"color": _color(Technique)})),
    "expense_category": (("expenses", "ledgers"), _simple(
        ExpenseCategory, "money-with-wings",
        lambda p: {"urdu": p.get("urdu", "").strip()[:60], "color": _color(ExpenseCategory),
                   "sort": ExpenseCategory.objects.count() + 10})),
}


@require(kiosk=True)
@require_POST
def quick_add(request, kind):
    spec = KINDS.get(kind)
    if not spec:
        return JsonResponse({"error": "Unknown list."}, status=404)
    features, make = spec
    if not any(request.member.has(f) for f in features):
        return JsonResponse({"error": "You don't have access to add these. Ask an admin."}, status=403)
    if not request.POST.get("name", "").strip():
        return JsonResponse({"error": "Type a name first."}, status=400)
    _, data = make(request.POST)
    return JsonResponse(data)
