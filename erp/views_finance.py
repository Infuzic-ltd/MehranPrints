"""Accounts & billing: invoices, partial payments, customer ledgers, daily expenses,
cash / bank ledger (general ledger) and the admin's bank & billing setup."""
from datetime import timedelta
from decimal import Decimal
from urllib.parse import quote, urlencode

from django.contrib import messages
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .access import require
from .helpers import AVATAR_COLORS, to_date, to_int, to_money, to_signed_money
from .models import Customer, Order, TeamMember
from .models_store import VendorBill, VendorPayment, payables_total
from .models_finance import (ZERO, BusinessProfile, Expense, ExpenseCategory, Invoice, InvoiceLine, MoneyAccount,
                             Payment, Transfer, customer_balance, customer_ledger)

BILLED_STAGES = ("delivered", "ready")


def _team():
    return TeamMember.objects.filter(user__is_active=True).select_related("user")


def _accounts():
    return MoneyAccount.objects.filter(active=True)


def _member(request, field="done_by"):
    """Who did it: the dropdown value, falling back to whoever is signed in."""
    return TeamMember.objects.filter(pk=to_int(request.POST.get(field))).first() or request.member


def _invoices():
    return Invoice.objects.select_related("customer").prefetch_related("lines", "payments")


def _range(request, default="month"):
    """?period=today|week|month|last_month|all or ?start=&end= → (start, end, period)."""
    today = timezone.localdate()
    period = request.GET.get("period") or ("custom" if request.GET.get("start") else default)
    if period == "today":
        return today, today, period
    if period == "week":
        return today - timedelta(days=today.weekday()), today, period
    if period == "month":
        return today.replace(day=1), today, period
    if period == "last_month":
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end, period
    if period == "custom":
        return to_date(request.GET.get("start")), to_date(request.GET.get("end")), period
    return None, None, "all"


PERIODS = [("today", "Today"), ("week", "This week"), ("month", "This month"), ("last_month", "Last month"),
           ("all", "All time")]


def _wa(number, text):
    return f"https://wa.me/{number}?text={quote(text)}" if number else ""


# ==========================================================================
# Overview
# ==========================================================================
@require("ledgers")
def accounts_home(request):
    today = timezone.localdate()
    month = today.replace(day=1)
    accounts = list(_accounts())
    invoices = list(_invoices().filter(status="issued"))
    open_inv = [i for i in invoices if i.balance > 0]
    overdue = sorted([i for i in open_inv if i.is_overdue], key=lambda i: i.due_date)
    # customer balances in one pass
    billed, paid = {}, {}
    for i in invoices:
        billed[i.customer_id] = billed.get(i.customer_id, ZERO) + i.total
    for row in Payment.objects.values("customer").annotate(s=Sum("amount")):
        paid[row["customer"]] = row["s"]
    debtors = []
    for c in Customer.objects.all():
        bal = c.opening_balance + billed.get(c.pk, ZERO) - paid.get(c.pk, ZERO)
        if bal:
            debtors.append((c, bal))
    debtors.sort(key=lambda x: -x[1])
    exp_month = Expense.objects.filter(date__gte=month)
    by_cat = list(exp_month.values("category__name", "category__icon", "category__color")
                  .annotate(s=Sum("amount")).order_by("-s"))
    top = by_cat[0]["s"] if by_cat else 1
    # money in vs out, last 14 days
    days = [today - timedelta(days=n) for n in range(13, -1, -1)]
    pin = {r["date"]: r["s"] for r in Payment.objects.filter(date__gte=days[0]).values("date").annotate(s=Sum("amount"))}
    pout = {r["date"]: r["s"] for r in Expense.objects.filter(date__gte=days[0]).values("date").annotate(s=Sum("amount"))}
    for r in VendorPayment.objects.filter(date__gte=days[0]).values("date").annotate(s=Sum("amount")):
        pout[r["date"]] = pout.get(r["date"], ZERO) + r["s"]
    # what we owe vendors
    open_bills = [b for b in VendorBill.objects.filter(status="open").select_related("vendor") if b.balance > 0]
    bills_due = sorted(open_bills, key=lambda b: b.due_date or today)[:6]
    vend_month = VendorPayment.objects.filter(date__gte=month).aggregate(s=Sum("amount"))["s"] or ZERO
    flow = [{"d": d, "in": pin.get(d, ZERO), "out": pout.get(d, ZERO)} for d in days]
    peak = max([max(f["in"], f["out"]) for f in flow] + [Decimal(1)])
    return render(request, "erp/accounts/home.html", {
        "accounts": accounts,
        "all_total": sum((a.current_balance for a in accounts), ZERO),
        "cash_total": sum((a.current_balance for a in accounts if a.kind == "cash"), ZERO),
        "bank_total": sum((a.current_balance for a in accounts if a.kind != "cash"), ZERO),
        "receivable": sum((b for _, b in debtors if b > 0), ZERO),
        "overdue_total": sum((i.balance for i in overdue), ZERO),
        "overdue": overdue[:8], "open_count": len(open_inv),
        "debtors": [d for d in debtors if d[1] > 0][:7],
        "month_in": Payment.objects.filter(date__gte=month).aggregate(s=Sum("amount"))["s"] or ZERO,
        "month_out": (exp_month.aggregate(s=Sum("amount"))["s"] or ZERO) + vend_month, "vend_month": vend_month,
        "today_out": (Expense.objects.filter(date=today).aggregate(s=Sum("amount"))["s"] or ZERO)
                     + (VendorPayment.objects.filter(date=today).aggregate(s=Sum("amount"))["s"] or ZERO),
        "payable": payables_total(), "bills_due": bills_due,
        "bills_overdue": len([b for b in open_bills if b.is_overdue]),
        "by_cat": [dict(c, pct=round(c["s"] * 100 / top)) for c in by_cat],
        "flow": [dict(f, hin=round(f["in"] * 100 / peak), hout=round(f["out"] * 100 / peak)) for f in flow],
        "recent_payments": Payment.objects.select_related("customer", "invoice", "account")[:6],
        "recent_vpay": VendorPayment.objects.select_related("vendor", "bill", "account").order_by("-date", "-pk")[:6],
        "today_expenses": Expense.objects.filter(date=today).select_related("category", "account", "member")[:8],
    })


