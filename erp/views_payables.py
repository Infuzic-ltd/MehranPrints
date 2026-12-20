"""Payables: vendors, vendor bills made from deliveries (GRNs), part payments and payment vouchers."""
from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .access import require
from .helpers import to_date, to_int, to_money, to_qty, to_signed_money
from .models_finance import ZERO, BusinessProfile, MoneyAccount
from .models_store import (Material, MaterialReceipt, ReceiptLine, Vendor, VendorBill, VendorBillLine, VendorPayment,
                           vendor_balance, vendor_ledger)
from .views_finance import PERIODS, _member, _range, _team, _wa

COLORS = ["#ff8c3a", "#2f8cff", "#3fcf6e", "#a46bff", "#ff5d9e", "#22c7e8", "#ffb84d", "#ff5d6c"]


def _bills():
    return VendorBill.objects.select_related("vendor").prefetch_related("lines", "payments")


def _safe_back(v):
    return v if v and v.startswith("/") and not v.startswith("//") else ""


# ==========================================================================
# Vendors
# ==========================================================================
@require(("vendor_bills", "vendor_payments"))
def vendor_list(request):
    q = request.GET.get("q", "").strip()
    vendors = Vendor.objects.all()
    if q:
        vendors = vendors.filter(Q(name__icontains=q) | Q(city__icontains=q) | Q(contact_person__icontains=q))
    show_all = request.GET.get("show") == "all"
    if not show_all:
        vendors = vendors.filter(active=True)
    vendors = list(vendors)
    open_bills = list(_bills().filter(status="open"))
    for v in vendors:
        v.balance = vendor_balance(v)
        mine = [b for b in open_bills if b.vendor_id == v.pk and b.balance > 0]
        v.open_count = len(mine)
        v.overdue = sum((b.balance for b in mine if b.is_overdue), ZERO)
    vendors.sort(key=lambda v: (-v.balance, v.name))
    return render(request, "erp/payables/vendors.html", {
        "vendors": vendors, "q": q, "show_all": show_all,
        "total": sum((v.balance for v in vendors if v.balance > 0), ZERO),
        "overdue": sum((v.overdue for v in vendors), ZERO),
    })


@require("vendor_bills")
def vendor_edit(request, pk=None):
    v = get_object_or_404(Vendor, pk=pk) if pk else Vendor(color=COLORS[Vendor.objects.count() % len(COLORS)])
    errors = []
    if request.method == "POST":
        p = request.POST
        v.name = p.get("name", "").strip()[:120]
        for f in ("contact_person", "phone", "whatsapp", "city", "address", "ntn", "notes"):
            setattr(v, f, p.get(f, "").strip()[:200])
        v.whatsapp = "".join(ch for ch in v.whatsapp if ch.isdigit())[:20]
        v.opening_balance = to_signed_money(p.get("opening_balance"))
        v.payment_days = to_int(p.get("payment_days"), 30)
        v.color = p.get("color") if p.get("color") in COLORS else v.color
        v.active = p.get("active") == "1"
        if not v.name:
            errors.append("Vendor name is required.")
        elif Vendor.objects.filter(name__iexact=v.name).exclude(pk=v.pk).exists():
            errors.append(f"A vendor called {v.name} already exists.")
        if not errors:
            v.save()
            messages.success(request, f"{v.name} saved.")
            return redirect(_safe_back(p.get("back")) or reverse("vendor_ledger", args=[v.pk]))
    return render(request, "erp/payables/vendor_form.html", {"v": v, "errors": errors, "colors": COLORS,
                                                             "back": _safe_back(request.GET.get("back") or request.POST.get("back"))})


@require(("vendor_bills", "vendor_payments"))
def vendor_ledger_view(request, pk):
    v = get_object_or_404(Vendor, pk=pk)
    start, end, period = _range(request, default="all")
    opening, rows, closing = vendor_ledger(v, start, end)
    rows = list(reversed(rows))
    open_bills = [b for b in _bills().filter(vendor=v, status="open") if b.balance > 0]
    text = (f"Assalam-o-Alaikum {v.contact_person or v.name}, as per our records our balance with you is "
            f"Rs {vendor_balance(v):,.0f}. Please share your statement so we can match. – Mehran Prints accounts")
    return render(request, "erp/payables/vendor_ledger.html", {
        "v": v, "rows": rows, "opening": opening, "closing": closing, "balance": vendor_balance(v),
        "open_bills": open_bills, "periods": PERIODS, "period": period, "start": start, "end": end,
        "billed": sum((r["credit"] for r in rows), ZERO), "paid": sum((r["debit"] for r in rows), ZERO),
        "unbilled": _unbilled_receipts(v), "wa": _wa(v.whatsapp, text),
    })


