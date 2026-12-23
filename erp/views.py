from datetime import timedelta
from urllib.parse import urlencode

from django.contrib import messages
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .access import require
from .helpers import parse_colors, resolve_customer, to_date, to_datetime
from .actions import ACTIONS, QUICK_ACTIONS
from .models import (BODY_COLORS, CUSTOMER_STAGES, STAGE_META, STAGES, Customer, Delivery, Enquiry, Event, Machine, MachineLog,
                     Order, ProductionRun, ProductType, QualityCheck, SampleRound, ScreenSet, StockLot, TeamMember, Technique,
                     duration_label, set_machine_status)

ACTIVE = ~Q(stage="delivered")
ACTIVE_ORDERS = ~Q(orders__stage="delivered")
QC_ITEMS = [
    ("wash", "Washing", "دھلائی", "wash", "Colour stays after wash cycles"),
    ("crack", "Cracking", "کریکنگ", "crack", "Stretch the print – no cracks"),
    ("durability", "Durability", "پائیداری", "durability", "Rub test, print holds strong"),
    ("feel", "Hand feel", "احساس", "feel", "Soft, not sticky or rubbery"),
]


def _int(v, default=0):
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        return default


def _next_actions(member, order):
    """Actions this member may do on this job; the one for the current stage first."""
    acts = [a for a in QUICK_ACTIONS if order.stage in a["stages"] and member.has(a["key"])]
    return sorted(acts, key=lambda a: a["stages"][0] != order.stage)


def _other_actions(member, order, shown):
    """Every other job step this member can do – work doesn't always arrive in order."""
    keys = {a["key"] for a in shown}
    return [a for a in QUICK_ACTIONS if a["stages"] and a["key"] not in keys and member.has(a["key"])]


def _done(order=None, msg="Saved"):
    q = {"msg": msg}
    if order:
        q["job"] = order.pk
    return redirect(f"{reverse('kiosk_done')}?{urlencode(q)}")


def _team():
    return TeamMember.objects.filter(user__is_active=True).select_related("user")


# ==========================================================================
# Manager screens
# ==========================================================================
def home(request):
    from .access import first_screen, get_member

    member = get_member(request.user)
    if not member:
        return redirect("login")
    return redirect(first_screen(member))


