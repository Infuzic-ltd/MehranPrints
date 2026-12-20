"""Raw-material store: receive from vendors (GRN), issue to the floor / a job, stock cards, materials setup."""
from collections import defaultdict
from urllib.parse import urlencode

from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .access import require
from .helpers import to_date, to_int, to_money, to_qty
from .models import Machine, Order
from .models_finance import ZERO, BusinessProfile
from .models_store import (QZERO, Material, MaterialIssue, MaterialReceipt, ReceiptLine, Vendor, attach_stock, qfmt)
from .views_finance import PERIODS, _member, _range, _team

KIND_ORDER = [k for k, *_ in Material.KINDS]


def can_money(member):
    """Money (rates, values, costs) is for office roles; the colour master sees quantities only."""
    return any(member.has(f) for f in ("job_cost", "ledgers", "vendor_bills"))


def _safe_back(v):
    return v if v and v.startswith("/") and not v.startswith("//") else ""


def _materials():
    ms = attach_stock(Material.objects.filter(active=True))
    ms.sort(key=lambda m: (KIND_ORDER.index(m.kind), m.sort, m.name))
    return ms


def _jobs():
    return Order.objects.exclude(stage="delivered").select_related("customer").order_by("-created_at")[:300]


def _parse_lines(p, with_rate):
    """line_mat / line_qty / line_rate lists → [(material, qty, rate)], errors, raw rows to re-show."""
    mats = {m.pk: m for m in Material.objects.filter(pk__in=[to_int(x) for x in p.getlist("line_mat")])}
    lines, raw, errors = [], [], []
    rates = p.getlist("line_rate") if with_rate else []
    for i, (mid, q) in enumerate(zip(p.getlist("line_mat"), p.getlist("line_qty"))):
        m = mats.get(to_int(mid))
        if not m:
            continue
        qty, rate = to_qty(q), to_money(rates[i]) if i < len(rates) else ZERO
        raw.append({"id": m.pk, "qty": q, "rate": rates[i] if i < len(rates) else ""})
        if qty <= 0:
            errors.append(f"Enter how much {m.name} ({m.get_unit_display()}).")
            continue
        lines.append((m, qty, rate))
    if not lines and not errors:
        errors.append("Tap at least one material.")
    return lines, errors, raw


def _tile_data(materials, money):
    return [{"id": m.pk, "name": m.name, "urdu": m.urdu, "unit": m.get_unit_display(), "stock": qfmt(m.stock),
             "low": m.is_low, "icon": m.icon, "kind": m.kind, "kind_label": m.meta["label"], "rate": str(m.last_rate) if money and m.last_rate else ""}
            for m in materials]


# ==========================================================================
# Kiosk: receive material (GRN)
# ==========================================================================
@require("store_receive", kiosk=True)
def kiosk_receive(request):
    back = _safe_back(request.GET.get("back") or request.POST.get("back"))
    today = timezone.localdate()
    money = can_money(request.member)
    errors, raw = [], []
    if request.method == "POST":
        p = request.POST
        vendor = Vendor.objects.filter(pk=to_int(p.get("vendor")), active=True).first()
        new_name = p.get("new_vendor", "").strip()[:120]
        if not vendor and new_name:
            vendor = Vendor.objects.filter(name__iexact=new_name).first() or Vendor(name=new_name)
        if not vendor:
            errors.append("Pick the vendor (who delivered it).")
        lines, line_errors, raw = _parse_lines(p, with_rate=True)
        errors += line_errors
        if not errors:
            with transaction.atomic():
                if not vendor.pk:
                    vendor.save()
                grn = MaterialReceipt.objects.create(
                    vendor=vendor, date=min(to_date(p.get("date")) or today, today),
                    vendor_challan=p.get("vendor_challan", "").strip()[:60], notes=p.get("notes", "").strip()[:200],
                    slip_photo=request.FILES.get("slip_photo") or "",
                    received_by=_member(request), entered_by=request.member)
                for m, qty, rate in lines:
                    ReceiptLine.objects.create(receipt=grn, material=m, qty=qty, rate=rate)
                    if rate > 0:
                        Material.objects.filter(pk=m.pk).update(last_rate=rate)
                        m.recost_pending()
            q = {"print": 1, "saved": 1}
            if back:
                q["back"] = back
            return redirect(f"{reverse('grn_print', args=[grn.pk])}?{urlencode(q)}")
    mats = _materials()
    return render(request, "erp/store/kiosk_lines.html", {
        "kiosk": True, "mode": "receive", "back": back, "errors": errors, "post": request.POST, "raw": raw,
        "today": today, "team": _team(), "money": money,
        "vendors": Vendor.objects.filter(active=True), "tiles": _tile_data(mats, money),
        "a": {"label": "Receive Material", "urdu": "کچا مال وصول کریں", "icon": "stock"},
    })


