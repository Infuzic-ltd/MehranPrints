"""Raw-material store, vendor bills (payables) and job costing.

Stock      = opening + received (GRN lines) − issued (to the floor / to a job).
Issue cost = qty × weighted average cost of everything priced so far (snapshot on the issue).
Vendor balance (what we owe) = opening + open bills − payments made.
Money out of a cash/bank account now also includes VendorPayment.
"""
from decimal import ROUND_HALF_UP, Decimal

from django.db import models
from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.utils import timezone

from .models import Machine, Order, TeamMember
from .models_finance import CENT, ZERO, Expense, InvoiceLine, MoneyAccount, Payment, _number, _ym

QZERO = Decimal("0.000")


def _qsum(qs, field="qty"):
    return qs.aggregate(s=Sum(field))["s"] or QZERO


def qfmt(q):
    """2.500 → '2.5', 10.000 → '10'."""
    return f"{Decimal(q or 0).normalize():f}"


# --------------------------------------------------------------------------
# Vendors
# --------------------------------------------------------------------------
class Vendor(models.Model):
    name = models.CharField(max_length=120, unique=True)
    contact_person = models.CharField(max_length=80, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    whatsapp = models.CharField(max_length=20, blank=True, help_text="International format, e.g. 923001234567")
    city = models.CharField(max_length=60, blank=True, default="Karachi")
    address = models.CharField(max_length=200, blank=True)
    ntn = models.CharField("NTN", max_length=30, blank=True)
    opening_balance = models.DecimalField("Opening balance (we owe)", max_digits=14, decimal_places=2, default=ZERO)
    payment_days = models.PositiveSmallIntegerField("Pay within (days)", default=30)
    color = models.CharField(max_length=9, default="#ff8c3a")
    active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def initials(self):
        return "".join(w[0] for w in self.name.split()[:2]).upper()


# --------------------------------------------------------------------------
# Materials & stock
# --------------------------------------------------------------------------
class Material(models.Model):
    KINDS = [
        # key,        label,                          urdu,                 icon
        ("ink",       "Ink / colour",                 "رنگ / انک",          "design"),
        ("chemical",  "Chemical / additive",          "کیمیکل",             "test-tube"),
        ("emulsion",  "Emulsion",                     "ایملشن",             "wave"),
        ("mesh",      "Mesh & frames",                "میش اور فریم",       "screens"),
        ("paper",     "Sublimation / transfer paper", "پیپر",               "sublimation"),
        ("film",      "Film / foil",                  "فلم / فوائل",        "heat"),
        ("packaging", "Packaging",                    "پیکنگ",              "stock"),
        ("spare",     "Spare parts",                  "پرزے",               "maintenance"),
        ("other",     "Other",                        "دیگر",               "clipboard"),
    ]
    KIND_META = {k: {"key": k, "label": l, "urdu": u, "icon": i} for k, l, u, i in KINDS}
    UNITS = [("kg", "kg"), ("litre", "litre"), ("piece", "piece"), ("roll", "roll"), ("metre", "metre"),
             ("sheet", "sheet"), ("packet", "packet"), ("box", "box")]
    name = models.CharField(max_length=100, unique=True)
    urdu = models.CharField(max_length=100, blank=True)
    kind = models.CharField(max_length=12, choices=[(k, l) for k, l, *_ in KINDS], default="ink")
    unit = models.CharField(max_length=10, choices=UNITS, default="kg")
    opening_qty = models.DecimalField("Opening stock", max_digits=12, decimal_places=3, default=QZERO)
    opening_rate = models.DecimalField("Opening rate", max_digits=12, decimal_places=2, default=ZERO)
    min_stock = models.DecimalField("Alert below", max_digits=12, decimal_places=3, default=QZERO)
    last_rate = models.DecimalField(max_digits=12, decimal_places=2, default=ZERO)
    active = models.BooleanField(default=True)
    sort = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["sort", "kind", "name"]

    def __str__(self):
        return self.name

    @property
    def meta(self):
        return self.KIND_META.get(self.kind, self.KIND_META["other"])

    @property
    def icon(self):
        return self.meta["icon"]

    # ---- stock (list pages call attach_stock() once instead of 2 queries per row)
    @property
    def received(self):
        if not hasattr(self, "_rec"):
            self._rec = _qsum(self.receipt_lines.all())
        return self._rec

    @property
    def issued(self):
        if not hasattr(self, "_iss"):
            self._iss = _qsum(self.issues.all())
        return self._iss

    @property
    def stock(self):
        return self.opening_qty + self.received - self.issued

    @property
    def is_low(self):
        return self.min_stock > 0 and self.stock <= self.min_stock

    def avg_cost(self, as_of=None):
        """Weighted average of the opening stock and every priced delivery up to as_of."""
        lines = self.receipt_lines.filter(rate__gt=0)
        if as_of:
            lines = lines.filter(receipt__date__lte=as_of)
        agg = lines.aggregate(q=Sum("qty"), v=Sum(ExpressionWrapper(F("qty") * F("rate"),
                                                                     output_field=DecimalField(max_digits=20, decimal_places=5))))
        qty, val = agg["q"] or QZERO, agg["v"] or Decimal(0)
        if self.opening_rate > 0 and self.opening_qty > 0:
            qty += self.opening_qty
            val += self.opening_qty * self.opening_rate
        if qty > 0:
            return (val / qty).quantize(CENT, ROUND_HALF_UP)
        return self.last_rate

    @property
    def stock_value(self):
        return (max(self.stock, QZERO) * self.avg_cost()).quantize(CENT, ROUND_HALF_UP)

    def recost_pending(self):
        """Issues made before any price was known get their cost once a bill sets the rate."""
        for iss in self.issues.filter(cost_pending=True):
            rate = self.avg_cost(iss.date)
            if rate > 0:
                iss.unit_cost, iss.cost_pending = rate, False
                iss.save(update_fields=["unit_cost", "cost_pending"])


def attach_stock(materials):
    """Fill received/issued on many materials with two queries."""
    materials = list(materials)
    ids = [m.pk for m in materials]
    rec = dict(ReceiptLine.objects.filter(material_id__in=ids).values_list("material").annotate(s=Sum("qty")))
    iss = dict(MaterialIssue.objects.filter(material_id__in=ids).values_list("material").annotate(s=Sum("qty")))
    for m in materials:
        m._rec, m._iss = rec.get(m.pk) or QZERO, iss.get(m.pk) or QZERO
    return materials


class MaterialReceipt(models.Model):
    """Goods received note (GRN): what a vendor delivered to the store."""
    grn_no = models.CharField(max_length=20, unique=True, editable=False)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT, related_name="receipts")
    date = models.DateField(default=timezone.localdate)
    vendor_challan = models.CharField("Their challan / slip no.", max_length=60, blank=True)
    slip_photo = models.ImageField(upload_to="grn/", blank=True)
    received_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    entered_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    notes = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return self.grn_no

    def save(self, *args, **kwargs):
        if not self.grn_no:
            self.grn_no = _number(MaterialReceipt, "grn_no", "GRN-" + _ym(self.date))
        super().save(*args, **kwargs)

    @property
    def total(self):
        return sum((l.amount for l in self.lines.all()), ZERO)

    @property
    def unpriced(self):
        return any(l.rate <= 0 for l in self.lines.all())

    @property
    def bill(self):
        line = VendorBillLine.objects.filter(receipt_line__receipt=self, bill__status="open").select_related("bill").first()
        return line.bill if line else None

    @property
    def is_billed(self):
        return self.bill is not None


