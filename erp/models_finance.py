"""Accounts & billing: invoices, partial payments, daily expenses, cash/bank ledgers.

Money in  = Payment (from a customer, optionally against one invoice) and Transfer in.
Money out = Expense, VendorPayment (see models_store) and Transfer out.
Customer balance = opening balance + issued invoices - payments.
"""
from decimal import ROUND_HALF_UP, Decimal

from django.db import models
from django.db.models import Sum
from django.utils import timezone

from .models import Customer, Order, TeamMember

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def _sum(qs, field="amount"):
    return qs.aggregate(s=Sum(field))["s"] or ZERO


def _number(model, field, prefix, width=4):
    from .numbering import next_number
    return next_number(model, field, prefix, width)


def _ym(d):
    return d.strftime("%y%m-")


FACTORY_ADDRESS = "1D3, ST9, Sector 16B, Federal B Area, Block 22, North Karachi Industrial Area"


class BusinessProfile(models.Model):
    """One row: what is printed at the top and bottom of invoices."""
    name = models.CharField(max_length=120, default="Mehran Prints")
    tagline = models.CharField(max_length=120, default="All kind of fabric printing", blank=True)
    address = models.CharField(max_length=200, blank=True, default=FACTORY_ADDRESS)
    city = models.CharField(max_length=60, blank=True, default="Karachi")
    phone = models.CharField("Contact / WhatsApp", max_length=40, blank=True, default="+92 312 2211828")
    email = models.CharField(max_length=120, blank=True, default="prints.mehran@gmail.com")
    ntn = models.CharField("NTN", max_length=30, blank=True)
    strn = models.CharField("Sales tax reg. no. (STRN)", max_length=30, blank=True)
    default_tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=ZERO)
    payment_days = models.PositiveIntegerField(default=30, help_text="Invoice due date = invoice date + these days")
    invoice_terms = models.TextField(blank=True, default="Payment due within 30 days of invoice date.\n"
                                                         "Please quote the invoice number with your payment.")
    invoice_footer = models.CharField(max_length=200, blank=True, default="Thank you for your business!")
    quotation_note = models.CharField(max_length=200, blank=True, default="Please send the PO at prints.mehran@gmail.com",
                                      help_text="Printed as a note at the bottom of every quotation")

    @property
    def full_address(self):
        """Address for the footer band: adds the city and country when the address doesn't already say them."""
        address = self.address.strip().rstrip(".,")
        if not address:
            return ""
        parts = [p.strip() for p in address.split(",")]
        for extra in (self.city.strip(), "Pakistan"):
            # add it unless the address already ends with it ("North Karachi Industrial Area" still gets ", Karachi")
            if extra and extra.lower() not in (p.lower() for p in parts[-2:]):
                parts.append(extra)
        return ", ".join(p for p in parts if p) + "."

    @property
    def whatsapp_link(self):
        digits = "".join(ch for ch in self.phone if ch.isdigit())
        if digits.startswith("0"):
            digits = "92" + digits[1:]
        return f"https://wa.me/{digits}" if len(digits) >= 10 else ""

    def __str__(self):
        return self.name

    @classmethod
    def get(cls):
        return cls.objects.get_or_create(pk=1)[0]