# ==========================================================================
# Invoices
# ==========================================================================
STATE_TABS = [("all", "All"), ("unpaid", "Unpaid"), ("partial", "Part paid"), ("overdue", "Overdue"),
              ("paid", "Paid"), ("draft", "Drafts"), ("void", "Void")]


@require(("invoices", "ledgers", "payments"))
def invoice_list(request):
    q = request.GET.get("q", "").strip()
    state = request.GET.get("state", "all")
    qs = _invoices()
    if q:
        qs = qs.filter(Q(invoice_no__icontains=q) | Q(customer__name__icontains=q) | Q(po_ref__icontains=q)
                       | Q(lines__order__job_no__icontains=q) | Q(lines__description__icontains=q)).distinct()
    cust = Customer.objects.filter(pk=to_int(request.GET.get("customer"))).first()
    if cust:
        qs = qs.filter(customer=cust)
    every = list(qs)
    counts = {k: 0 for k, _ in STATE_TABS}
    for i in every:
        counts[i.state] += 1
    counts["all"] = len(every)
    rows = every if state == "all" else [i for i in every if i.state == state]
    live = [i for i in rows if i.status == "issued"]
    return render(request, "erp/accounts/invoices.html", {
        "invoices": rows, "q": q, "state": state, "tabs": [(k, l, counts[k]) for k, l in STATE_TABS],
        "customer": cust, "customers": Customer.objects.all(),
        "sum_total": sum((i.total for i in live), ZERO), "sum_paid": sum((i.paid for i in live), ZERO),
        "sum_balance": sum((i.balance for i in live), ZERO),
    })


def _billable_jobs(customer, invoice=None):
    """Jobs of this customer with pieces not yet billed (delivered pieces first, else ordered)."""
    rows = []
    lines_of_this = {l.order_id: l for l in invoice.lines.all() if l.order_id} if invoice else {}
    orders = (Order.objects.filter(customer=customer).select_related("product_type", "technique", "enquiry_item")
              .prefetch_related("deliveries", "invoice_lines__invoice").order_by("-created_at"))
    for o in orders:
        billed = sum(l.qty for l in o.invoice_lines.all()
                     if l.invoice.status != "void" and (invoice is None or l.invoice_id != invoice.pk))
        delivered = o.delivered_qty
        basis = delivered or o.quantity
        remaining = max(basis - billed, 0)
        mine = lines_of_this.get(o.pk)
        if remaining <= 0 and not mine:
            continue
        rate = mine.rate if mine else _suggest_rate(o)
        rows.append({"o": o, "billed": billed, "delivered": delivered, "remaining": remaining,
                     "qty": mine.qty if mine else remaining, "rate": rate,
                     "checked": bool(mine) or (invoice is None and o.stage in BILLED_STAGES and delivered > billed),
                     "rate_from": "this invoice" if mine else ("quotation" if o.enquiry_item_id and o.enquiry_item.unit_price
                                                               else ("last invoice" if rate else ""))})
    return rows