class ReceiptLine(models.Model):
    receipt = models.ForeignKey(MaterialReceipt, on_delete=models.CASCADE, related_name="lines")
    material = models.ForeignKey(Material, on_delete=models.PROTECT, related_name="receipt_lines")
    qty = models.DecimalField(max_digits=12, decimal_places=3)
    rate = models.DecimalField(max_digits=12, decimal_places=2, default=ZERO, help_text="0 = not known yet")

    class Meta:
        ordering = ["pk"]

    @property
    def amount(self):
        return (self.qty * self.rate).quantize(CENT, ROUND_HALF_UP)


class MaterialIssue(models.Model):
    """Material taken out of the store – to the floor, a machine, or a job (job costing)."""
    issue_no = models.CharField(max_length=20, unique=True, editable=False)
    date = models.DateField(default=timezone.localdate)
    material = models.ForeignKey(Material, on_delete=models.PROTECT, related_name="issues")
    qty = models.DecimalField(max_digits=12, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=ZERO)
    cost_pending = models.BooleanField(default=False)
    order = models.ForeignKey(Order, null=True, blank=True, on_delete=models.SET_NULL, related_name="material_issues",
                              verbose_name="For job")
    machine = models.ForeignKey(Machine, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    member = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                               verbose_name="Issued by")
    entered_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return self.issue_no

    def save(self, *args, **kwargs):
        if not self.issue_no:
            self.issue_no = _number(MaterialIssue, "issue_no", "ISS-" + _ym(self.date))
        if not self.pk and not self.unit_cost:
            self.unit_cost = self.material.avg_cost(self.date)
            self.cost_pending = self.unit_cost <= 0
        super().save(*args, **kwargs)

    @property
    def cost(self):
        return (self.qty * self.unit_cost).quantize(CENT, ROUND_HALF_UP)