class MoneyAccount(models.Model):
    """Cash box, bank account or mobile wallet. Bank accounts can be printed on invoices."""
    KINDS = [("cash", "Cash"), ("bank", "Bank account"), ("wallet", "Mobile wallet")]
    name = models.CharField(max_length=80, help_text="Short name, e.g. Cash in hand, Meezan current")
    kind = models.CharField(max_length=10, choices=KINDS, default="bank")
    bank_name = models.CharField(max_length=80, blank=True)
    account_title = models.CharField(max_length=120, blank=True)
    account_number = models.CharField(max_length=40, blank=True)
    iban = models.CharField("IBAN", max_length=40, blank=True)
    branch = models.CharField(max_length=120, blank=True)
    swift = models.CharField("SWIFT / BIC", max_length=20, blank=True)
    opening_balance = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    opening_date = models.DateField(default=timezone.localdate)
    show_on_invoice = models.BooleanField(default=False, help_text="Print these bank details on invoices")
    qr_image = models.ImageField(upload_to="bank_qr/", blank=True,
                                 help_text="QR from your bank app (e.g. Raast). Printed on invoices as is.")
    auto_qr = models.BooleanField(default=True, help_text="No QR uploaded? Print a QR with the bank details instead")
    color = models.CharField(max_length=9, default="#2f8cff")
    active = models.BooleanField(default=True)
    sort = models.PositiveSmallIntegerField(default=10)

    class Meta:
        ordering = ["sort", "name"]

    def __str__(self):
        return self.name

    @property
    def icon(self):
        return {"cash": "money-bag", "wallet": "mobile-phone"}.get(self.kind, "bank")

    def movements(self, start=None, end=None):
        """(money in, money out) between two dates, inclusive."""
        def rng(qs):
            if start:
                qs = qs.filter(date__gte=start)
            if end:
                qs = qs.filter(date__lte=end)
            return qs
        money_in = _sum(rng(self.payments.all())) + _sum(rng(self.transfers_in.all()))
        money_out = (_sum(rng(self.expenses.all())) + _sum(rng(self.transfers_out.all()))
                     + _sum(rng(self.vendor_payments.all())))
        return money_in, money_out

    def balance(self, as_of=None):
        i, o = self.movements(end=as_of)
        return self.opening_balance + i - o

    @property
    def current_balance(self):
        return self.balance()

    def qr_text(self, invoice=None):
        lines = [f"Pay to: {self.account_title or self.name}", f"Bank: {self.bank_name}"]
        if self.iban:
            lines.append(f"IBAN: {self.iban}")
        if self.account_number:
            lines.append(f"A/C: {self.account_number}")
        if invoice is not None:
            lines += [f"Amount: PKR {invoice.balance:,.2f}", f"Ref: {invoice.invoice_no or 'Invoice'}"]
        return "\n".join(lines)


class ExpenseCategory(models.Model):
    name = models.CharField(max_length=60, unique=True)
    urdu = models.CharField(max_length=60, blank=True)
    icon = models.CharField(max_length=40, default="money-with-wings", help_text="Icon in static/erp/icons/color")
    color = models.CharField(max_length=9, default="#ff8a3d")
    active = models.BooleanField(default=True)
    sort = models.PositiveSmallIntegerField(default=10)

    class Meta:
        ordering = ["sort", "name"]
        verbose_name_plural = "expense categories"

    def __str__(self):
        return self.name


class Expense(models.Model):
    expense_no = models.CharField(max_length=20, unique=True, editable=False)
    date = models.DateField(default=timezone.localdate)
    category = models.ForeignKey(ExpenseCategory, on_delete=models.PROTECT, related_name="expenses")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    account = models.ForeignKey(MoneyAccount, on_delete=models.PROTECT, related_name="expenses",
                                verbose_name="Paid from")
    paid_to = models.CharField(max_length=120, blank=True, help_text="Shop, vendor or person")
    description = models.CharField(max_length=200, blank=True)
    receipt = models.ImageField(upload_to="receipts/", blank=True)
    order = models.ForeignKey(Order, null=True, blank=True, on_delete=models.SET_NULL, related_name="expenses",
                              help_text="Optional: job this was spent on")
    member = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                               verbose_name="Spent by")
    entered_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return f"{self.expense_no} · {self.category} · {self.amount}"

    def save(self, *args, **kwargs):
        if not self.expense_no:
            self.expense_no = _number(Expense, "expense_no", "EXP-" + _ym(self.date))
        super().save(*args, **kwargs)


class Transfer(models.Model):
    """Money moved between your own accounts, e.g. cash deposited in the bank."""
    transfer_no = models.CharField(max_length=20, unique=True, editable=False)
    date = models.DateField(default=timezone.localdate)
    from_account = models.ForeignKey(MoneyAccount, on_delete=models.PROTECT, related_name="transfers_out")
    to_account = models.ForeignKey(MoneyAccount, on_delete=models.PROTECT, related_name="transfers_in")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    note = models.CharField(max_length=200, blank=True)
    member = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    entered_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-date", "-created_at"]

    def save(self, *args, **kwargs):
        if not self.transfer_no:
            self.transfer_no = _number(Transfer, "transfer_no", "TRF-" + _ym(self.date))
        super().save(*args, **kwargs)