def _suggest_rate(o):
    if o.enquiry_item_id and o.enquiry_item.unit_price:
        return o.enquiry_item.unit_price
    last = (InvoiceLine.objects.filter(order__customer=o.customer_id, order__product_type=o.product_type_id,
                                       order__technique=o.technique_id, invoice__status="issued")
            .order_by("-invoice__date", "-pk").first())
    return last.rate if last else None


def _line_text(o):
    detail = [f"Job {o.job_no}"]
    if o.style_ref:
        detail.append(f"PO {o.style_ref}")
    detail.append(o.print_position)
    if o.color_names:
        detail.append(o.color_names)
    return f"{o.design_name} – {o.product_type.name} · {o.technique.name}", " · ".join(detail)


def _save_invoice(request, inv, customer):
    """Read the invoice form into inv (+ lines). Returns list of error strings."""
    p = request.POST
    errors, lines = [], []
    jobs = {o.pk: o for o in Order.objects.filter(customer=customer, pk__in=[to_int(x) for x in p.getlist("job")])
            .select_related("product_type", "technique")}
    for n, (pk, o) in enumerate(jobs.items()):
        qty, rate = to_int(p.get(f"qty-{pk}")), to_money(p.get(f"rate-{pk}"))
        if qty <= 0:
            errors.append(f"{o.job_no}: enter the pieces to bill.")
            continue
        desc, detail = _line_text(o)
        lines.append(InvoiceLine(order=o, description=desc, detail=detail, qty=qty, rate=rate, sort=n))
    for i in p.getlist("extra"):
        desc = p.get(f"extra-{i}-desc", "").strip()[:200]
        qty, rate = to_int(p.get(f"extra-{i}-qty"), 1), to_money(p.get(f"extra-{i}-rate"))
        if desc and qty and rate:
            lines.append(InvoiceLine(description=desc, qty=qty, rate=rate, sort=100 + to_int(i)))
        elif desc or rate:
            errors.append(f"Extra charge “{desc or '…'}”: fill in description and rate.")
    if not lines:
        errors.append("Tick at least one job or add a charge.")
    issuing = p.get("action") == "issue"
    if issuing and any(l.rate <= 0 for l in lines):
        errors.append("Every line needs a rate before the invoice can be issued (or save as draft).")
    inv.customer = customer
    inv.date = to_date(p.get("date")) or timezone.localdate()
    profile = BusinessProfile.get()
    inv.due_date = to_date(p.get("due_date")) or inv.date + timedelta(days=profile.payment_days)
    inv.po_ref = p.get("po_ref", "").strip()[:80]
    inv.discount = to_money(p.get("discount"))
    inv.tax_rate = min(to_money(p.get("tax_rate")), Decimal("100"))
    inv.notes = p.get("notes", "").strip()
    inv.terms = p.get("terms", "").strip()
    inv.bank_account = MoneyAccount.objects.filter(pk=to_int(p.get("bank_account")), show_on_invoice=True).first()
    if inv.discount > sum((l.amount for l in lines), ZERO):
        errors.append("Discount is bigger than the invoice amount.")
    if errors:
        return errors
    with transaction.atomic():
        if issuing and inv.status != "issued":
            inv.issue()
        inv.save()
        inv.lines.all().delete()
        for l in lines:
            l.invoice = inv
        InvoiceLine.objects.bulk_create(lines)
    return []


def _invoice_form(request, inv, customer, errors=None):
    profile = BusinessProfile.get()
    banks = MoneyAccount.objects.filter(active=True, show_on_invoice=True)
    extras = [l for l in inv.lines.all() if not l.order_id] if inv.pk else []
    return render(request, "erp/accounts/invoice_form.html", {
        "inv": inv, "customer": customer, "customers": Customer.objects.all(), "errors": errors or [],
        "jobs": _billable_jobs(customer, inv if inv.pk else None) if customer else [],
        "extras": extras, "banks": banks, "profile": profile,
        "default_bank": inv.bank_account if inv.pk else banks.first(),
        "today": timezone.localdate(), "due_default": timezone.localdate() + timedelta(days=profile.payment_days),
        "preselect": to_int(request.GET.get("order")),
        "balance": customer_balance(customer) if customer else None,
    })


@require("invoices")
def invoice_new(request):
    customer = Customer.objects.filter(pk=to_int(request.GET.get("customer") or request.POST.get("customer_id"))).first()
    profile = BusinessProfile.get()
    inv = Invoice(created_by=request.member, tax_rate=profile.default_tax_rate, terms=profile.invoice_terms)
    if request.method == "POST" and customer:
        errors = _save_invoice(request, inv, customer)
        if not errors:
            return _after_save(request, inv)
        return _invoice_form(request, inv, customer, errors)
    return _invoice_form(request, inv, customer)