# ==========================================================================
# Kiosk: issue material – to the floor, a machine, or a job (colour master)
# ==========================================================================
@require(("store_issue", "issue_material"), kiosk=True)
def kiosk_issue(request):
    m = request.member
    back = _safe_back(request.GET.get("back") or request.POST.get("back"))
    today = timezone.localdate()
    job_only = not m.has("store_issue")  # colour masters always issue against a job
    job = Order.objects.filter(pk=to_int(request.GET.get("job") or request.POST.get("order"))).select_related("customer").first()
    errors, raw = [], []
    if request.method == "POST":
        p = request.POST
        lines, errors, raw = _parse_lines(p, with_rate=False)
        if job_only and not job:
            errors.append("Pick the job this colour is for.")
        # stock check per material (same material twice on one slip counts together)
        want = defaultdict(lambda: QZERO)
        for mat, qty, _ in lines:
            want[mat.pk] += qty
        for mat in attach_stock(Material.objects.filter(pk__in=want)):
            if want[mat.pk] > mat.stock:
                errors.append(f"Only {qfmt(mat.stock)} {mat.get_unit_display()} of {mat.name} in the store. "
                              f"Receive the delivery first, or check the amount.")
        if not errors:
            machine = Machine.objects.filter(pk=to_int(p.get("machine"))).first()
            who, date = _member(request), min(to_date(p.get("date")) or today, today)
            with transaction.atomic():
                for mat, qty, _ in lines:
                    MaterialIssue.objects.create(material=mat, qty=qty, date=date, order=job, machine=machine,
                                                 member=who, entered_by=m, note=p.get("note", "").strip()[:200])
            what = ", ".join(f"{qfmt(q)} {mat.get_unit_display()} {mat.name}" for mat, q, _ in lines)
            msg = f"Issued {what}" + (f" to {job.job_no}" if job else "")
            if back:
                messages.success(request, msg)
                return redirect(back)
            q = {"msg": msg}
            if job:
                q["job"] = job.pk
            return redirect(f"{reverse('kiosk_done')}?{urlencode(q)}")
    mats = _materials()
    return render(request, "erp/store/kiosk_lines.html", {
        "kiosk": True, "mode": "issue", "back": back, "errors": errors, "post": request.POST, "raw": raw,
        "today": today, "team": _team(), "money": False, "job": job, "job_only": job_only,
        "jobs": _jobs(), "machines": Machine.objects.all(), "tiles": _tile_data(mats, False),
        "a": {"label": "Issue Colour / Material" if job_only or job else "Issue Material",
              "urdu": "رنگ / مال جاری کریں" if job_only or job else "مال جاری کریں", "icon": "design" if job else "package"},
    })


# ==========================================================================
# Office: store overview, stock card, receipts, issues, setup
# ==========================================================================
@require("store")
def store_home(request):
    money = can_money(request.member)
    kind = request.GET.get("kind", "")
    q = request.GET.get("q", "").strip()
    mats = attach_stock(Material.objects.filter(active=True))
    if kind:
        mats = [x for x in mats if x.kind == kind]
    if q:
        mats = [x for x in mats if q.lower() in x.name.lower() or q in x.urdu]
    mats.sort(key=lambda x: (not x.is_low, KIND_ORDER.index(x.kind), x.sort, x.name))
    for x in mats:  # bar: full at 3× the alert level
        x.bar = 100 if not x.min_stock else max(0, min(100, round(float(x.stock) * 100 / float(x.min_stock * 3))))
    month = timezone.localdate().replace(day=1)
    ctx = {
        "materials": mats, "money": money, "kind": kind, "q": q,
        "kinds": [Material.KIND_META[k] for k in KIND_ORDER if Material.objects.filter(kind=k, active=True).exists()],
        "low": [x for x in mats if x.is_low],
        "receipts": MaterialReceipt.objects.select_related("vendor").prefetch_related("lines__material")[:6],
        "issues": MaterialIssue.objects.select_related("material", "order", "member", "machine")[:8],
    }
    if money:
        ctx["stock_value"] = sum((x.stock_value for x in mats), ZERO)
        month_rec = ReceiptLine.objects.filter(receipt__date__gte=month)
        ctx["received_month"] = sum((l.amount for l in month_rec), ZERO)
        month_iss = MaterialIssue.objects.filter(date__gte=month).select_related("order", "order__customer")
        ctx["issued_month"] = sum((i.cost for i in month_iss), ZERO)
        by_job = defaultdict(lambda: ZERO)
        for i in month_iss:
            if i.order:
                by_job[i.order] += i.cost
        ctx["job_costs"] = sorted(by_job.items(), key=lambda kv: -kv[1])[:8]
    return render(request, "erp/store/home.html", ctx)