@require("dashboard")
def dashboard(request):
    today = timezone.localdate()
    active = Order.objects.filter(ACTIVE)
    stage_counts = dict(active.values_list("stage").annotate(n=Count("id")))
    pipeline = [dict(STAGE_META[k], count=stage_counts.get(k, 0)) for k, *_ in STAGES if k != "delivered"]

    # 14-day output (single series bar chart)
    start = today - timedelta(days=13)
    per_day = dict(ProductionRun.objects.filter(ended_at__date__gte=start)
                   .annotate(d=TruncDate("ended_at")).values_list("d").annotate(s=Sum("qty_printed")))
    days = [start + timedelta(days=i) for i in range(14)]
    raw_peak = max([per_day.get(d, 0) for d in days] + [1])
    peak = -(-raw_peak // 1000) * 1000 if raw_peak > 1000 else -(-raw_peak // 100) * 100  # round up to a nice tick
    output = [{"day": d, "qty": per_day.get(d, 0), "h": round(per_day.get(d, 0) * 100 / peak)} for d in days]

    qcs = QualityCheck.objects.filter(created_at__date__gte=today - timedelta(days=30))
    qc_total = qcs.count()
    qc_pass = sum(1 for q in qcs if q.passed)

    ctx = {
        "kpi": {
            "active": active.count(),
            "printed_today": per_day.get(today, 0),
            "printed_yesterday": per_day.get(today - timedelta(days=1), 0),
            "waiting": active.filter(stage__in=CUSTOMER_STAGES).count(),
            "late": active.filter(due_date__lt=today).count(),
            "qc_rate": round(qc_pass * 100 / qc_total) if qc_total else None,
            "running": Machine.objects.filter(status="running").count(),
            "machines": Machine.objects.count(),
        },
        "pipeline": pipeline,
        "output": output,
        "output_total": sum(o["qty"] for o in output),
        "peak": peak,
        "peak_half": peak // 2,
        "avg_day": round(sum(o["qty"] for o in output) / 14),
        "best_day": max(output, key=lambda o: o["qty"]),
        "reject_rate": _reject_rate(start),
        "machines": Machine.objects.select_related("current_order", "current_order__customer"),
        "chase": active.filter(stage__in=CUSTOMER_STAGES)
                       .select_related("customer", "product_type").order_by("stage_changed_at")[:6],
        "due": active.filter(due_date__lte=today + timedelta(days=7))
                     .select_related("customer", "product_type").order_by("due_date")[:6],
        "events": Event.objects.select_related("order", "order__customer", "member")[:8],
    }
    return render(request, "erp/dashboard.html", ctx)


def _reject_rate(since):
    agg = ProductionRun.objects.filter(ended_at__date__gte=since).aggregate(p=Sum("qty_printed"), r=Sum("qty_rejected"))
    return round((agg["r"] or 0) * 100 / ((agg["p"] or 0) + (agg["r"] or 0)), 1) if agg["p"] else 0


@require("pipeline")
def pipeline(request):
    orders = Order.objects.select_related("customer", "product_type", "technique")
    sel = request.GET.get("customer", "")
    if sel:
        orders = orders.filter(customer_id=_int(sel))
    cols = []
    for k, *_ in STAGES:
        items = [o for o in orders if o.stage == k]
        if k == "delivered":
            items = items[:6]
        cols.append(dict(STAGE_META[k], orders=items))
    return render(request, "erp/pipeline.html", {"cols": cols, "customers": Customer.objects.all(), "sel_customer": sel})


@require("jobs")
def order_list(request):
    orders = Order.objects.select_related("customer", "product_type", "technique")
    q = request.GET.get("q", "").strip()
    st = request.GET.get("stage", "")
    if q:
        orders = orders.filter(Q(job_no__icontains=q) | Q(design_name__icontains=q) |
                               Q(customer__name__icontains=q) | Q(style_ref__icontains=q))
    if st == "active":
        orders = orders.filter(ACTIVE)
    elif st:
        orders = orders.filter(stage=st)
    return render(request, "erp/orders.html", {"orders": orders, "q": q, "st": st, "stages": STAGES})


@require("jobs")
def order_detail(request, pk):
    o = get_object_or_404(Order.objects.select_related("customer", "product_type", "technique"), pk=pk)
    cur = o.stage_meta["index"]
    steps = [dict(STAGE_META[k], state="done" if STAGE_META[k]["index"] < cur else
                  "current" if STAGE_META[k]["index"] == cur else "todo") for k, *_ in STAGES]
    recv, printed, rej, deliv = o.received_qty, o.printed_qty, o.rejected_qty, o.delivered_qty
    base = max(o.quantity, recv, 1)
    recon = [
        {"label": "Ordered", "qty": o.quantity, "w": round(o.quantity * 100 / base)},
        {"label": "Stock received", "qty": recv, "w": round(recv * 100 / base)},
        {"label": "Printed OK", "qty": printed, "w": round(printed * 100 / base)},
        {"label": "Rejected", "qty": rej, "w": round(rej * 100 / base)},
        {"label": "Delivered", "qty": deliv, "w": round(deliv * 100 / base)},
    ]
    return render(request, "erp/order_detail.html", {
        "o": o, "steps": steps, "recon": recon, "next_actions": (nxt := _next_actions(request.member, o)),
        "other_actions": _other_actions(request.member, o, nxt),
        "job_url": request.build_absolute_uri(reverse("kiosk_job", args=[o.pk])),
        "balance": max(0, recv - printed - rej),
        "cost": _job_cost_for(request.member, o),
    })


def _job_cost_for(member, o):
    """Job cost card: money for job_cost holders, quantities for whoever issues colour."""
    if not (member.has("job_cost") or member.has("issue_material") or member.has("store")):
        return None
    from .models_store import job_cost
    return job_cost(o)


@require("job_cards")
def job_card(request, pk):
    o = get_object_or_404(Order, pk=pk)
    return render(request, "erp/job_card.html",
                  {"o": o, "job_url": request.build_absolute_uri(reverse("kiosk_job", args=[o.pk]))})


@require()
def challan(request, pk):
    d = get_object_or_404(Delivery.objects.select_related("order", "order__customer", "order__product_type",
                                                          "prepared_by", "sample_round"), pk=pk)
    m = request.member
    if not (m.has("challans") or m.has("sample_dispatch" if d.kind == "sample" else "deliver")):
        return render(request, "erp/denied.html", {"feature": "Print delivery challans"}, status=403)
    return render(request, "erp/challan.html", {
        "d": d, "o": d.order, "auto_print": request.GET.get("print") == "1", "just_saved": request.GET.get("saved") == "1",
        "copies": ["Customer copy", "Office copy"],
    })


@require("machines")
def machines(request):
    qs = list(Machine.objects.select_related("current_order", "current_order__customer", "technique"))
    open_logs = {g.machine_id: g for g in MachineLog.objects.filter(ended_at__isnull=True).select_related("repaired_by", "order", "order__customer")}
    for m in qs:
        m.log = open_logs.get(m.pk)
    groups = [{"label": label, "machines": [m for m in qs if m.kind == kind]} for kind, label in Machine.KIND_CHOICES]
    return render(request, "erp/machines.html", {"groups": [g for g in groups if g["machines"]]})


@require("customers")
def customers(request):
    cs = Customer.objects.annotate(
        active=Count("orders", filter=ACTIVE_ORDERS),
        waiting=Count("orders", filter=Q(orders__stage__in=CUSTOMER_STAGES)),
        total_qty=Sum("orders__quantity", filter=ACTIVE_ORDERS),
    )
    q = request.GET.get("q", "").strip()
    if q:
        cs = cs.filter(Q(name__icontains=q) | Q(contact_person__icontains=q) | Q(city__icontains=q))
    cs = list(cs)
    if request.member.has("ledgers"):
        from .models_finance import customer_balance
        for c in cs:
            c.balance = customer_balance(c)
    return render(request, "erp/customers.html", {"customers": cs, "q": q})


@require(kiosk=True)
def scan(request, job_no):
    o = Order.objects.filter(job_no__iexact=job_no).first()
    if o is None:  # a job card printed before the job number was changed
        from .numbering import find_by_old
        o = get_object_or_404(Order, pk=find_by_old("job", job_no) or 0)
    return redirect("kiosk_job", pk=o.pk)


# ==========================================================================
# Staff kiosk (big buttons, bilingual, touch friendly)
# ==========================================================================
@require(kiosk=True)
def kiosk_home(request):
    tiles = []
    for a in QUICK_ACTIONS:
        if a["key"] != "find" and not request.member.has(a["key"]):
            continue
        n = Order.objects.filter(stage__in=a["stages"]).count() if a["stages"] else None
        tiles.append(dict(a, count=n))
    m = request.member
    office = []
    if m.has("rfq"):
        office += [
            {"label": "New Enquiry", "urdu": "نئی انکوائری", "icon": "clipboard", "hint": "Customer RFQ + design refs",
             "url": reverse("rfq_new"), "tone": "pink"},
            {"label": "Quotations", "urdu": "کوٹیشن", "icon": "challan", "hint": "Add prices & send",
             "url": reverse("rfq_list"), "tone": "amber", "count": Enquiry.objects.filter(status="new").count()},
        ]
    if m.has("team"):
        office += [
            {"label": "Manage Team", "urdu": "ٹیم", "icon": "team", "hint": "Who can do what",
             "url": reverse("team"), "tone": "violet"},
            {"label": "Add Member", "urdu": "نیا ممبر", "icon": "member-add", "hint": "Onboard + tick access",
             "url": reverse("team_new"), "tone": "green"},
        ]
    if m.has("invoices"):
        office.append({"label": "New Invoice", "urdu": "نیا بل", "icon": "receipt", "hint": "Bill delivered jobs",
                       "url": reverse("invoice_new"), "tone": "blue"})
    if m.has("payments"):
        office.append({"label": "Receive Payment", "urdu": "رقم وصول", "icon": "dollar-banknote",
                       "hint": "Full or part · receipt", "url": reverse("payment_new"), "tone": "green"})
    if m.has("expenses"):
        office.append({"label": "Add Expense", "urdu": "خرچہ", "icon": "money-with-wings", "hint": "Daily spending + bill photo",
                       "url": reverse("kiosk_expense"), "tone": "orange"})
    if m.has("ledgers"):
        office.append({"label": "Accounts", "urdu": "حسابات", "icon": "ledger", "hint": "Balances, ledgers, cash book",
                       "url": reverse("accounts"), "tone": "amber"})
    if m.has("store_receive"):
        office.append({"label": "Receive Material", "urdu": "مال وصول", "icon": "stock", "hint": "Ink, chemicals from vendor",
                       "url": reverse("kiosk_receive"), "tone": "green"})
    if m.has("store_issue"):
        office.append({"label": "Issue Material", "urdu": "مال جاری", "icon": "test-tube", "hint": "To a job, machine or floor",
                       "url": reverse("kiosk_issue"), "tone": "violet"})
    if m.has("store"):
        from .models_store import Material, attach_stock
        low = len([x for x in attach_stock(Material.objects.filter(active=True)) if x.is_low])
        office.append({"label": "Store Stock", "urdu": "اسٹور", "icon": "clipboard", "hint": "What is in the store",
                       "url": reverse("store"), "tone": "sky", "count": low or None, "count_label": "low"})
    if m.has("vendor_bills"):
        office.append({"label": "Vendor Bill", "urdu": "وینڈر بل", "icon": "receipt", "hint": "From received material",
                       "url": reverse("bill_new"), "tone": "amber"})
    if m.has("vendor_payments"):
        office.append({"label": "Pay Vendor", "urdu": "وینڈر کو ادائیگی", "icon": "money-bag", "hint": "Full or part · voucher",
                       "url": reverse("vendor_pay"), "tone": "orange"})
    if m.has("reports"):
        office.append({"label": "Reports", "urdu": "رپورٹس", "icon": "chart-increasing", "hint": "Production, stock, samples",
                       "url": reverse("reports"), "tone": "blue"})
    if m.has("dashboard"):
        office.append({"label": "Manager View", "urdu": "مینیجر ویو", "icon": "chart", "hint": "Dashboard & reports",
                       "url": reverse("dashboard"), "tone": "blue"})
    return render(request, "erp/kiosk/home.html", {"tiles": tiles, "office": office, "kiosk": True})


@require(kiosk=True)
def kiosk_pick(request, action):
    a = ACTIONS.get(action) or _404()
    if action != "find" and not request.member.has(action):
        return render(request, "erp/denied.html", {"feature": a["label"], "kiosk": True}, status=403)
    if action == "new_order":
        return redirect("kiosk_new_order")
    if action == "machine_status":
        return redirect("kiosk_machine")
    if action == "issue_material" and request.GET.get("nojob") and request.member.has("store_issue"):
        return redirect("kiosk_issue")
    orders = Order.objects.select_related("customer", "product_type", "technique")
    q = request.GET.get("q", "").strip()
    if q:
        orders = orders.filter(Q(job_no__icontains=q) | Q(design_name__icontains=q) | Q(customer__name__icontains=q))
    waiting = orders.filter(stage__in=a["stages"]) if a["stages"] else orders.filter(ACTIVE)
    # never a dead end: any other open job can take this step too (searching also finds delivered ones)
    others = orders.exclude(pk__in=waiting.values("pk")) if a["stages"] else orders.none()
    if not q:
        others = others.filter(ACTIVE)
    return render(request, "erp/kiosk/pick.html", {
        "a": a, "orders": waiting, "others": others[:60], "q": q, "kiosk": True,
        "can_new": a["key"] != "find" and request.member.has("new_order")})


@require(kiosk=True)
def kiosk_job(request, pk):
    o = get_object_or_404(Order.objects.select_related("customer", "product_type", "technique"), pk=pk)
    acts = _next_actions(request.member, o)
    return render(request, "erp/kiosk/job.html", {"o": o, "acts": acts, "kiosk": True,
                                                  "others": _other_actions(request.member, o, acts)})


def _404():
    raise Http404


@require(kiosk=True)
def kiosk_form(request, action, pk):
    a = ACTIONS.get(action) or _404()
    if not request.member.has(action):
        return render(request, "erp/denied.html", {"feature": a["label"], "kiosk": True}, status=403)
    o = get_object_or_404(Order.objects.select_related("customer", "product_type"), pk=pk)
    if action == "issue_material":  # the store-lines screen handles colour issues for a job
        return redirect(f"{reverse('kiosk_issue')}?job={o.pk}&back={reverse('kiosk_job', args=[o.pk])}")
    off_flow = o.stage not in a["stages"]  # allowed – just say so; the job never moves backwards

    errors = []
    if request.method == "POST":
        errors = _validate_action(action, o, request.POST)
    if request.method == "POST" and not errors:
        # "Work done by" can be someone else – a supervisor may enter records for operators
        worker = TeamMember.objects.filter(pk=_int(request.POST.get("done_by")), user__is_active=True).first() or request.member
        o._entered_by = request.member
        result = _apply_action(action, o, request.POST, worker)
        if isinstance(result, Delivery):  # dispatches go straight to the printable challan
            return redirect(f"{reverse('challan', args=[result.pk])}?print=1&saved=1")
        return _done(o, result)

    ctx = {"a": a, "o": o, "kiosk": True, "team": _team(), "errors": errors, "off_flow": off_flow,
           "post": request.POST if errors else {}}
    if action == "sample_done":
        ctx["presses"] = Machine.objects.filter(kind="manual_press")
        ctx["round_no"] = o.samples.count() + 1
    if action == "sample_dispatch":
        ctx["sample"] = o.samples.last()
    if action == "production":
        ctx.update(_production_defaults(o))
        ctx["balance"] = max(0, o.received_qty - o.printed_qty - o.rejected_qty)
    if action == "sample_result":
        ctx["sample"] = o.samples.filter(status="pending").last()
    if action == "qc":
        ctx["qc_items"] = QC_ITEMS
    if action == "deliver":
        ctx["deliverable"] = max(0, o.printed_qty - o.delivered_qty)
    if action == "stock_in":
        ctx["lot_no"] = o.lots.count() + 1
        ctx["pending"] = max(0, o.quantity - o.received_qty)
    return render(request, "erp/kiosk/form.html", ctx)


def _production_defaults(o):
    """Finished = now; Started = when this machine last stopped today, else 8:00 AM, else an hour ago."""
    now = timezone.localtime()
    end = now.replace(second=0, microsecond=0) - timedelta(minutes=now.minute % 5)
    eight = end.replace(hour=8, minute=0)
    fallback = eight if eight < end else end - timedelta(hours=1)
    machines = list(Machine.objects.exclude(kind="manual_press"))
    last = {}
    for r in ProductionRun.objects.filter(ended_at__date=now.date(), ended_at__lt=end).order_by("ended_at"):
        last[r.machine_id] = timezone.localtime(r.ended_at)
    for m in machines:
        m.last_end = last.get(m.pk)
        start = m.last_end if m.last_end and m.last_end < end else fallback
        m.default_start = start
    first = next((m for m in machines if m.current_order_id == o.pk), machines[0] if machines else None)
    return {"machines": machines, "machine_default": first.pk if first else None,
            "start_default": first.default_start if first else fallback, "end_default": end}


def _run_window(p):
    return to_datetime(p.get("start_date"), p.get("start_time")), to_datetime(p.get("end_date"), p.get("end_time"))


def _validate_action(action, o, p):
    errors = []
    if action == "production":
        start, end = _run_window(p)
        if _int(p.get("qty")) <= 0:
            errors.append("Enter how many good pieces were printed.")
        if not Machine.objects.filter(pk=_int(p.get("machine"))).exists():
            errors.append("Pick the machine.")
        if not start or not end:
            errors.append("Pick both the start and the finish date and time.")
        elif end <= start:
            errors.append("Finish time must be after the start time.")
        elif end > timezone.now() + timedelta(minutes=5):
            errors.append("Finish time can't be in the future.")
        elif end - start > timedelta(hours=24):
            errors.append("One entry can cover at most 24 hours. Log longer runs day by day.")
    return errors


def _apply_action(action, o, p, by):
    qty = _int(p.get("qty"))
    note = p.get("note", "").strip()
    if action == "design_done":
        o.advance_to("screens", "Design ready", note, by=by)
        return "Design marked ready"
    if action == "screens_made":
        ScreenSet.objects.create(order=o, count=qty or 1, mesh=p.get("mesh", ""), rack=p.get("rack", ""))
        o.advance_to("wait_fabric", f"{qty} screens made", f"Mesh {p.get('mesh', '-')} · Rack {p.get('rack', '-')}", qty, by)
        return "Screens saved"
    if action == "fabric_in":
        o.advance_to("sampling", "Sample fabric received", note, qty, by)
        return "Sample fabric received"
    if action == "sample_done":
        n = o.samples.count() + 1
        press = Machine.objects.filter(pk=_int(p.get("press"))).first()
        SampleRound.objects.create(order=o, round_no=n, press=press, pieces=qty or 3)
        o.advance_to("sample_dispatch", f"Sample round {n} printed", f"On {press or 'manual press'}", qty, by)
        return f"Sample round {n} saved – ready to send"
    if action == "sample_dispatch":
        s = o.samples.last()
        d = Delivery.objects.create(order=o, kind="sample", qty=qty or (s.pieces if s else 1), sample_round=s,
                                    vehicle=p.get("vehicle", ""), driver=p.get("driver", ""), notes=note, prepared_by=by)
        if s:
            s.dispatched_at = timezone.now()
            s.save(update_fields=["dispatched_at"])
        o.advance_to("wait_approval", f"Samples sent · challan {d.challan_no}", note, d.qty, by)
        return d
    if action == "sample_result":
        s = o.samples.filter(status="pending").last()
        approved = p.get("decision") == "approved"
        if s:
            s.status = "approved" if approved else "resample"
            s.comments = note
            s.decided_at = timezone.now()
            s.save()
        if approved:
            o.advance_to("production" if o.received_qty else "wait_bulk", "Sample approved 🎉", note, by=by)
            return "Sample approved"
        if o.stage in ("sampling", "sample_dispatch", "wait_approval"):  # back round the sample loop
            o.move_to("sampling", "Resample requested", note, by=by)
        else:
            o.advance_to("sampling", "Resample requested", note, by=by)
        return "Resample comments saved"
    if action == "stock_in":
        n = o.lots.count() + 1
        StockLot.objects.create(order=o, lot_no=n, qty=qty)
        # bulk that arrives early (sample not approved yet) is logged; the job moves on once it's approved
        o.advance_to("production" if o.stage == "wait_bulk" else o.stage, f"Bulk lot {n} received", note, qty, by)
        return f"Lot {n} received ({qty} pcs)"
    if action == "production":
        m = get_object_or_404(Machine, pk=_int(p.get("machine")))
        operator = by
        rej = _int(p.get("rejected"))
        start, end = _run_window(p)
        run = ProductionRun.objects.create(order=o, machine=m, qty_printed=qty, qty_rejected=rej,
                                           started_at=start, ended_at=end or timezone.now(), operator=operator)
        done = p.get("complete") == "1" or o.printed_qty >= o.quantity
        if done:
            set_machine_status(m, "idle", by=by, issue=f"Finished {o.job_no}")
        else:
            set_machine_status(m, "running", order=o, by=by)
        o.advance_to("qc" if done else "production", f"{qty} pcs printed on {m.name}",
                  f"Operator {operator} · {timezone.localtime(run.started_at):%H:%M}–{timezone.localtime(run.ended_at):%H:%M} "
                  f"({run.duration_label}) · rejected {rej}" if run.duration else f"Operator {operator} · rejected {rej}", qty, by)
        return f"{qty} pieces logged"
    if action == "qc":
        checks = {k: p.get(k) == "1" for k in ("wash", "crack", "durability", "feel")}
        checker = by
        qc = QualityCheck.objects.create(order=o, notes=note, checked_by=checker, **checks)
        if qc.passed:
            o.advance_to("ready", "QC passed ✔", note, by=by)
            return "QC passed"
        failed = ", ".join(k for k, v in checks.items() if not v)
        o.advance_to("qc", f"QC failed: {failed}", note, by=by)
        return "QC failure recorded"
    if action == "deliver":
        d = Delivery.objects.create(order=o, kind="bulk", qty=qty, vehicle=p.get("vehicle", ""),
                                    driver=p.get("driver", ""), notes=note, prepared_by=by)
        final = p.get("final") == "1" or o.delivered_qty >= o.quantity
        o.move_to("delivered" if final else o.stage, f"Delivered {qty} pcs · challan {d.challan_no}", note, qty, by)
        return d
    raise Http404


def _machine_then(then):
    """then="machine:<pk>:<status>" → (machine, status): after a new job, go back to that machine's form."""
    parts = then.split(":")
    if len(parts) == 3 and parts[0] == "machine" and parts[2] in ("running", "setup"):
        m = Machine.objects.filter(pk=_int(parts[1])).first()
        return (m, parts[2]) if m else None
    return None


@require("new_order", kiosk=True)
def kiosk_new_order(request):
    if request.method == "POST":
        p = request.POST
        customer = resolve_customer(p)
        worker = TeamMember.objects.filter(pk=_int(p.get("done_by")), user__is_active=True).first() or request.member
        if not customer:
            messages.warning(request, "Please pick or add a customer.")
            return redirect("kiosk_new_order")
        o = Order.objects.create(
            customer=customer,
            product_type=get_object_or_404(ProductType, pk=_int(p.get("product"))),
            technique=get_object_or_404(Technique, pk=_int(p.get("technique"))),
            design_name=p.get("design_name", "").strip()[:120] or "Untitled design",
            style_ref=p.get("style_ref", "").strip()[:60],
            print_position=p.get("position", "Front")[:60] or "Front",
            quantity=_int(p.get("qty"), 0) or 1,
            body_colors=parse_colors(p.getlist("colors")),
            due_date=to_date(p.get("due_date")),
            priority="urgent" if p.get("urgent") == "1" else "normal",
            artwork=request.FILES.get("artwork") or "",
            created_by=worker,
        )
        Event.objects.create(order=o, title="Artwork received – job opened", stage_to="design", member=worker,
                             entered_by=request.member)
        got = _int(p.get("received_qty"))
        if got:  # the customer's bulk goods came with the order
            StockLot.objects.create(order=o, lot_no=1, qty=got)
            Event.objects.create(order=o, title="Bulk lot 1 received", qty=got, stage_from=o.stage, stage_to=o.stage,
                                 member=worker, entered_by=request.member)
        then = p.get("then", "")
        mt = _machine_then(then)
        if mt:
            messages.success(request, f"New job {o.job_no} created.")
            return redirect(f"{reverse('kiosk_machine_set', args=[mt[0].pk, mt[1]])}?job={o.pk}")
        if then in ACTIONS and ACTIONS[then]["stages"] and request.member.has(then):
            messages.success(request, f"New job {o.job_no} created – now {ACTIONS[then]['label'].lower()}.")
            return redirect("kiosk_form", action=then, pk=o.pk)
        return _done(o, f"New job {o.job_no} created")
    then = request.GET.get("then", "")
    mt = _machine_then(then)
    then_label = ACTIONS[then]["label"] if then in ACTIONS else f"{mt[0].name} – {MACHINE_STATUS_UI[mt[1]]['label']}" if mt else ""
    return render(request, "erp/kiosk/new_order.html", {
        "a": ACTIONS["new_order"], "kiosk": True, "team": _team(),
        "then": then if then_label else "", "then_label": then_label,
        "customers": Customer.objects.all(),
        "products": ProductType.objects.filter(is_active=True),
        "techniques": Technique.objects.filter(is_active=True),
        "body_colors": BODY_COLORS,
        "positions": ["Front", "Back", "Front + Back", "Left chest", "Sleeve", "All over", "Leg", "Border"],
    })


@require("machine_status", kiosk=True)
def kiosk_machine(request):
    machines = list(Machine.objects.select_related("current_order", "current_order__customer"))
    open_logs = {g.machine_id: g for g in MachineLog.objects.filter(ended_at__isnull=True).select_related("repaired_by")}
    for m in machines:
        m.log = open_logs.get(m.pk)
    return render(request, "erp/kiosk/machine.html", {"a": ACTIONS["machine_status"], "kiosk": True, "machines": machines})


MACHINE_STATUS_UI = {
    "running": {"label": "Running", "urdu": "چل رہی ہے", "emoji": "🟢", "ask": "Which job is it running?",
                "ask_ur": "کون سی جاب چل رہی ہے؟"},
    "setup": {"label": "Setup / Changeover", "urdu": "سیٹ اپ", "emoji": "🟡", "ask": "Setting up for which job?",
              "ask_ur": "کس جاب کا سیٹ اپ؟"},
    "idle": {"label": "Idle", "urdu": "بند / خالی", "emoji": "⚪", "ask": "Why is it stopped? (optional)",
             "ask_ur": "کیوں رکی ہے؟"},
    "maintenance": {"label": "Repair", "urdu": "مرمت", "emoji": "🔧", "ask": "What is the problem?",
                    "ask_ur": "کیا خرابی ہے؟"},
}


@require("machine_status", kiosk=True)
def kiosk_machine_set(request, pk, status):
    """Change one machine's status, asking only what that status needs."""
    m = get_object_or_404(Machine.objects.select_related("current_order"), pk=pk)
    ui = MACHINE_STATUS_UI.get(status) or _404()
    cur = m.logs.filter(ended_at__isnull=True).first()
    p = request.POST
    errors = []
    if request.method == "POST":
        order = Order.objects.filter(pk=_int(p.get("order"))).first()
        est = _int(p.get("est_other")) or _int(p.get("est"))
        issue = (p.get("issue_other", "").strip() or p.get("issue", "").strip())[:200]
        fixer = TeamMember.objects.filter(pk=_int(p.get("repaired_by")), user__is_active=True).first()
        outside = p.get("repair_outside", "").strip()[:80]
        if status in ("running", "setup") and not order:
            errors.append("Pick the job – or tap “＋ New job” if it isn't in the list.")
        if status == "setup" and not est:
            errors.append("How long will the setup take? Tap an estimate.")
        if status == "setup" and est > 24 * 60:
            errors.append("A setup estimate can be at most 24 hours.")
        if status == "maintenance" and not issue:
            errors.append("Write what the problem is.")
        if status == "maintenance" and not (fixer or outside):
            errors.append("Pick who is repairing it (or type an outside mechanic's name).")
        if not errors:
            fields = {"note": p.get("note", "").strip()[:200], "issue": issue if status in ("idle", "maintenance") else ""}
            if status == "setup":
                fields["est_minutes"] = est
            if status == "maintenance":
                fields.update(repaired_by=None if outside else fixer, repaired_by_name=outside)
            set_machine_status(m, status, order=order, by=request.member, fix_note=p.get("fix_note", "").strip(), **fields)
            return _done(order, f"{m.name}: {ui['label']}" + (f" · {order.job_no}" if order else ""))

    jobs = Order.objects.filter(ACTIVE).select_related("customer").order_by("-priority", "job_no")
    pre = _int(request.GET.get("job")) or (m.current_order_id if status in ("running", "setup") else None)
    return render(request, "erp/kiosk/machine_set.html", {
        "a": ACTIONS["machine_status"], "kiosk": True, "m": m, "status": status, "ui": ui, "cur": cur,
        "jobs": jobs if status in ("running", "setup") else [], "job_pre": _int(p.get("order")) or pre,
        "errors": errors, "post": p if errors else {}, "team": _team(), "me": request.member,
        "issues": MachineLog.REPAIR_ISSUES if status == "maintenance" else MachineLog.IDLE_REASONS,
        "setup_minutes": [(n, duration_label(timedelta(minutes=n))) for n in MachineLog.SETUP_MINUTES], "can_new": request.member.has("new_order"),
        "statuses": MACHINE_STATUS_UI,
    })


@require(kiosk=True)
def kiosk_done(request):
    o = Order.objects.filter(pk=_int(request.GET.get("job"))).first()
    return render(request, "erp/kiosk/done.html", {"o": o, "msg": request.GET.get("msg", "Saved"), "kiosk": True})