@require("invoices")
def invoice_edit(request, pk):
    inv = get_object_or_404(_invoices(), pk=pk)
    if inv.status == "void" or inv.payments.exists():
        messages.warning(request, "This invoice has payments or is void, so it can't be changed.")
        return redirect("invoice_detail", pk=pk)
    if request.method == "POST":
        errors = _save_invoice(request, inv, inv.customer)
        if not errors:
            return _after_save(request, inv)
        return _invoice_form(request, inv, inv.customer, errors)
    return _invoice_form(request, inv, inv.customer)


def _after_save(request, inv):
    if inv.status == "issued":
        messages.success(request, f"Invoice {inv.invoice_no} issued · {inv.customer} · Rs {inv.total:,.2f}")
        return redirect(f"{reverse('invoice_print', args=[inv.pk])}?print=1&saved=1")
    messages.success(request, "Draft saved. Issue it when the prices are final.")
    return redirect("invoice_detail", pk=inv.pk)


@require(("invoices", "ledgers", "payments"))
def invoice_detail(request, pk):
    inv = get_object_or_404(_invoices(), pk=pk)
    if request.method == "POST":
        if not request.member.has("invoices"):
            return redirect("invoice_detail", pk=pk)
        action = request.POST.get("action")
        if action == "issue" and inv.status == "draft":
            if not inv.lines.exists() or any(l.rate <= 0 for l in inv.lines.all()):
                messages.error(request, "Add a rate to every line before issuing.")
            else:
                inv.issue()
                inv.save()
                messages.success(request, f"Invoice {inv.invoice_no} issued.")
                return redirect(f"{reverse('invoice_print', args=[inv.pk])}?print=1&saved=1")
        elif action == "void" and inv.status == "issued":
            if inv.payments.exists():
                messages.error(request, "This invoice has payments. Remove them before voiding.")
            else:
                inv.status, inv.void_reason = "void", request.POST.get("reason", "").strip()[:200] or "Cancelled"
                inv.save()
                messages.success(request, f"Invoice {inv.invoice_no} voided. The number is kept for the record.")
        elif action == "delete" and inv.status == "draft":
            inv.delete()
            messages.success(request, "Draft deleted.")
            return redirect("invoice_list")
        return redirect("invoice_detail", pk=pk)
    bank = inv.bank_account
    wa_text = (f"Dear {inv.customer.contact_person or inv.customer.name},\n"
               f"Invoice {inv.invoice_no} from Mehran Prints: Rs {inv.total:,.2f}"
               + (f", paid Rs {inv.paid:,.2f}, balance Rs {inv.balance:,.2f}" if inv.paid else "")
               + (f", due {inv.due_date:%d %b %Y}" if inv.due_date else "") + "."
               + (f"\n\nBank: {bank.bank_name}\nTitle: {bank.account_title}\nIBAN: {bank.iban or bank.account_number}"
                  if bank else "") + "\n\nThank you!") if inv.status == "issued" else ""
    return render(request, "erp/accounts/invoice_detail.html", {
        "inv": inv, "payments": inv.payments.select_related("account", "member"),
        "wa_link": _wa(inv.customer.whatsapp, wa_text),
        "pay_ctx": _payment_ctx(inv.customer, inv) if inv.status == "issued" and inv.balance > 0 else None,
    })


@require(("invoices", "ledgers", "payments"))
def invoice_print(request, pk):
    inv = get_object_or_404(_invoices(), pk=pk)
    bank = inv.bank_account
    return render(request, "erp/accounts/invoice_print.html", {
        "inv": inv, "profile": BusinessProfile.get(), "bank": bank,
        "qr_text": bank.qr_text(inv) if bank and not bank.qr_image and bank.auto_qr else "",
        "auto_print": request.GET.get("print") == "1", "saved": request.GET.get("saved") == "1",
    })


# ==========================================================================
# Payments (full or partial, or advance on account)
# ==========================================================================
def _payment_ctx(customer, invoice=None):
    open_inv = [i for i in _invoices().filter(customer=customer, status="issued") if i.balance > 0] if customer else []
    open_inv.sort(key=lambda i: (i.date, i.pk))
    return {"customer": customer, "invoice": invoice, "open_invoices": open_inv,
            "accounts": _accounts(), "methods": Payment.METHODS, "team": _team(), "today": timezone.localdate(),
            "balance": customer_balance(customer) if customer else None}