# --------------------------------------------------------------------------
# Vendor bills & payments
# --------------------------------------------------------------------------
class VendorBill(models.Model):
    STATUS = [("open", "Open"), ("void", "Void")]
    bill_no = models.CharField("Our ref", max_length=20, unique=True, editable=False)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT, related_name="bills")
    vendor_bill_no = models.CharField("Their bill no.", max_length=60, blank=True)
    date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=6, choices=STATUS, default="open")
    discount = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    tax_rate = models.DecimalField("Sales tax %", max_digits=5, decimal_places=2, default=ZERO)
    photo = models.ImageField("Bill photo", upload_to="vendor_bills/", blank=True)
    notes = models.CharField(max_length=200, blank=True)
    void_reason = models.CharField(max_length=200, blank=True)
    entered_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return self.bill_no

    def save(self, *args, **kwargs):
        if not self.bill_no:
            self.bill_no = _number(VendorBill, "bill_no", "VB-" + _ym(self.date))
        super().save(*args, **kwargs)

    @property
    def number(self):
        return self.bill_no

    @property
    def subtotal(self):
        return sum((l.amount for l in self.lines.all()), ZERO)

    @property
    def taxable(self):
        return max(self.subtotal - self.discount, ZERO)

    @property
    def tax(self):
        return (self.taxable * self.tax_rate / 100).quantize(CENT, ROUND_HALF_UP)

    @property
    def total(self):
        return self.taxable + self.tax

    @property
    def paid(self):
        return sum((p.amount for p in self.payments.all()), ZERO)

    @property
    def balance(self):
        return self.total - self.paid if self.status == "open" else ZERO

    @property
    def is_overdue(self):
        return self.status == "open" and self.balance > 0 and self.due_date and self.due_date < timezone.localdate()

    @property
    def days_overdue(self):
        return (timezone.localdate() - self.due_date).days if self.is_overdue else 0

    @property
    def state(self):
        """void · paid · partial · overdue · unpaid (same names as invoices, so the chips are shared)"""
        if self.status == "void":
            return "void"
        if self.balance <= 0:
            return "paid"
        if self.is_overdue:
            return "overdue"
        return "partial" if self.paid > 0 else "unpaid"

    @property
    def state_label(self):
        return {"void": "Void", "paid": "Paid", "partial": "Part paid", "overdue": "Overdue", "unpaid": "Unpaid"}[self.state]


class VendorBillLine(models.Model):
    bill = models.ForeignKey(VendorBill, on_delete=models.CASCADE, related_name="lines")
    receipt_line = models.ForeignKey(ReceiptLine, null=True, blank=True, on_delete=models.SET_NULL, related_name="bill_lines")
    material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    description = models.CharField(max_length=200)
    unit = models.CharField(max_length=10, blank=True)
    qty = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("1"))
    rate = models.DecimalField(max_digits=12, decimal_places=2, default=ZERO)
    sort = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort", "pk"]

    @property
    def amount(self):
        return (self.qty * self.rate).quantize(CENT, ROUND_HALF_UP)


