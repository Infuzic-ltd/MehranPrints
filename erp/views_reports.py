"""Reports: production, stock (customer goods), samples, raw material. Every report has a from/to date
range (calendar pickers + quick chips), prints cleanly and downloads as CSV."""
import csv
from collections import defaultdict
from datetime import datetime, time, timedelta

from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from .access import require
from .helpers import to_date
from .models import Delivery, Machine, MachineLog, Order, ProductionRun, SampleRound, StockLot, duration_label
from .models_finance import ZERO
from .models_store import QZERO, Material, MaterialIssue, ReceiptLine, attach_stock, qfmt
from .views_store import KIND_ORDER, can_money

QUICK = [("today", "Today"), ("yesterday", "Yesterday"), ("week", "This week"), ("month", "This month"),
         ("last_month", "Last month"), ("30d", "Last 30 days")]


def _period(request):
    """Quick chip or explicit start/end (calendar). Default: this month."""
    today = timezone.localdate()
    q = request.GET.get("period", "")
    start, end = to_date(request.GET.get("start")), to_date(request.GET.get("end"))
    if q == "today":
        start = end = today
    elif q == "yesterday":
        start = end = today - timedelta(days=1)
    elif q == "week":
        start, end = today - timedelta(days=today.weekday()), today
    elif q == "last_month":
        end = today.replace(day=1) - timedelta(days=1)
        start = end.replace(day=1)
    elif q == "30d":
        start, end = today - timedelta(days=29), today
    elif q == "month" or not (start or end):
        q, start, end = "month", today.replace(day=1), today
    else:
        q = "custom"
    start, end = start or end, end or start
    if start > end:
        start, end = end, start
    return start, end, q


def _ctx(request, report, title, urdu, **kw):
    start, end, q = kw.pop("range")
    return dict(kw, report=report, title=title, urdu=urdu, start=start, end=end, quick=QUICK, period=q,
                days=(end - start).days + 1, today=timezone.localdate(), reports=REPORTS,
                printing=request.GET.get("print") == "1")


def _csv(name, start, end, header, rows):
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{name}-{start:%Y%m%d}-{end:%Y%m%d}.csv"'
    resp.write("\ufeff")  # Excel opens UTF-8 (Urdu, Rs) correctly with a BOM
    w = csv.writer(resp)
    w.writerow(header)
    w.writerows(rows)
    return resp