@require("payments")
def payment_new(request):
    p = request.POST if request.method == "POST" else request.GET
    invoice = Invoice.objects.filter(pk=to_int(p.get("invoice")), status="issued").select_related("customer").first()
    customer = invoice.customer if invoice else Customer.objects.filter(pk=to_int(p.get("customer"))).first()
    errors = []
    if request.method == "POST" and customer:
        amount = to_money(p.get("amount"))
        account = MoneyAccount.objects.filter(pk=to_int(p.get("account")), active=True).first()
        if amount <= 0:
            errors.append("Enter the amount received.")
        if not account:
            errors.append("Choose where the money went (cash or which bank).")
        if invoice and amount > invoice.balance:
            errors.append(f"That is more than the balance of {invoice.invoice_no} (Rs {invoice.balance:,.2f}). "
                          f"Record the extra as a separate advance.")
        if not errors:
            pay = Payment.objects.create(
                customer=customer, invoice=invoice, amount=amount, account=account,
                date=min(to_date(p.get("date")) or timezone.localdate(), timezone.localdate()),
                method=p.get("method") if p.get("method") in dict(Payment.METHODS) else "cash",
                reference=p.get("reference", "").strip()[:80], notes=p.get("notes", "").strip()[:200],
                member=_member(request), entered_by=request.member)
            messages.success(request, f"Receipt {pay.receipt_no}: Rs {amount:,.2f} from {customer}"
                             + (f" against {invoice.invoice_no}" if invoice else " (advance)"))
            return redirect(f"{reverse('payment_receipt', args=[pay.pk])}?saved=1&back={quote(p.get('back', ''))}")
    ctx = _payment_ctx(customer, invoice)
    ctx.update({"errors": errors, "customers": Customer.objects.all(), "post": p if request.method == "POST" else {},
                "back": p.get("back", "")})
    return render(request, "erp/accounts/payment_form.html", ctx)


@require(("payments", "ledgers", "invoices"))
def payment_receipt(request, pk):
    pay = get_object_or_404(Payment.objects.select_related("customer", "invoice", "account", "member"), pk=pk)
    back = request.GET.get("back", "")
    # balances as they stood right after this payment (correct on reprints too)
    _, rows, after = customer_ledger(pay.customer)
    after = next((r["balance"] for r in rows if r["kind"] == "payment" and r["obj"].pk == pay.pk), after)
    inv_after = None
    if pay.invoice:
        key = (pay.date, pay.created_at, pay.pk)
        inv_after = pay.invoice.total - sum((x.amount for x in pay.invoice.payments.all()
                                             if (x.date, x.created_at, x.pk) <= key), ZERO)
    return render(request, "erp/accounts/receipt_print.html", {
        "pay": pay, "profile": BusinessProfile.get(), "saved": request.GET.get("saved") == "1",
        "back": back if back.startswith("/") and not back.startswith("//") else "",
        "after_balance": after, "inv_after": inv_after,
    })


# ==========================================================================
# Customer ledgers
# ==========================================================================
@require("ledgers")
def customer_ledger_view(request, pk):
    c = get_object_or_404(Customer, pk=pk)
    start, end, period = _range(request, default="all")
    opening, rows, closing = customer_ledger(c, start, end)
    invoices = list(_invoices().filter(customer=c).exclude(status="void"))
    billed = sum((r["debit"] for r in rows), ZERO)
    paid = sum((r["credit"] for r in rows), ZERO)
    balance = customer_balance(c)
    open_inv = [i for i in invoices if i.status == "issued" and i.balance > 0]
    wa = (f"Dear {c.contact_person or c.name},\nYour account with Mehran Prints shows Rs {balance:,.2f} due"
          + (f" on {len(open_inv)} invoice{'s' if len(open_inv) != 1 else ''}: " + ", ".join(
              f"{i.invoice_no} (Rs {i.balance:,.2f})" for i in open_inv[:6]) if open_inv else "") + ".\nThank you!")
    return render(request, "erp/accounts/ledger_customer.html", {
        "c": c, "rows": rows, "opening": opening, "closing": closing, "billed": billed, "paid": paid,
        "balance": balance, "invoices": invoices, "open_inv": open_inv,
        "start": start, "end": end, "period": period, "periods": PERIODS,
        "wa_link": _wa(c.whatsapp, wa) if balance > 0 else "",
        "advance": sum((p.amount for p in c.payments.filter(invoice__isnull=True)), ZERO),
    })