@require(("vendor_bills", "vendor_payments"))
def vendor_statement(request, pk):
    v = get_object_or_404(Vendor, pk=pk)
    start, end, period = _range(request, default="all")
    opening, rows, closing = vendor_ledger(v, start, end)
    return render(request, "erp/payables/vendor_statement.html", {
        "v": v, "rows": rows, "opening": opening, "closing": closing, "start": start, "end": end,
        "profile": BusinessProfile.get(), "today": timezone.localdate(),
        "billed": sum((r["credit"] for r in rows), ZERO), "paid": sum((r["debit"] for r in rows), ZERO),
    })


# ==========================================================================
# Bills
# ==========================================================================
STATE_TABS = [("all", "All"), ("unpaid", "Unpaid"), ("partial", "Part paid"), ("overdue", "Overdue"), ("paid", "Paid"),
              ("void", "Void")]


@require(("vendor_bills", "vendor_payments"))
def bill_list(request):
    bills = _bills()
    q = request.GET.get("q", "").strip()
    if q:
        bills = bills.filter(Q(bill_no__icontains=q) | Q(vendor__name__icontains=q) | Q(vendor_bill_no__icontains=q)
                             | Q(lines__description__icontains=q)).distinct()
    vendor = Vendor.objects.filter(pk=to_int(request.GET.get("vendor"))).first()
    if vendor:
        bills = bills.filter(vendor=vendor)
    bills = list(bills)
    counts = {k: 0 for k, _ in STATE_TABS}
    for b in bills:
        counts[b.state] += 1
    counts["all"] = len(bills)
    state = request.GET.get("state", "all")
    shown = bills if state == "all" else [b for b in bills if b.state == state]
    live = [b for b in shown if b.status == "open"]
    return render(request, "erp/payables/bills.html", {
        "bills": shown, "tabs": [(k, l, counts[k]) for k, l in STATE_TABS], "state": state, "q": q, "vendor": vendor,
        "sum_total": sum((b.total for b in live), ZERO), "sum_paid": sum((b.paid for b in live), ZERO),
        "sum_balance": sum((b.balance for b in live), ZERO),
    })


def _unbilled_receipts(vendor, bill=None):
    """Deliveries from this vendor not on any open bill (plus the ones already on `bill` when editing)."""
    rs = (MaterialReceipt.objects.filter(vendor=vendor).prefetch_related("lines__material", "lines__bill_lines__bill")
          .order_by("date", "pk"))
    out = []
    for r in rs:
        on = {bl.bill_id for l in r.lines.all() for bl in l.bill_lines.all() if bl.bill.status == "open"}
        if not on or (bill and bill.pk in on):
            r.checked = bool(bill and bill.pk in on)
            out.append(r)
    return out


def _save_bill(request, bill, vendor):
    p = request.POST
    errors, lines = [], []
    rates = {}
    chosen = {to_int(x) for x in p.getlist("grn")}
    for r in _unbilled_receipts(vendor, bill if bill.pk else None):
        if r.pk not in chosen:
            continue
        for l in r.lines.all():
            rate = to_money(p.get(f"rate-{l.pk}"))
            if rate <= 0:
                errors.append(f"{r.grn_no}: enter the rate for {l.material.name}.")
            rates[l.pk] = rate
            lines.append(VendorBillLine(receipt_line=l, material=l.material, description=l.material.name,
                                        unit=l.material.get_unit_display(), qty=l.qty, rate=rate,
                                        sort=len(lines)))
    for i in p.getlist("extra"):
        desc = p.get(f"extra-{i}-desc", "").strip()[:200]
        qty, rate = to_qty(p.get(f"extra-{i}-qty") or "1"), to_money(p.get(f"extra-{i}-rate"))
        if not desc and not rate:
            continue
        if not desc:
            errors.append("Every extra line needs a description.")
        elif rate <= 0 or qty <= 0:
            errors.append(f"{desc}: enter quantity and rate.")
        lines.append(VendorBillLine(description=desc or "Charge", unit=p.get(f"extra-{i}-unit", "")[:10],
                                    qty=qty or 1, rate=rate, sort=len(lines)))
    if not lines:
        errors.append("Tick at least one delivery or add a line.")
    bill.vendor = vendor
    bill.vendor_bill_no = p.get("vendor_bill_no", "").strip()[:60]
    bill.date = min(to_date(p.get("date")) or timezone.localdate(), timezone.localdate())
    bill.due_date = to_date(p.get("due_date")) or bill.date + timedelta(days=vendor.payment_days)
    bill.discount, bill.tax_rate = to_money(p.get("discount")), to_money(p.get("tax_rate"))
    bill.notes = p.get("notes", "").strip()[:200]
    subtotal = sum((l.amount for l in lines), ZERO)
    if bill.discount > subtotal:
        errors.append("Discount can't be more than the bill amount.")
    if errors:
        return errors, lines
    with transaction.atomic():
        if not bill.pk:
            bill.entered_by = request.member
        if request.FILES.get("photo"):
            bill.photo = request.FILES["photo"]
        bill.save()
        bill.lines.all().delete()
        for l in lines:
            l.bill = bill
            l.save()
        # the bill's rates price the delivery → stock value and job costs use them
        touched = set()
        for pk, rate in rates.items():
            ReceiptLine.objects.filter(pk=pk).update(rate=rate)
        for l in lines:
            if l.material_id and l.receipt_line_id:
                Material.objects.filter(pk=l.material_id).update(last_rate=l.rate)
                touched.add(l.material_id)
        for m in Material.objects.filter(pk__in=touched):
            m.recost_pending()
    return [], lines