@require("store")
def material_card(request, pk):
    mat = get_object_or_404(Material, pk=pk)
    start, end, period = _range(request, default="all")
    events = [(l.receipt.date, 0, l.receipt.created_at, "in", l) for l in
              mat.receipt_lines.select_related("receipt", "receipt__vendor")]
    events += [(i.date, 1, i.created_at, "out", i) for i in mat.issues.select_related("order", "member", "machine")]
    events.sort(key=lambda e: (e[0], e[1], e[2]))
    bal = opening = mat.opening_qty
    rows = []
    for d, _, _, kind, obj in events:
        delta = obj.qty if kind == "in" else -obj.qty
        if start and d < start:
            bal += delta
            opening = bal
            continue
        if end and d > end:
            break
        bal += delta
        rows.append({"date": d, "kind": kind, "obj": obj, "in": obj.qty if kind == "in" else None,
                     "out": obj.qty if kind == "out" else None, "balance": bal})
    rows.reverse()
    return render(request, "erp/store/material.html", {
        "m": mat, "rows": rows, "opening": opening, "closing": bal, "money": can_money(request.member),
        "periods": PERIODS, "period": period, "start": start, "end": end, "avg": mat.avg_cost(),
        "total_in": sum((r["in"] for r in rows if r["in"]), QZERO),
        "total_out": sum((r["out"] for r in rows if r["out"]), QZERO),
    })


@require(("store", "vendor_bills"))
def receipt_list(request):
    start, end, period = _range(request)
    qs = MaterialReceipt.objects.select_related("vendor", "received_by").prefetch_related("lines__material", "lines__bill_lines__bill")
    if start:
        qs = qs.filter(date__gte=start)
    if end:
        qs = qs.filter(date__lte=end)
    vendor = Vendor.objects.filter(pk=to_int(request.GET.get("vendor"))).first()
    if vendor:
        qs = qs.filter(vendor=vendor)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(grn_no__icontains=q) | Q(vendor__name__icontains=q) | Q(vendor_challan__icontains=q)
                       | Q(lines__material__name__icontains=q)).distinct()
    receipts = list(qs)
    for r in receipts:
        r.billed_to = next((bl.bill for l in r.lines.all() for bl in l.bill_lines.all() if bl.bill.status == "open"), None)
    if request.GET.get("show") == "unbilled":
        receipts = [r for r in receipts if not r.billed_to]
    extra = "".join(f"&{k}={v}" for k, v in (("vendor", vendor.pk if vendor else ""), ("show", request.GET.get("show", ""))) if v)
    return render(request, "erp/store/receipts.html", {
        "receipts": receipts, "money": can_money(request.member), "periods": PERIODS, "period": period,
        "start": start, "end": end, "vendor": vendor, "q": q, "show": request.GET.get("show", ""), "extra": extra,
        "total": sum((r.total for r in receipts), ZERO),
    })


def _receipt(pk):
    return get_object_or_404(MaterialReceipt.objects.select_related("vendor", "received_by", "entered_by")
                             .prefetch_related("lines__material"), pk=pk)


@require(("store", "vendor_bills", "store_receive"))
def receipt_detail(request, pk):
    r = _receipt(pk)
    if request.method == "POST" and request.POST.get("action") == "delete":
        if not request.member.is_admin:
            return HttpResponseForbidden("Only an admin can delete a delivery.")
        if r.is_billed:
            messages.error(request, f"{r.grn_no} is on bill {r.bill.bill_no}. Void that bill first.")
            return redirect("grn_detail", pk=r.pk)
        mats = [l.material for l in r.lines.all()]
        issued = [m for m in attach_stock(mats) if m.stock - sum(l.qty for l in r.lines.all() if l.material_id == m.pk) < 0]
        if issued:
            messages.error(request, f"Can't delete: {issued[0].name} from this delivery has already been issued.")
            return redirect("grn_detail", pk=r.pk)
        messages.success(request, f"Delivery {r.grn_no} deleted.")
        r.delete()
        return redirect("grn_list")
    return render(request, "erp/store/receipt_detail.html", {"r": r, "bill": r.bill, "money": can_money(request.member)})