class VendorPayment(models.Model):
    METHODS = Payment.METHODS
    payment_no = models.CharField(max_length=20, unique=True, editable=False)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT, related_name="payments")
    bill = models.ForeignKey(VendorBill, null=True, blank=True, on_delete=models.PROTECT, related_name="payments")
    date = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=10, choices=METHODS, default="bank")
    account = models.ForeignKey(MoneyAccount, on_delete=models.PROTECT, related_name="vendor_payments",
                                verbose_name="Paid from")
    reference = models.CharField("Cheque / transaction no.", max_length=80, blank=True)
    notes = models.CharField(max_length=200, blank=True)
    member = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                               verbose_name="Paid by")
    entered_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return f"{self.payment_no} · {self.vendor} · {self.amount}"

    def save(self, *args, **kwargs):
        if not self.payment_no:
            self.payment_no = _number(VendorPayment, "payment_no", "VP-" + _ym(self.date))
        super().save(*args, **kwargs)


def vendor_balance(vendor):
    bills = VendorBill.objects.filter(vendor=vendor, status="open").prefetch_related("lines")
    billed = sum((b.total for b in bills), ZERO)
    return vendor.opening_balance + billed - (vendor.payments.aggregate(s=Sum("amount"))["s"] or ZERO)


def vendor_ledger(vendor, start=None, end=None):
    """Running balance of what we owe. credit = billed to us, debit = we paid."""
    events = []
    for b in VendorBill.objects.filter(vendor=vendor, status="open").prefetch_related("lines", "payments"):
        events.append((b.date, 0, b.created_at, "bill", b, ZERO, b.total))
    for p in vendor.payments.select_related("bill", "account"):
        events.append((p.date, 1, p.created_at, "payment", p, p.amount, ZERO))
    events.sort(key=lambda e: (e[0], e[1], e[2], e[4].pk))
    bal = vendor.opening_balance
    opening, rows = bal, []
    for d, _, _, kind, obj, dr, cr in events:
        if start and d < start:
            bal += cr - dr
            opening = bal
            continue
        if end and d > end:
            break
        bal += cr - dr
        rows.append({"date": d, "kind": kind, "obj": obj, "debit": dr, "credit": cr, "balance": bal})
    return opening, rows, bal


def payables_total():
    total = sum((v.opening_balance for v in Vendor.objects.all()), ZERO)
    total += sum((b.total for b in VendorBill.objects.filter(status="open").prefetch_related("lines")), ZERO)
    return total - (VendorPayment.objects.aggregate(s=Sum("amount"))["s"] or ZERO)


# --------------------------------------------------------------------------
# Job costing
# --------------------------------------------------------------------------
COST_GROUPS = [("ink", "Inks & colours", "رنگ"), ("chemical", "Chemicals & emulsion", "کیمیکل"),
               ("other", "Other material", "دیگر سامان")]


def job_cost(order):
    issues = list(order.material_issues.select_related("material", "member", "machine").order_by("date", "created_at"))
    groups = {k: {"key": k, "label": l, "urdu": u, "total": ZERO} for k, l, u in COST_GROUPS}
    for i in issues:
        k = "ink" if i.material.kind == "ink" else "chemical" if i.material.kind in ("chemical", "emulsion") else "other"
        groups[k]["total"] += i.cost
    materials = sum((g["total"] for g in groups.values()), ZERO)
    expenses = list(Expense.objects.filter(order=order).select_related("category"))
    exp_total = sum((e.amount for e in expenses), ZERO)
    total = materials + exp_total
    billed = sum((l.amount for l in InvoiceLine.objects.filter(order=order, invoice__status="issued")), ZERO)
    printed = order.printed_qty
    return {
        "issues": issues, "groups": [g for g in groups.values() if g["total"]], "materials": materials,
        "expenses": expenses, "expenses_total": exp_total, "total": total,
        "pending": any(i.cost_pending for i in issues),
        "per_piece": (total / printed).quantize(CENT, ROUND_HALF_UP) if printed else None,
        "billed": billed, "margin": billed - total if billed else None,
        "margin_pct": round((billed - total) * 100 / billed) if billed else None,
    }