def _bill_form(request, bill, vendor, errors=None, lines=None):
    receipts = _unbilled_receipts(vendor, bill if bill.pk else None)
    posted = request.method == "POST"
    chosen = {to_int(x) for x in request.POST.getlist("grn")} if posted else None
    for r in receipts:
        if chosen is not None:
            r.checked = r.pk in chosen
        for l in r.lines.all():
            l.form_rate = request.POST.get(f"rate-{l.pk}") if posted else (l.rate if l.rate else (l.material.last_rate or ""))
    extras = [l for l in (lines if lines is not None else (bill.lines.all() if bill.pk else [])) if not l.receipt_line_id]
    return render(request, "erp/payables/bill_form.html", {
        "bill": bill, "vendor": vendor, "receipts": receipts, "extras": extras, "errors": errors or [],
        "today": timezone.localdate(), "post": request.POST if posted else {},
        "due_default": (bill.date if bill.pk else timezone.localdate()) + timedelta(days=vendor.payment_days),
        "quick_extras": ["Transport / loading", "Repair / labour", "Cutting / making charges", "Other charge"],
    })


@require("vendor_bills")
def bill_new(request):
    vendor = Vendor.objects.filter(pk=to_int(request.GET.get("vendor") or request.POST.get("vendor_id"))).first()
    if not vendor:
        vendors = list(Vendor.objects.filter(active=True))
        pending = {}
        for r in MaterialReceipt.objects.prefetch_related("lines__bill_lines__bill"):
            if not any(bl.bill.status == "open" for l in r.lines.all() for bl in l.bill_lines.all()):
                pending[r.vendor_id] = pending.get(r.vendor_id, 0) + 1
        for v in vendors:
            v.pending = pending.get(v.pk, 0)
        vendors.sort(key=lambda v: (-v.pending, v.name))
        return render(request, "erp/payables/bill_form.html", {"vendor": None, "vendors": vendors})
    bill = VendorBill(vendor=vendor)
    if request.method == "POST":
        errors, lines = _save_bill(request, bill, vendor)
        if not errors:
            messages.success(request, f"Bill {bill.bill_no} saved · {bill.total:,.2f}")
            return redirect("bill_detail", pk=bill.pk)
        return _bill_form(request, bill, vendor, errors, lines)
    return _bill_form(request, bill, vendor)


@require("vendor_bills")
def bill_edit(request, pk):
    bill = get_object_or_404(_bills(), pk=pk)
    if bill.status == "void" or bill.payments.exists():
        messages.error(request, "A bill that is void or already has payments can't be edited.")
        return redirect("bill_detail", pk=bill.pk)
    if request.method == "POST":
        errors, lines = _save_bill(request, bill, bill.vendor)
        if not errors:
            messages.success(request, f"Bill {bill.bill_no} updated.")
            return redirect("bill_detail", pk=bill.pk)
        return _bill_form(request, bill, bill.vendor, errors, lines)
    return _bill_form(request, bill, bill.vendor)


@require(("vendor_bills", "vendor_payments"))
def bill_detail(request, pk):
    bill = get_object_or_404(_bills(), pk=pk)
    if request.method == "POST" and request.member.has("vendor_bills"):
        if request.POST.get("action") == "void":
            if bill.payments.exists():
                messages.error(request, "This bill has payments. It can't be voided.")
            else:
                bill.status, bill.void_reason = "void", request.POST.get("reason", "").strip()[:200]
                bill.save()
                messages.success(request, f"Bill {bill.bill_no} voided. Its deliveries can be billed again.")
        return redirect("bill_detail", pk=bill.pk)
    lines = list(bill.lines.select_related("receipt_line__receipt", "material"))
    return render(request, "erp/payables/bill_detail.html", {
        "bill": bill, "lines": lines, "payments": bill.payments.select_related("account", "member"),
        "grns": sorted({l.receipt_line.receipt for l in lines if l.receipt_line_id}, key=lambda r: r.date),
        "can_edit": bill.status == "open" and not bill.payments.exists(),
    })