@require("ledgers")
def customer_statement(request, pk):
    c = get_object_or_404(Customer, pk=pk)
    start, end, period = _range(request, default="all")
    opening, rows, closing = customer_ledger(c, start, end)
    return render(request, "erp/accounts/statement_print.html", {
        "c": c, "rows": rows, "opening": opening, "closing": closing, "start": start, "end": end,
        "profile": BusinessProfile.get(), "today": timezone.localdate(),
        "billed": sum((r["debit"] for r in rows), ZERO), "paid": sum((r["credit"] for r in rows), ZERO),
        "bank": MoneyAccount.objects.filter(active=True, show_on_invoice=True).first(),
    })


@require("ledgers")
def customer_balances(request):
    """All customers with what they owe – the receivables list."""
    rows = []
    for c in Customer.objects.all():
        b = customer_balance(c)
        last = c.payments.order_by("-date").first()
        rows.append({"c": c, "balance": b, "last_payment": last,
                     "open": sum(1 for i in _invoices().filter(customer=c, status="issued") if i.balance > 0)})
    rows.sort(key=lambda r: -r["balance"])
    return render(request, "erp/accounts/balances.html", {
        "rows": rows, "total": sum((r["balance"] for r in rows if r["balance"] > 0), ZERO)})


# ==========================================================================
# Daily expenses
# ==========================================================================
@require(("expenses", "ledgers"))
def expense_list(request):
    start, end, period = _range(request)
    qs = Expense.objects.select_related("category", "account", "member", "order")
    if start:
        qs = qs.filter(date__gte=start)
    if end:
        qs = qs.filter(date__lte=end)
    cat = ExpenseCategory.objects.filter(pk=to_int(request.GET.get("category"))).first()
    acc = MoneyAccount.objects.filter(pk=to_int(request.GET.get("account"))).first()
    if cat:
        qs = qs.filter(category=cat)
    if acc:
        qs = qs.filter(account=acc)
    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(paid_to__icontains=q) | Q(description__icontains=q) | Q(expense_no__icontains=q))
    by_cat = list(qs.values("category__pk", "category__name", "category__icon", "category__color")
                  .annotate(s=Sum("amount")).order_by("-s"))
    total = sum((c["s"] for c in by_cat), ZERO)
    by_day = list(qs.values("date").annotate(s=Sum("amount")).order_by("-date"))
    return render(request, "erp/accounts/expenses.html", {
        "expenses": qs[:300], "count": qs.count(), "total": total,
        "by_cat": [dict(c, pct=round(c["s"] * 100 / (by_cat[0]["s"] or 1))) for c in by_cat],
        "by_day": by_day[:31], "days": len(by_day),
        "start": start, "end": end, "period": period, "periods": PERIODS, "q": q,
        "category": cat, "account": acc, "categories": ExpenseCategory.objects.all(), "accounts": _accounts(),
    })


@require("expenses", kiosk=True)
def kiosk_expense(request):
    back = request.GET.get("back") or request.POST.get("back") or ""
    back = back if back.startswith("/") and not back.startswith("//") else ""
    today = timezone.localdate()
    errors = []
    if request.method == "POST":
        p = request.POST
        cat = ExpenseCategory.objects.filter(pk=to_int(p.get("category")), active=True).first()
        acc = MoneyAccount.objects.filter(pk=to_int(p.get("account")), active=True).first()
        amount = to_money(p.get("amount"))
        if not cat:
            errors.append("Tap what the money was spent on.")
        if amount <= 0:
            errors.append("Enter the amount.")
        if not acc:
            errors.append("Choose where the money came from.")
        if not errors:
            e = Expense.objects.create(
                category=cat, account=acc, amount=amount,
                date=min(to_date(p.get("date")) or today, today),
                paid_to=p.get("paid_to", "").strip()[:120], description=p.get("description", "").strip()[:200],
                receipt=request.FILES.get("receipt") or "",
                order=Order.objects.filter(pk=to_int(p.get("order"))).first(),
                member=_member(request), entered_by=request.member)
            msg = f"Expense {e.expense_no} saved · {cat.name} · Rs {amount:,.0f}"
            if back:
                messages.success(request, msg)
                return redirect(back)
            return redirect(f"{reverse('kiosk_done')}?{urlencode({'msg': msg})}")
    todays = Expense.objects.filter(date=today)
    return render(request, "erp/kiosk/expense.html", {
        "kiosk": True, "categories": ExpenseCategory.objects.filter(active=True), "accounts": _accounts(),
        "team": _team(), "errors": errors, "post": request.POST, "back": back, "today": today,
        "today_total": todays.aggregate(s=Sum("amount"))["s"] or ZERO, "today_count": todays.count(),
        "jobs": Order.objects.exclude(stage="delivered").select_related("customer").order_by("-created_at")[:200],
        "a": {"label": "Add Expense", "urdu": "خرچہ درج کریں", "icon": "money-with-wings"},
    })