def _bars(per_day, start, end):
    """Daily bars for the chart; weeks when the range is long."""
    days = (end - start).days + 1
    if days <= 45:
        buckets = [(start + timedelta(days=i), start + timedelta(days=i)) for i in range(days)]
    else:
        first = start - timedelta(days=start.weekday())
        buckets, d = [], first
        while d <= end:
            buckets.append((max(d, start), min(d + timedelta(days=6), end)))
            d += timedelta(days=7)
    vals = [sum(v for k, v in per_day.items() if a <= k <= b) for a, b in buckets]
    raw = max(vals + [1])
    step = 1000 if raw > 1000 else 100 if raw > 100 else 10
    peak = -(-raw // step) * step  # round up to a tidy axis value
    return [{"day": a, "to": b, "qty": v, "h": round(v * 100 / peak)} for (a, b), v in zip(buckets, vals)], peak, days > 45


REPORTS = [
    ("report_production", "Production", "پروڈکشن", "production", "Pieces, hours and speed by machine, operator and job"),
    ("report_stock", "Stock", "اسٹاک", "stock", "Customer goods received, printed, delivered and on the floor"),
    ("report_samples", "Samples", "سیمپل", "tshirt", "Rounds sent, approvals, resamples and turnaround"),
    ("report_materials", "Raw material", "کچا مال", "test-tube", "Opening, received, issued and closing stock"),
    ("report_machines", "Machines", "مشینیں", "machine", "Running, setup, idle and repair time · breakdowns · full status history"),
]


@require("reports")
def reports_home(request):
    return render(request, "erp/reports/home.html", {"reports": REPORTS, "today": timezone.localdate()})


# ==========================================================================
@require("reports")
def production_report(request):
    start, end, q = _period(request)
    runs = list(ProductionRun.objects.filter(ended_at__date__gte=start, ended_at__date__lte=end)
                .select_related("machine", "operator", "order", "order__customer").order_by("ended_at"))
    if request.GET.get("format") == "csv":
        return _csv("production", start, end,
                    ["Finished", "Started", "Hours", "Machine", "Operator", "Job", "Design", "Customer", "Printed",
                     "Rejected", "Pcs/hour"],
                    [[timezone.localtime(r.ended_at).strftime("%Y-%m-%d %H:%M"),
                      timezone.localtime(r.started_at).strftime("%Y-%m-%d %H:%M") if r.started_at else "",
                      round(r.duration.total_seconds() / 3600, 2) if r.duration else "", r.machine.name,
                      r.operator or "", r.order.job_no, r.order.design_name, r.order.customer.name, r.qty_printed,
                      r.qty_rejected, r.per_hour or ""] for r in runs])

    def group(key):
        g = defaultdict(lambda: {"pcs": 0, "rej": 0, "secs": 0, "timed_pcs": 0, "runs": 0})
        for r in runs:
            k = key(r)
            x = g[k]
            x["pcs"] += r.qty_printed
            x["rej"] += r.qty_rejected
            x["runs"] += 1
            if r.duration:
                x["secs"] += r.duration.total_seconds()
                x["timed_pcs"] += r.qty_printed
        out = []
        for k, x in g.items():
            x["key"] = k
            x["hours"] = duration_label(timedelta(seconds=x["secs"])) if x["secs"] else "–"
            x["per_hour"] = round(x["timed_pcs"] * 3600 / x["secs"]) if x["secs"] else None
            x["rej_pct"] = round(x["rej"] * 100 / (x["pcs"] + x["rej"]), 1) if x["pcs"] + x["rej"] else 0
            out.append(x)
        total_pcs = sum(x["pcs"] for x in out) or 1
        for x in out:
            x["share"] = round(x["pcs"] * 100 / total_pcs)
        return sorted(out, key=lambda x: -x["pcs"])

    per_day = defaultdict(int)
    for r in runs:
        per_day[timezone.localtime(r.ended_at).date()] += r.qty_printed
    bars, peak, weekly = _bars(per_day, start, end)
    tot = group(lambda r: "all")
    total = tot[0] if tot else {"pcs": 0, "rej": 0, "hours": "–", "per_hour": None, "rej_pct": 0, "runs": 0}
    return render(request, "erp/reports/production.html", _ctx(
        request, "report_production", "Production report", "پروڈکشن رپورٹ", range=(start, end, q),
        total=total, bars=bars, weekly=weekly, peak=peak, peak_half=peak // 2,
        best=max(bars, key=lambda b: b["qty"]) if bars else None,
        by_machine=group(lambda r: r.machine), by_operator=group(lambda r: r.operator or "Not recorded"),
        by_job=group(lambda r: r.order), jobs_count=len({r.order_id for r in runs}),
        active_days=len([d for d, v in per_day.items() if v])))


# ==========================================================================
@require("reports")
def stock_report(request):
    start, end, q = _period(request)
    lots = StockLot.objects.filter(received_at__date__gte=start, received_at__date__lte=end)
    dels = Delivery.objects.filter(kind="bulk", created_at__date__gte=start, created_at__date__lte=end)
    runs = ProductionRun.objects.filter(ended_at__date__gte=start, ended_at__date__lte=end)
    in_period = {"received": dict(lots.values_list("order").annotate(s=Sum("qty"))),
                 "delivered": dict(dels.values_list("order").annotate(s=Sum("qty"))),
                 "printed": dict(runs.values_list("order").annotate(s=Sum("qty_printed")))}
    touched = set().union(*[set(v) for v in in_period.values()])
    jobs = (Order.objects.filter(pk__in=touched) | Order.objects.filter(lots__isnull=False).exclude(stage="delivered"))
    rows = []
    for o in jobs.distinct().select_related("customer", "product_type").order_by("job_no"):
        rec, pr, rej, dl = o.received_qty, o.printed_qty, o.rejected_qty, o.delivered_qty
        rows.append({"o": o, "ordered": o.quantity, "received": rec, "printed": pr, "rejected": rej, "delivered": dl,
                     "on_floor": max(rec - pr - rej, 0), "to_dispatch": max(pr - dl, 0),
                     "p_received": in_period["received"].get(o.pk, 0), "p_printed": in_period["printed"].get(o.pk, 0),
                     "p_delivered": in_period["delivered"].get(o.pk, 0)})
    if request.GET.get("format") == "csv":
        return _csv("stock", start, end,
                    ["Job", "Design", "Customer", "Product", "Stage", "Ordered", "Received (all)", "Printed (all)",
                     "Rejected (all)", "Delivered (all)", "Unprinted on floor", "Printed, not delivered",
                     "Received in period", "Printed in period", "Delivered in period"],
                    [[r["o"].job_no, r["o"].design_name, r["o"].customer.name, r["o"].product_type,
                      r["o"].stage_meta["label"], r["ordered"], r["received"], r["printed"], r["rejected"],
                      r["delivered"], r["on_floor"], r["to_dispatch"], r["p_received"], r["p_printed"],
                      r["p_delivered"]] for r in rows])
    return render(request, "erp/reports/stock.html", _ctx(
        request, "report_stock", "Stock report", "اسٹاک رپورٹ", range=(start, end, q), rows=rows,
        sum={k: sum(r[k] for r in rows) for k in ("on_floor", "to_dispatch", "p_received", "p_printed", "p_delivered")},
        lots=lots.select_related("order", "order__customer").order_by("-received_at")[:50],
        lot_count=lots.count()))


# ==========================================================================
@require("reports")
def samples_report(request):
    start, end, q = _period(request)
    rounds = list(SampleRound.objects.filter(created_at__date__gte=start, created_at__date__lte=end)
                  .select_related("order", "order__customer", "press").order_by("created_at"))
    decided = list(SampleRound.objects.filter(decided_at__date__gte=start, decided_at__date__lte=end)
                   .select_related("order", "order__customer"))
    if request.GET.get("format") == "csv":
        return _csv("samples", start, end,
                    ["Printed", "Job", "Design", "Customer", "Round", "Press", "Pieces", "Dispatched", "Decision",
                     "Decided", "Days to decision", "Comments"],
                    [[timezone.localtime(s.created_at).strftime("%Y-%m-%d"), s.order.job_no, s.order.design_name,
                      s.order.customer.name, s.round_no, s.press or "", s.pieces,
                      timezone.localtime(s.dispatched_at).strftime("%Y-%m-%d") if s.dispatched_at else "",
                      s.get_status_display(), timezone.localtime(s.decided_at).strftime("%Y-%m-%d") if s.decided_at else "",
                      _days(s) if s.decided_at else "", s.comments] for s in rounds])
    per_cust = defaultdict(lambda: {"sent": 0, "approved": 0, "resample": 0, "pending": 0, "days": []})
    for s in rounds:
        c = per_cust[s.order.customer]
        c["sent"] += 1
        c[s.status] += 1
    for s in decided:
        if s.status == "approved":
            per_cust[s.order.customer]["days"].append(_days(s))
    customers = []
    for c, x in per_cust.items():
        x["customer"] = c
        x["avg_days"] = round(sum(x["days"]) / len(x["days"]), 1) if x["days"] else None
        x["first_time"] = None
        customers.append(x)
    customers.sort(key=lambda x: -x["sent"])
    approved = [s for s in decided if s.status == "approved"]
    first_time = len([s for s in approved if s.round_no == 1])
    waiting = (SampleRound.objects.filter(status="pending", dispatched_at__isnull=False)
               .select_related("order", "order__customer").order_by("dispatched_at"))
    return render(request, "erp/reports/samples.html", _ctx(
        request, "report_samples", "Samples report", "سیمپل رپورٹ", range=(start, end, q), rounds=rounds,
        customers=customers, waiting=waiting, now=timezone.now(),
        kpi={"sent": len(rounds), "pieces": sum(s.pieces for s in rounds), "approved": len(approved),
             "resample": len([s for s in decided if s.status == "resample"]), "waiting": waiting.count(),
             "first_time_pct": round(first_time * 100 / len(approved)) if approved else None,
             "avg_days": round(sum(_days(s) for s in approved) / len(approved), 1) if approved else None}))


def _days(s):
    since = s.dispatched_at or s.created_at
    return round((s.decided_at - since).total_seconds() / 86400, 1)


# ==========================================================================
@require("reports")
def materials_report(request):
    start, end, q = _period(request)
    money = can_money(request.member)
    mats = attach_stock(Material.objects.all())  # closing = everything up to today; we rewind below
    rec_before = dict(ReceiptLine.objects.filter(receipt__date__lt=start).values_list("material").annotate(s=Sum("qty")))
    iss_before = dict(MaterialIssue.objects.filter(date__lt=start).values_list("material").annotate(s=Sum("qty")))
    rec_in = ReceiptLine.objects.filter(receipt__date__gte=start, receipt__date__lte=end).select_related("receipt")
    iss_in = MaterialIssue.objects.filter(date__gte=start, date__lte=end).select_related("order", "order__customer", "material")
    r_qty, r_val, i_qty, i_val = defaultdict(lambda: QZERO), defaultdict(lambda: ZERO), defaultdict(lambda: QZERO), defaultdict(lambda: ZERO)
    for l in rec_in:
        r_qty[l.material_id] += l.qty
        r_val[l.material_id] += l.amount
    issues = list(iss_in)
    for i in issues:
        i_qty[i.material_id] += i.qty
        i_val[i.material_id] += i.cost
    rows = []
    for m in mats:
        opening = m.opening_qty + (rec_before.get(m.pk) or QZERO) - (iss_before.get(m.pk) or QZERO)
        closing = opening + r_qty[m.pk] - i_qty[m.pk]
        if not (m.active or opening or r_qty[m.pk] or i_qty[m.pk]):
            continue
        avg = m.avg_cost(end) if money else None
        rows.append({"m": m, "opening": opening, "received": r_qty[m.pk], "issued": i_qty[m.pk], "closing": closing,
                     "rec_value": r_val[m.pk], "iss_value": i_val[m.pk], "avg": avg,
                     "value": (max(closing, QZERO) * avg).quantize(ZERO) if money else None,
                     "low": m.min_stock > 0 and closing <= m.min_stock})
    rows.sort(key=lambda r: (KIND_ORDER.index(r["m"].kind), r["m"].sort, r["m"].name))
    if request.GET.get("format") == "csv":
        head = ["Material", "Kind", "Unit", "Opening", "Received", "Issued", "Closing"]
        if money:
            head += ["Received value", "Issued cost", "Avg cost", "Closing value"]
        out = []
        for r in rows:
            line = [r["m"].name, r["m"].get_kind_display(), r["m"].get_unit_display(), qfmt(r["opening"]),
                    qfmt(r["received"]), qfmt(r["issued"]), qfmt(r["closing"])]
            if money:
                line += [r["rec_value"], r["iss_value"], r["avg"], r["value"]]
            out.append(line)
        return _csv("raw-material", start, end, head, out)
    by_job = defaultdict(lambda: {"cost": ZERO, "lines": 0})
    for i in issues:
        if i.order:
            by_job[i.order]["cost"] += i.cost
            by_job[i.order]["lines"] += 1
    by_kind = defaultdict(lambda: {"qty": 0, "cost": ZERO})
    for i in issues:
        by_kind[i.material.kind]["cost"] += i.cost
        by_kind[i.material.kind]["qty"] += 1
    return render(request, "erp/reports/materials.html", _ctx(
        request, "report_materials", "Raw material report", "کچے مال کی رپورٹ", range=(start, end, q), rows=rows,
        money=money, by_job=sorted(by_job.items(), key=lambda kv: -kv[1]["cost"])[:15],
        by_kind=[dict(Material.KIND_META[k], **v) for k, v in sorted(by_kind.items(), key=lambda kv: -kv[1]["cost"])],
        tot={"rec_value": sum((r["rec_value"] for r in rows), ZERO), "iss_value": sum((r["iss_value"] for r in rows), ZERO),
             "value": sum((r["value"] or ZERO for r in rows), ZERO), "low": len([r for r in rows if r["low"]]),
             "issues": len(issues), "receipts": len({l.receipt_id for l in rec_in})}))


# ==========================================================================
STATUS_ORDER = [("running", "Running", "var(--green)"), ("setup", "Setup", "var(--amber)"), ("idle", "Idle", "var(--slate)"),
                ("maintenance", "Repair", "var(--red)")]


def _hours(secs):
    return duration_label(timedelta(seconds=secs)) if secs >= 60 else "–"


@require("reports")
def machines_report(request):
    start, end, q = _period(request)
    tz, now = timezone.get_current_timezone(), timezone.now()
    a = datetime.combine(start, time.min, tz)
    b = min(datetime.combine(end + timedelta(days=1), time.min, tz), now)
    machines = list(Machine.objects.all())
    sel = next((m for m in machines if str(m.pk) == request.GET.get("machine", "")), None)
    logs = (MachineLog.objects.filter(started_at__lt=b).filter(Q(ended_at__isnull=True) | Q(ended_at__gt=a))
            .select_related("machine", "order", "order__customer", "member", "repaired_by", "ended_by")
            .order_by("-started_at"))
    runs = ProductionRun.objects.filter(ended_at__date__gte=start, ended_at__date__lte=end)
    if sel:
        logs, runs = logs.filter(machine=sel), runs.filter(machine=sel)
    logs = list(logs)

    if request.GET.get("format") == "csv":
        fmt = lambda d: timezone.localtime(d).strftime("%Y-%m-%d %H:%M") if d else ""
        return _csv("machine-log" + (f"-{sel.name}" if sel else ""), start, end,
                    ["Machine", "Status", "From", "To", "Hours", "Job", "Customer", "Setup estimate (min)", "Issue / reason",
                     "Repaired by", "What was fixed", "Note", "Changed by"],
                    [[g.machine.name, g.get_status_display(), fmt(g.started_at), fmt(g.ended_at) or "still on",
                      round(g.duration.total_seconds() / 3600, 2), g.order.job_no if g.order else "",
                      g.order.customer.name if g.order else "", g.est_minutes or "", g.issue, g.repairer, g.fix_note,
                      g.note, g.member or ""] for g in logs])

    rows = {m.pk: {"m": m, "secs": defaultdict(float), "breakdowns": 0, "repair_done": [], "setups": [], "pcs": 0,
                   "run_secs": 0} for m in machines if not sel or m == sel}
    for g in logs:
        r = rows.get(g.machine_id)
        if not r:
            continue
        s = max(g.started_at, a)
        e = min(g.ended_at or now, b)
        r["secs"][g.status] += max(0, (e - s).total_seconds())
        if g.status == "maintenance" and g.started_at >= a:
            r["breakdowns"] += 1
            if g.ended_at:
                r["repair_done"].append(g.duration.total_seconds())
        if g.status == "setup" and g.ended_at and g.started_at >= a:
            r["setups"].append(g)
    for run in runs:
        r = rows.get(run.machine_id)
        if r:
            r["pcs"] += run.qty_printed
            r["run_secs"] += run.duration.total_seconds() if run.duration else 0

    def finish(r):
        tracked = sum(r["secs"].values())
        r["tracked"] = tracked
        r["tracked_h"] = _hours(tracked)
        r["parts"] = [{"key": k, "label": lab, "color": c, "secs": r["secs"][k], "h": _hours(r["secs"][k]),
                       "pct": round(r["secs"][k] * 100 / tracked, 1) if tracked else 0} for k, lab, c in STATUS_ORDER]
        r["util"] = round(r["secs"]["running"] * 100 / tracked) if tracked else None
        r["avail"] = round((tracked - r["secs"]["maintenance"]) * 100 / tracked) if tracked else None
        r["mttr"] = _hours(sum(r["repair_done"]) / len(r["repair_done"])) if r["repair_done"] else "–"
        est = [g for g in r["setups"] if g.est_minutes]
        r["setup_n"] = len(r["setups"])
        r["setup_avg"] = _hours(sum(g.duration.total_seconds() for g in r["setups"]) / len(r["setups"])) if r["setups"] else "–"
        r["setup_late"] = len([g for g in est if g.setup_over and g.setup_over > 0])
        r["per_hour"] = round(r["pcs"] * 3600 / r["run_secs"]) if r["run_secs"] else None
        return r

    table = [finish(r) for r in rows.values()]
    tot = finish({"secs": defaultdict(float, {k: sum(r["secs"][k] for r in table) for k, *_ in STATUS_ORDER}),
                  "breakdowns": sum(r["breakdowns"] for r in table),
                  "repair_done": [x for r in table for x in r["repair_done"]],
                  "setups": [g for r in table for g in r["setups"]],
                  "pcs": sum(r["pcs"] for r in table), "run_secs": sum(r["run_secs"] for r in table)})
    repairs = [g for g in logs if g.status == "maintenance"]
    return render(request, "erp/reports/machines.html", _ctx(
        request, "report_machines", "Machine report" + (f" – {sel.name}" if sel else ""), "مشین رپورٹ", range=(start, end, q),
        machines=machines, sel=sel, table=table, tot=tot, repairs=repairs, logs=logs, statuses=STATUS_ORDER,
        extra_qs=f"&machine={sel.pk}" if sel else ""))