# ==========================================================================
# Paying vendors (full, part, or advance)
# ==========================================================================
def _accounts_with_balance():
    accs = list(MoneyAccount.objects.filter(active=True))
    for a in accs:
        a.available = a.current_balance
    return accs


@require("vendor_payments")
def vendor_payment_new(request):
    p = request.POST if request.method == "POST" else request.GET
    bill = VendorBill.objects.filter(pk=to_int(p.get("bill")), status="open").select_related("vendor").first()
    vendor = bill.vendor if bill else Vendor.objects.filter(pk=to_int(p.get("vendor"))).first()
    back = _safe_back(p.get("back"))
    if not vendor:
        vendors = list(Vendor.objects.filter(active=True))
        for v in vendors:
            v.balance = vendor_balance(v)
        vendors.sort(key=lambda v: (-v.balance, v.name))
        return render(request, "erp/payables/payment_form.html", {"vendor": None, "vendors": vendors})
    errors = []
    open_bills = sorted([b for b in _bills().filter(vendor=vendor, status="open") if b.balance > 0],
                        key=lambda b: (b.due_date or b.date, b.pk))
    if request.method == "POST":
        if not bill and request.POST.get("bill"):
            errors.append("That bill is no longer open.")
        amount = to_money(request.POST.get("amount"))
        account = MoneyAccount.objects.filter(pk=to_int(request.POST.get("account")), active=True).first()
        if amount <= 0:
            errors.append("Enter the amount paid.")
        if not account:
            errors.append("Choose which account the money came from.")
        if bill and amount > bill.balance:
            errors.append(f"That is more than the balance on {bill.bill_no} ({bill.balance:,.2f}). "
                          f"Pay the balance, or record the extra as an advance.")
        method = request.POST.get("method") if request.POST.get("method") in dict(VendorPayment.METHODS) else "bank"
        if not errors:
            pay = VendorPayment.objects.create(
                vendor=vendor, bill=bill, amount=amount, account=account, method=method,
                date=min(to_date(request.POST.get("date")) or timezone.localdate(), timezone.localdate()),
                reference=request.POST.get("reference", "").strip()[:80], notes=request.POST.get("notes", "").strip()[:200],
                member=_member(request), entered_by=request.member)
            q = {"saved": 1}
            if back:
                q["back"] = back
            return redirect(f"{reverse('vendor_voucher', args=[pay.pk])}?{urlencode(q)}")
    return render(request, "erp/payables/payment_form.html", {
        "vendor": vendor, "bill": bill, "open_bills": open_bills, "accounts": _accounts_with_balance(),
        "methods": VendorPayment.METHODS, "team": _team(), "today": timezone.localdate(), "errors": errors,
        "post": request.POST if request.method == "POST" else {}, "back": back, "balance": vendor_balance(vendor),
    })


@require(("vendor_payments", "vendor_bills", "ledgers"))
def vendor_voucher(request, pk):
    pay = get_object_or_404(VendorPayment.objects.select_related("vendor", "bill", "account", "member", "entered_by"), pk=pk)
    _, rows, after = vendor_ledger(pay.vendor)
    after = next((r["balance"] for r in rows if r["kind"] == "payment" and r["obj"].pk == pay.pk), after)
    bill_after = None
    if pay.bill:
        key = (pay.date, pay.created_at, pay.pk)
        bill_after = pay.bill.total - sum((x.amount for x in pay.bill.payments.all() if (x.date, x.created_at, x.pk) <= key), ZERO)
    return render(request, "erp/payables/voucher_print.html", {
        "pay": pay, "profile": BusinessProfile.get(), "saved": request.GET.get("saved") == "1",
        "back": _safe_back(request.GET.get("back")), "after": after, "bill_after": bill_after,
    })


@require(admin=True)
@require_POST
def vendor_payment_delete(request, pk):
    pay = get_object_or_404(VendorPayment, pk=pk)
    messages.success(request, f"Payment {pay.payment_no} (Rs {pay.amount:,.2f}) deleted.")
    back = reverse("bill_detail", args=[pay.bill_id]) if pay.bill_id else reverse("vendor_ledger", args=[pay.vendor_id])
    pay.delete()
    return redirect(back)