@require(admin=True)
@require_POST
def expense_delete(request, pk):
    e = get_object_or_404(Expense, pk=pk)
    messages.success(request, f"Expense {e.expense_no} (Rs {e.amount:,.2f}) deleted.")
    e.delete()
    return redirect(request.POST.get("back") or "expense_list")


# ==========================================================================
# General ledger – cash book per account
# ==========================================================================
@require("ledgers")
def ledger(request):
    start, end, period = _range(request)
    acc = MoneyAccount.objects.filter(pk=to_int(request.GET.get("account"))).first()
    accounts = list(MoneyAccount.objects.all())
    scope = [acc] if acc else [a for a in accounts if a.active]
    ids = [a.pk for a in scope]

    def opening_of(a):
        return a.balance(start - timedelta(days=1)) if start else a.opening_balance

    opening = sum((opening_of(a) for a in scope), ZERO)
    rows = []

    def within(qs):
        if start:
            qs = qs.filter(date__gte=start)
        if end:
            qs = qs.filter(date__lte=end)
        return qs

    for p in within(Payment.objects.filter(account__in=ids)).select_related("customer", "invoice", "account"):
        rows.append({"date": p.date, "t": p.created_at, "kind": "in", "no": p.receipt_no, "obj": p,
                     "text": f"Payment from {p.customer}", "sub": (f"against {p.invoice.invoice_no}" if p.invoice
                                                                     else "advance / on account")
                     + f" · {p.get_method_display()}" + (f" · {p.reference}" if p.reference else ""),
                     "account": p.account, "in": p.amount, "out": ZERO,
                     "url": reverse("payment_receipt", args=[p.pk])})
    for e in within(Expense.objects.filter(account__in=ids)).select_related("category", "account", "member"):
        rows.append({"date": e.date, "t": e.created_at, "kind": "out", "no": e.expense_no, "obj": e,
                     "text": e.category.name + (f" · {e.paid_to}" if e.paid_to else ""),
                     "sub": e.description + (f" · by {e.member}" if e.member else ""), "icon": e.category.icon,
                     "account": e.account, "in": ZERO, "out": e.amount, "receipt": e.receipt})
    for v in within(VendorPayment.objects.filter(account__in=ids)).select_related("vendor", "bill", "account", "member"):
        rows.append({"date": v.date, "t": v.created_at, "kind": "out", "no": v.payment_no, "obj": v,
                     "text": f"Paid to {v.vendor}", "sub": f"bill {v.bill.bill_no}"
                     + (f" (their {v.bill.vendor_bill_no})" if v.bill.vendor_bill_no else "")
                     + f" · {v.get_method_display()}" + (f" · {v.reference}" if v.reference else "")
                     + (f" · by {v.member}" if v.member else ""), "icon": "receipt",
                     "account": v.account, "in": ZERO, "out": v.amount, "url": reverse("vendor_voucher", args=[v.pk])})
    for t in within(Transfer.objects.filter(Q(from_account__in=ids) | Q(to_account__in=ids))).select_related(
            "from_account", "to_account"):
        inside_in, inside_out = t.to_account_id in ids, t.from_account_id in ids
        rows.append({"date": t.date, "t": t.created_at, "kind": "transfer", "no": t.transfer_no, "obj": t,
                     "text": f"Transfer {t.from_account} → {t.to_account}", "sub": t.note,
                     "account": t.to_account if inside_in and not inside_out else t.from_account,
                     "in": t.amount if inside_in and not inside_out else ZERO,
                     "out": t.amount if inside_out and not inside_in else ZERO,
                     "internal": inside_in and inside_out})
    rows.sort(key=lambda r: (r["date"], r["t"]))
    bal = opening
    for r in rows:
        bal += r["in"] - r["out"]
        r["balance"] = bal
    rows.reverse()  # newest first on screen
    total_in = sum((r["in"] for r in rows), ZERO)
    total_out = sum((r["out"] for r in rows), ZERO)
    return render(request, "erp/accounts/ledger.html", {
        "rows": rows, "opening": opening, "closing": bal, "total_in": total_in, "total_out": total_out,
        "accounts": accounts, "account": acc, "start": start, "end": end, "period": period, "periods": PERIODS,
        "extra": f"&account={acc.pk}" if acc else "",
        "balances": [(a, a.current_balance) for a in accounts if a.active],
        "team": _team(), "today": timezone.localdate(),
    })