class Invoice(models.Model):
    STATUS = [("draft", "Draft"), ("issued", "Issued"), ("void", "Void")]
    invoice_no = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="invoices")
    date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="draft")
    po_ref = models.CharField("Customer PO / ref", max_length=80, blank=True)
    discount = models.DecimalField(max_digits=14, decimal_places=2, default=ZERO)
    tax_rate = models.DecimalField("Sales tax %", max_digits=5, decimal_places=2, default=ZERO)
    notes = models.TextField(blank=True)
    terms = models.TextField(blank=True)
    bank_account = models.ForeignKey(MoneyAccount, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="+", verbose_name="Bank details to print")
    void_reason = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)
    issued_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return self.invoice_no or f"Draft #{self.pk}"

    @property
    def number(self):
        return self.invoice_no or "DRAFT"

    def issue(self):
        if not self.invoice_no:
            self.invoice_no = _number(Invoice, "invoice_no", "INV-" + _ym(self.date))
        self.status, self.issued_at = "issued", timezone.now()

    # ---- money (lines are prefetched on list pages; fall back to queries)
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
        return self.total - self.paid if self.status == "issued" else ZERO

    @property
    def is_overdue(self):
        return self.status == "issued" and self.balance > 0 and self.due_date and self.due_date < timezone.localdate()

    @property
    def days_overdue(self):
        return (timezone.localdate() - self.due_date).days if self.is_overdue else 0

    @property
    def state(self):
        """draft · void · paid · partial · overdue · unpaid"""
        if self.status != "issued":
            return self.status
        if self.balance <= 0:
            return "paid"
        if self.is_overdue:
            return "overdue"
        return "partial" if self.paid > 0 else "unpaid"

    @property
    def state_label(self):
        return {"draft": "Draft", "void": "Void", "paid": "Paid", "partial": "Part paid", "overdue": "Overdue",
                "unpaid": "Unpaid"}[self.state]


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    order = models.ForeignKey(Order, null=True, blank=True, on_delete=models.SET_NULL, related_name="invoice_lines")
    description = models.CharField(max_length=200)
    detail = models.CharField(max_length=200, blank=True)
    qty = models.PositiveIntegerField(default=1)
    rate = models.DecimalField(max_digits=12, decimal_places=2, default=ZERO)
    sort = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort", "pk"]

    @property
    def amount(self):
        return (self.rate * self.qty).quantize(CENT, ROUND_HALF_UP)


class Payment(models.Model):
    METHODS = [("cash", "Cash"), ("bank", "Bank transfer"), ("cheque", "Cheque"), ("online", "Raast / online"),
               ("other", "Other")]
    receipt_no = models.CharField(max_length=20, unique=True, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="payments")
    invoice = models.ForeignKey(Invoice, null=True, blank=True, on_delete=models.PROTECT, related_name="payments",
                                help_text="Blank = advance / on account")
    date = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=10, choices=METHODS, default="bank")
    account = models.ForeignKey(MoneyAccount, on_delete=models.PROTECT, related_name="payments",
                                verbose_name="Received into")
    reference = models.CharField(max_length=80, blank=True, help_text="Cheque no. / transaction id")
    notes = models.CharField(max_length=200, blank=True)
    member = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                               verbose_name="Received by")
    entered_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return f"{self.receipt_no} · {self.customer} · {self.amount}"

    def save(self, *args, **kwargs):
        if not self.receipt_no:
            self.receipt_no = _number(Payment, "receipt_no", "RCP-" + _ym(self.date))
        super().save(*args, **kwargs)


def customer_balance(customer):
    inv = Invoice.objects.filter(customer=customer, status="issued").prefetch_related("lines")
    billed = sum((i.total for i in inv), ZERO)
    return customer.opening_balance + billed - _sum(customer.payments.all())


def customer_ledger(customer, start=None, end=None):
    """Rows with running balance. Debit = we billed them, credit = they paid."""
    events = []
    for i in Invoice.objects.filter(customer=customer, status="issued").prefetch_related("lines", "payments"):
        events.append((i.date, 0, i.issued_at or i.created_at, "invoice", i, i.total, ZERO))
    for p in customer.payments.select_related("invoice", "account"):
        events.append((p.date, 1, p.created_at, "payment", p, ZERO, p.amount))
    # same day: bills first, then money received, so the running balance never dips oddly
    events.sort(key=lambda e: (e[0], e[1], e[2], e[4].pk))
    bal = customer.opening_balance
    opening, rows = bal, []
    for d, _, _, kind, obj, dr, cr in events:
        if start and d < start:
            bal += dr - cr
            opening = bal
            continue
        if end and d > end:
            break
        bal += dr - cr
        rows.append({"date": d, "kind": kind, "obj": obj, "debit": dr, "credit": cr, "balance": bal})
    return opening, rows, bal