@require(("store", "vendor_bills", "store_receive"), kiosk=True)
def receipt_print(request, pk):
    r = _receipt(pk)
    return render(request, "erp/store/grn_print.html", {
        "r": r, "money": can_money(request.member), "auto_print": request.GET.get("print") == "1",
        "saved": request.GET.get("saved") == "1", "back": _safe_back(request.GET.get("back")),
        "profile": BusinessProfile.get(),
    })


@require("store")
def issue_list(request):
    start, end, period = _range(request)
    qs = MaterialIssue.objects.select_related("material", "order", "order__customer", "member", "machine")
    if start:
        qs = qs.filter(date__gte=start)
    if end:
        qs = qs.filter(date__lte=end)
    mat = Material.objects.filter(pk=to_int(request.GET.get("material"))).first()
    if mat:
        qs = qs.filter(material=mat)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(issue_no__icontains=q) | Q(material__name__icontains=q) | Q(order__job_no__icontains=q)
                       | Q(order__design_name__icontains=q) | Q(note__icontains=q))
    issues = list(qs)
    extra = f"&material={mat.pk}" if mat else ""
    return render(request, "erp/store/issues.html", {
        "issues": issues, "money": can_money(request.member), "periods": PERIODS, "period": period,
        "start": start, "end": end, "material": mat, "q": q, "extra": extra,
        "total_cost": sum((i.cost for i in issues), ZERO),
    })


@require(admin=True)
@require_POST
def issue_delete(request, pk):
    i = get_object_or_404(MaterialIssue, pk=pk)
    messages.success(request, f"Issue {i.issue_no} ({qfmt(i.qty)} {i.material.get_unit_display()} {i.material.name}) deleted.")
    i.delete()
    return redirect(_safe_back(request.POST.get("back")) or "issue_list")


def _can_setup(m):
    return m.has("store_receive") or m.has("vendor_bills")


@require("store")
def store_setup(request):
    mats = attach_stock(Material.objects.all())
    mats.sort(key=lambda x: (not x.active, KIND_ORDER.index(x.kind), x.sort, x.name))
    edit = Material.objects.filter(pk=to_int(request.GET.get("edit"))).first()
    return render(request, "erp/store/setup.html", {
        "materials": mats, "edit": edit, "kinds": Material.KINDS, "units": Material.UNITS,
        "can_edit": _can_setup(request.member), "money": can_money(request.member),
    })


@require("store")
@require_POST
def material_save(request):
    if not _can_setup(request.member):
        return HttpResponseForbidden("Not allowed")
    p = request.POST
    m = Material.objects.filter(pk=to_int(p.get("pk"))).first() or Material()
    name = p.get("name", "").strip()[:100]
    if not name:
        messages.error(request, "Give the material a name.")
        return redirect("store_setup")
    if Material.objects.filter(name__iexact=name).exclude(pk=m.pk).exists():
        messages.error(request, f"{name} is already in the list.")
        return redirect("store_setup")
    m.name, m.urdu = name, p.get("urdu", "").strip()[:100]
    m.kind = p.get("kind") if p.get("kind") in Material.KIND_META else "other"
    m.unit = p.get("unit") if p.get("unit") in dict(Material.UNITS) else "kg"
    m.opening_qty, m.min_stock = to_qty(p.get("opening_qty")), to_qty(p.get("min_stock"))
    if can_money(request.member):
        m.opening_rate = to_money(p.get("opening_rate"))
        if not m.last_rate:
            m.last_rate = m.opening_rate
    m.sort = to_int(p.get("sort"))
    m.active = p.get("active", "1") == "1"
    m.save()
    m.recost_pending()
    messages.success(request, f"{m.name} saved.")
    return redirect("store_setup")


@require("store")
@require_POST
def material_toggle(request, pk):
    if not _can_setup(request.member):
        return HttpResponseForbidden("Not allowed")
    m = get_object_or_404(Material, pk=pk)
    m.active = not m.active
    m.save(update_fields=["active"])
    messages.success(request, f"{m.name} {'shown again' if m.active else 'hidden'}.")
    return redirect("store_setup")