@require("ledgers")
@require_POST
def transfer_new(request):
    p = request.POST
    fa = MoneyAccount.objects.filter(pk=to_int(p.get("from_account")), active=True).first()
    ta = MoneyAccount.objects.filter(pk=to_int(p.get("to_account")), active=True).first()
    amount = to_money(p.get("amount"))
    if not fa or not ta or fa == ta:
        messages.error(request, "Choose two different accounts.")
    elif amount <= 0:
        messages.error(request, "Enter the amount moved.")
    else:
        t = Transfer.objects.create(from_account=fa, to_account=ta, amount=amount,
                                    date=min(to_date(p.get("date")) or timezone.localdate(), timezone.localdate()),
                                    note=p.get("note", "").strip()[:200], member=_member(request),
                                    entered_by=request.member)
        messages.success(request, f"{t.transfer_no}: Rs {amount:,.2f} moved from {fa} to {ta}.")
    return redirect(p.get("back") or "ledger")


# ==========================================================================
# Bank & billing setup (admin)
# ==========================================================================
@require("bank_setup")
def billing_setup(request):
    profile = BusinessProfile.get()
    if request.method == "POST":
        p = request.POST
        for f in ("name", "tagline", "address", "city", "phone", "email", "ntn", "strn", "invoice_footer",
                  "quotation_note"):
            setattr(profile, f, p.get(f, "").strip()[:BusinessProfile._meta.get_field(f).max_length])
        profile.name = profile.name or "Mehran Prints"
        profile.invoice_terms = p.get("invoice_terms", "").strip()
        profile.default_tax_rate = min(to_money(p.get("default_tax_rate")), Decimal("100"))
        profile.payment_days = min(to_int(p.get("payment_days"), 30), 365)
        profile.save()
        messages.success(request, "Business profile saved. It prints on every document.")
        return redirect("billing_setup")
    accounts = MoneyAccount.objects.all()
    return render(request, "erp/accounts/setup.html", {
        "profile": profile, "accounts": [(a, a.current_balance) for a in accounts],
        "categories": ExpenseCategory.objects.all(),
    })


@require("bank_setup")
def account_edit(request, pk=None):
    acc = get_object_or_404(MoneyAccount, pk=pk) if pk else MoneyAccount(kind=request.GET.get("kind", "bank"))
    errors = {}
    if request.method == "POST":
        p = request.POST
        acc.kind = p.get("kind") if p.get("kind") in dict(MoneyAccount.KINDS) else "bank"
        for f in ("name", "bank_name", "account_title", "account_number", "branch", "swift"):
            setattr(acc, f, p.get(f, "").strip()[:120])
        acc.iban = p.get("iban", "").replace(" ", "").upper()[:40]
        acc.opening_balance = to_signed_money(p.get("opening_balance"))
        acc.opening_date = to_date(p.get("opening_date")) or acc.opening_date or timezone.localdate()
        acc.show_on_invoice = p.get("show_on_invoice") == "1" and acc.kind != "cash"
        acc.auto_qr = p.get("auto_qr") == "1"
        acc.active = p.get("active", "1") == "1"
        acc.color = p.get("color") or acc.color
        if request.FILES.get("qr_image"):
            acc.qr_image = request.FILES["qr_image"]
        elif p.get("remove_qr") == "1":
            acc.qr_image = ""
        if not acc.name:
            errors["name"] = "Give it a short name, e.g. “Meezan current”."
        if acc.kind == "bank" and not (acc.iban or acc.account_number):
            errors["iban"] = "Add the IBAN or account number."
        if acc.show_on_invoice and not acc.account_title:
            errors["account_title"] = "Account title is printed on invoices – please fill it in."
        if not errors:
            acc.save()
            messages.success(request, f"{acc.name} saved." + (" It prints on invoices." if acc.show_on_invoice else ""))
            return redirect("billing_setup")
    return render(request, "erp/accounts/account_form.html", {
        "acc": acc, "errors": errors, "kinds": MoneyAccount.KINDS,
        "colors": AVATAR_COLORS, "sample_qr": acc.qr_text() if acc.pk or acc.iban else "",
    })


@require("bank_setup")
@require_POST
def category_save(request):
    p = request.POST
    name = p.get("name", "").strip()[:60]
    if name:
        cat, created = ExpenseCategory.objects.get_or_create(name=name, defaults={
            "urdu": p.get("urdu", "").strip()[:60], "icon": p.get("icon") or "money-with-wings"})
        messages.success(request, f"Category “{cat.name}” {'added' if created else 'already exists'}.")
    return redirect(reverse("billing_setup") + "#categories")


@require("bank_setup")
@require_POST
def category_toggle(request, pk):
    cat = get_object_or_404(ExpenseCategory, pk=pk)
    cat.active = not cat.active
    cat.save(update_fields=["active"])
    return redirect(reverse("billing_setup") + "#categories")
