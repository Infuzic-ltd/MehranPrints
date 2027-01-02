"""Mehran Prints ERP data model.

A *Job* (Order) flows through fixed stages. Some stages are "our court"
(we must act) and some are "customer's court" (we wait on the customer) –
that split drives the chase list on the dashboard.
"""
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from .numbering import next_number

# --------------------------------------------------------------------------
# Workflow definition (single source of truth for stages)
# --------------------------------------------------------------------------
STAGES = [
    # key,             label,                    urdu,                       icon,          owner
    ("design",          "Design",                 "ڈیزائن",                   "design",      "us"),
    ("screens",         "Screens",                "اسکرین",                   "screens",     "us"),
    ("wait_fabric",     "Awaiting Sample Fabric", "سیمپل کپڑے کا انتظار",     "fabric",      "customer"),
    ("sampling",        "Sampling",               "سیمپلنگ",                  "tshirt",      "us"),
    ("sample_dispatch", "Sample Dispatch",        "سیمپل روانگی",             "sample-send", "us"),
    ("wait_approval",   "Awaiting Approval",      "منظوری کا انتظار",          "waiting",     "customer"),
    ("wait_bulk",       "Awaiting Bulk Stock",    "بلک اسٹاک کا انتظار",      "stock",       "customer"),
    ("production",      "Production",             "پروڈکشن",                  "production",  "us"),
    ("qc",              "Quality Check",          "کوالٹی چیک",               "qc",          "us"),
    ("ready",           "Ready to Deliver",       "ڈلیوری کے لیے تیار",       "delivery",    "us"),
    ("delivered",       "Delivered",              "ڈلیور ہو گیا",             "done",        "done"),
]
STAGE_KEYS = [s[0] for s in STAGES]
STAGE_META = {
    k: {"key": k, "label": l, "urdu": u, "icon": i, "owner": o, "index": n}
    for n, (k, l, u, i, o) in enumerate(STAGES)
}
STAGE_CHOICES = [(s[0], s[1]) for s in STAGES]
CUSTOMER_STAGES = [k for k, *_, o in STAGES if o == "customer"]

# Named garment / fabric body colours offered as quick picks
BODY_COLORS = [
    ("Black", "#111111"), ("White", "#ffffff"), ("Navy", "#1f2a44"), ("Royal Blue", "#2952a3"),
    ("Sky Blue", "#7fb3e6"), ("Red", "#c62828"), ("Maroon", "#6d1b2b"), ("Bottle Green", "#1b5e3a"),
    ("Olive", "#6b6b2e"), ("Heather Grey", "#b5b8bd"), ("Charcoal", "#3c3f45"), ("Yellow", "#f6c744"),
    ("Orange", "#ef7d22"), ("Pink", "#f29bb7"), ("Purple", "#6a3d9a"), ("Beige", "#d9c7a5"),
]


# --------------------------------------------------------------------------
# Team & access
# --------------------------------------------------------------------------
class TeamMember(models.Model):
    """Profile attached to a Django user. Admins can do everything; everyone
    else only gets the features ticked when they were onboarded."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="member")
    full_name = models.CharField(max_length=80)
    role_title = models.CharField(max_length=40, blank=True, help_text="e.g. Machine Operator")
    phone = models.CharField(max_length=20, blank=True)
    color = models.CharField(max_length=9, default="#2f8cff")
    is_admin = models.BooleanField(default=False)
    features = models.JSONField(default=list, blank=True)
    pin_hash = models.CharField(max_length=128, blank=True)
    # Encrypted copies for the admin's "show" button (see erp/vault.py); sign-in uses the hashes.
    pin_sealed = models.TextField(blank=True, editable=False)
    password_sealed = models.TextField(blank=True, editable=False)
    created_by = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name

    @property
    def is_active(self):
        return self.user.is_active

    @property
    def initials(self):
        return "".join(w[0] for w in self.full_name.split()[:2]).upper()

    def has(self, feature):
        return self.is_admin or feature in self.features

    def set_pin(self, pin):
        from .vault import seal
        self.pin_hash = make_password(pin) if pin else ""
        self.pin_sealed = seal(pin)

    def record_password(self, password):
        """Call next to user.set_password() so an admin can look it up later."""
        from .vault import seal
        self.password_sealed = seal(password)

    @property
    def pin_plain(self):
        from .vault import unseal
        return unseal(self.pin_sealed)

    @property
    def password_plain(self):
        from .vault import unseal
        return unseal(self.password_sealed)

    def check_pin(self, pin):
        return bool(self.pin_hash) and check_password(pin, self.pin_hash)


# --------------------------------------------------------------------------
# Master data
# --------------------------------------------------------------------------
class Technique(models.Model):
    name = models.CharField(max_length=60, unique=True)
    icon = models.CharField(max_length=40, default="design", help_text="Icon name in static/erp/icons/color")
    color = models.CharField(max_length=9, default="#2f8cff")
    description = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class ProductType(models.Model):
    name = models.CharField(max_length=60, unique=True)
    icon = models.CharField(max_length=40, default="tshirt")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class Machine(models.Model):
    KIND_CHOICES = [
        ("screen", "Machine Screen Printing"),
        ("manual_press", "Manual Press (Sampling)"),
        ("heat_auto", "Heat Transfer – Automatic"),
        ("heat_manual", "Heat Transfer – Manual"),
        ("sublimation", "Sublimation"),
        ("table", "Table Printing"),
    ]
    STATUS_CHOICES = [
        ("running", "Running"),
        ("setup", "Setup / Changeover"),
        ("idle", "Idle"),
        ("maintenance", "Maintenance"),
    ]
    name = models.CharField(max_length=60)
    model_name = models.CharField("Model", max_length=80, blank=True)
    spec = models.CharField(max_length=40, blank=True, help_text="e.g. 12C / 10S (colours / stations)")
    kind = models.CharField(max_length=20, choices=KIND_CHOICES)
    technique = models.ForeignKey(Technique, null=True, blank=True, on_delete=models.SET_NULL)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="idle")
    current_order = models.ForeignKey("Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    target_per_shift = models.PositiveIntegerField(default=1500)
    sort = models.PositiveSmallIntegerField(default=0)
    status_since = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["sort", "name"]

    def __str__(self):
        return self.name

    @property
    def output_today(self):
        today = timezone.localdate()
        return self.runs.filter(ended_at__date=today).aggregate(s=Sum("qty_printed"))["s"] or 0

    @property
    def target_pct(self):
        return min(100, round(self.output_today * 100 / self.target_per_shift)) if self.target_per_shift else 0


class Customer(models.Model):
    name = models.CharField(max_length=120, unique=True)
    contact_person = models.CharField(max_length=80, blank=True)
    whatsapp = models.CharField(max_length=20, blank=True, help_text="International format, e.g. 923001234567")
    address = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=60, blank=True)
    buyer_market = models.CharField(max_length=60, blank=True, help_text="e.g. EU, USA")
    color = models.CharField(max_length=9, default="#2f8cff")
    opening_balance = models.DecimalField(max_digits=14, decimal_places=2, default=0,
                                          help_text="Amount they owed before using this system (negative = advance)")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def initials(self):
        return "".join(w[0] for w in self.name.split()[:2]).upper()


# --------------------------------------------------------------------------
# Jobs
# --------------------------------------------------------------------------
class Order(models.Model):
    PRIORITY_CHOICES = [("normal", "Normal"), ("urgent", "Urgent")]

    job_no = models.CharField(max_length=20, unique=True, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="orders")
    product_type = models.ForeignKey(ProductType, on_delete=models.PROTECT)
    technique = models.ForeignKey(Technique, on_delete=models.PROTECT)
    design_name = models.CharField(max_length=120)
    style_ref = models.CharField("Customer style / PO", max_length=60, blank=True)
    print_position = models.CharField(max_length=60, default="Front")
    quantity = models.PositiveIntegerField(help_text="Ordered pieces / metres")
    body_colors = models.JSONField(default=list, blank=True, help_text='[["Black", "#111111"], …]')
    artwork = models.ImageField(upload_to="artworks/", blank=True)
    due_date = models.DateField(null=True, blank=True)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="normal")
    stage = models.CharField(max_length=20, choices=STAGE_CHOICES, default="design")
    stage_changed_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)
    enquiry_item = models.ForeignKey("EnquiryItem", null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    created_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.job_no} · {self.design_name}"

    def save(self, *args, **kwargs):
        if not self.job_no:
            self.job_no = next_number(Order, "job_no", timezone.localdate().strftime("MP-%y%m-"), 3)
        super().save(*args, **kwargs)

    # ---- stage helpers -------------------------------------------------
    @property
    def stage_meta(self):
        return STAGE_META[self.stage]

    @property
    def waiting_on_customer(self):
        return self.stage_meta["owner"] == "customer"

    @property
    def days_in_stage(self):
        return (timezone.now() - self.stage_changed_at).days

    def move_to(self, stage, title, note="", qty=None, by=None, entered_by=None):
        prev = self.stage
        if stage != prev:
            self.stage = stage
            self.stage_changed_at = timezone.now()
            self.save(update_fields=["stage", "stage_changed_at"])
        Event.objects.create(order=self, title=title, note=note, qty=qty, member=by,
                             entered_by=entered_by or getattr(self, "_entered_by", None) or by,
                             stage_from=prev, stage_to=stage)

    def advance_to(self, stage, title, note="", qty=None, by=None, entered_by=None):
        """Like move_to, but never sends a job backwards: work entered out of order is logged
        on the job's timeline and the job stays where it is."""
        ahead = STAGE_KEYS.index(stage) > STAGE_KEYS.index(self.stage)
        self.move_to(stage if ahead else self.stage, title, note, qty, by, entered_by)

    # ---- quantities ----------------------------------------------------
    def _sum(self, qs, field):
        return qs.aggregate(s=Sum(field))["s"] or 0

    @property
    def received_qty(self):
        return self._sum(self.lots.all(), "qty")

    @property
    def printed_qty(self):
        return self._sum(self.runs.all(), "qty_printed")

    @property
    def rejected_qty(self):
        return self._sum(self.runs.all(), "qty_rejected")

    @property
    def delivered_qty(self):
        return self._sum(self.deliveries.filter(kind="bulk"), "qty")

    @property
    def progress_pct(self):
        return min(100, round(self.printed_qty * 100 / self.quantity)) if self.quantity else 0

    @property
    def colors(self):
        """Hex values of the body colours (used for swatches / thumbnails)."""
        return [c[1] for c in self.body_colors if len(c) == 2]

    @property
    def color_names(self):
        return ", ".join(c[0] for c in self.body_colors if len(c) == 2)

    @property
    def is_late(self):
        return bool(self.due_date and self.stage != "delivered" and self.due_date < timezone.localdate())

    @property
    def days_to_due(self):
        return (self.due_date - timezone.localdate()).days if self.due_date else None

    @property
    def days_late(self):
        return -self.days_to_due if self.is_late else 0


class Event(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    title = models.CharField(max_length=120)
    note = models.TextField(blank=True)
    qty = models.IntegerField(null=True, blank=True)
    stage_from = models.CharField(max_length=20, blank=True)
    stage_to = models.CharField(max_length=20, blank=True)
    member = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL,
                               help_text="Who did the work")
    entered_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                   help_text="Who typed it in (e.g. supervisor entering for an operator)")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    @property
    def stage_meta(self):
        return STAGE_META.get(self.stage_to)


class ScreenSet(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="screens")
    count = models.PositiveSmallIntegerField()
    mesh = models.CharField(max_length=20, blank=True, help_text="e.g. 43T, 77T")
    rack = models.CharField("Rack location", max_length=20, blank=True)
    created_at = models.DateTimeField(default=timezone.now)


class SampleRound(models.Model):
    STATUS = [("pending", "Awaiting decision"), ("approved", "Approved"), ("resample", "Resample")]
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="samples")
    round_no = models.PositiveSmallIntegerField(default=1)
    press = models.ForeignKey(Machine, null=True, blank=True, on_delete=models.SET_NULL)
    pieces = models.PositiveSmallIntegerField(default=3)
    status = models.CharField(max_length=10, choices=STATUS, default="pending")
    comments = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    dispatched_at = models.DateTimeField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["round_no"]


class StockLot(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lots")
    lot_no = models.PositiveSmallIntegerField(default=1)
    qty = models.PositiveIntegerField()
    received_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["lot_no"]


class ProductionRun(models.Model):
    """One stretch of printing on one machine: when it started, when it finished, how many pieces."""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="runs")
    machine = models.ForeignKey(Machine, on_delete=models.PROTECT, related_name="runs")
    qty_printed = models.PositiveIntegerField()
    qty_rejected = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(default=timezone.now, db_index=True)
    operator = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="runs")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-ended_at", "-created_at"]

    @property
    def duration(self):
        if self.started_at and self.ended_at and self.ended_at > self.started_at:
            return self.ended_at - self.started_at
        return None

    @property
    def duration_label(self):
        return duration_label(self.duration)

    @property
    def per_hour(self):
        d = self.duration
        return round(self.qty_printed * 3600 / d.total_seconds()) if d else None


def duration_label(td):
    if not td:
        return ""
    mins = int(td.total_seconds() // 60)
    h, m = divmod(mins, 60)
    return f"{h} h {m} min" if h and m else f"{h} h" if h else f"{m} min"


class MachineLog(models.Model):
    """One stretch of time a machine spent in one status – running a job, setting up, idle or under repair.
    Kept apart from ProductionRun (pieces); together they show how well each machine is used."""
    IDLE_REASONS = ["No job loaded", "Waiting for stock", "Waiting for screens", "No operator", "No power / load-shedding",
                    "Break / shift change"]
    REPAIR_ISSUES = ["Squeegee / flood bar", "Pallet / platen", "Motor / gearbox", "Electrical fault", "Air pressure",
                     "Flash / heater", "Belt / chain", "Screen clamp", "Indexing / registration"]
    SETUP_MINUTES = [15, 30, 45, 60, 90, 120]

    machine = models.ForeignKey(Machine, on_delete=models.CASCADE, related_name="logs")
    status = models.CharField(max_length=20, choices=Machine.STATUS_CHOICES)
    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    order = models.ForeignKey("Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="machine_logs")
    est_minutes = models.PositiveIntegerField("Estimated setup (min)", null=True, blank=True)
    issue = models.CharField(max_length=200, blank=True, help_text="Repair: what is wrong · Idle: why")
    repaired_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    repaired_by_name = models.CharField("Outside mechanic", max_length=80, blank=True)
    fix_note = models.CharField("What was fixed", max_length=200, blank=True)
    note = models.CharField(max_length=200, blank=True)
    member = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="machine_logs",
                               help_text="Who changed the status")
    ended_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.machine} · {self.get_status_display()} · {self.started_at:%Y-%m-%d %H:%M}"

    @property
    def duration(self):
        return (self.ended_at or timezone.now()) - self.started_at

    @property
    def duration_label(self):
        return duration_label(self.duration) or "0 min"

    @property
    def repairer(self):
        return str(self.repaired_by) if self.repaired_by else self.repaired_by_name

    @property
    def setup_late(self):
        return self.status == "setup" and bool(self.est_minutes) and self.duration.total_seconds() > self.est_minutes * 60

    @property
    def setup_over(self):
        """Minutes over (+) or under (−) the setup estimate, once the setup has ended."""
        if self.status != "setup" or not self.est_minutes or not self.ended_at:
            return None
        return round(self.duration.total_seconds() / 60) - self.est_minutes


def set_machine_status(machine, status, order=None, by=None, when=None, fix_note="", **fields):
    """Close the machine's open log and start a new one. Nothing new is logged if the machine is already in
    this status on the same job (e.g. a second production entry while it keeps running)."""
    when = when or timezone.now()
    order = order if status in ("running", "setup") else None
    cur = machine.logs.filter(ended_at__isnull=True).order_by("-started_at").first()
    if cur and cur.status == status and cur.order_id == (order.pk if order else None) and not any(fields.values()):
        return cur
    if cur:
        cur.ended_at, cur.ended_by = max(when, cur.started_at), by
        if fix_note:
            cur.fix_note = fix_note[:200]
        cur.save(update_fields=["ended_at", "ended_by", "fix_note"])
    log = MachineLog.objects.create(machine=machine, status=status, started_at=when, order=order, member=by, **fields)
    machine.status, machine.status_since, machine.current_order = status, when, order
    machine.save(update_fields=["status", "status_since", "current_order"])
    if order:
        title = (f"Setting up on {machine.name}" + (f" · est. {log.est_minutes} min" if log.est_minutes else "")
                 if status == "setup" else f"Running on {machine.name}")
        Event.objects.create(order=order, title=title, note=log.note, member=by, entered_by=by,
                             stage_from=order.stage, stage_to=order.stage)
    return log


class QualityCheck(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="qcs")
    wash = models.BooleanField("Washing", default=False)
    crack = models.BooleanField("Cracking", default=False)
    durability = models.BooleanField("Durability", default=False)
    feel = models.BooleanField("Hand feel", default=False)
    notes = models.TextField(blank=True)
    checked_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    @property
    def passed(self):
        return self.wash and self.crack and self.durability and self.feel


class Delivery(models.Model):
    """Every dispatch – sample or bulk – gets an auto-numbered delivery challan."""
    KIND = [("sample", "Sample"), ("bulk", "Bulk")]
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="deliveries")
    kind = models.CharField(max_length=10, choices=KIND, default="bulk")
    challan_no = models.CharField(max_length=20, unique=True, editable=False)
    qty = models.PositiveIntegerField()
    sample_round = models.ForeignKey(SampleRound, null=True, blank=True, on_delete=models.SET_NULL)
    vehicle = models.CharField(max_length=30, blank=True)
    driver = models.CharField(max_length=60, blank=True)
    notes = models.CharField(max_length=200, blank=True)
    prepared_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "deliveries"

    def save(self, *args, **kwargs):
        if not self.challan_no:
            prefix = ("SC-" if self.kind == "sample" else "DC-") + timezone.localtime(self.created_at).strftime("%y%m-")
            self.challan_no = next_number(Delivery, "challan_no", prefix, 4)
        super().save(*args, **kwargs)


# --------------------------------------------------------------------------
# Enquiries (RFQ) → Quotations → Jobs
# --------------------------------------------------------------------------
def _next_no(model, field, prefix):
    return next_number(model, field, prefix, 3)


class Enquiry(models.Model):
    STATUS = [("new", "New enquiry"), ("quoted", "Quotation sent"), ("accepted", "Accepted"),
              ("lost", "Lost"), ("converted", "Converted to jobs")]
    CHANNELS = [("whatsapp", "WhatsApp"), ("email", "Email"), ("visit", "Office visit"), ("phone", "Phone call"),
                ("website", "Website")]

    rfq_no = models.CharField(max_length=20, unique=True, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="enquiries")
    contact_person = models.CharField(max_length=80, blank=True)
    channel = models.CharField(max_length=10, choices=CHANNELS, default="whatsapp")
    required_by = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="new")
    created_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)
    # quotation
    quote_no = models.CharField(max_length=20, blank=True)
    quoted_at = models.DateTimeField(null=True, blank=True)
    quoted_by = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    valid_until = models.DateField(null=True, blank=True)
    screen_charges = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    sample_charges = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    delivery_days = models.PositiveSmallIntegerField(null=True, blank=True, default=10,
                                                     help_text="Empty = no delivery line on the quotation")
    terms = models.TextField(blank=True, default="50% advance, balance on delivery.\nPrices exclude GST.\n"
                                                   "Fabric / garments supplied by customer.")
    print_expected_qty = models.BooleanField("Show expected qty on print", default=True)
    print_final_qty = models.BooleanField("Show final qty on print", default=True)
    print_expected_rate = models.BooleanField("Show expected rate on print", default=True)
    print_final_rate = models.BooleanField("Show final rate on print", default=True)
    # who the customer should call – printed in the quotation's "From" box (empty = no contact line)
    quote_contact = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                                      verbose_name="Contact on quotation")

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "enquiries"
        constraints = [models.UniqueConstraint(fields=["quote_no"], condition=~models.Q(quote_no=""),
                                               name="unique_quote_no")]

    def __str__(self):
        return f"{self.rfq_no} · {self.customer}"

    def save(self, *args, **kwargs):
        if not self.rfq_no:
            self.rfq_no = _next_no(Enquiry, "rfq_no", timezone.localdate().strftime("RFQ-%y%m-"))
        super().save(*args, **kwargs)

    def issue_quote_no(self):
        if not self.quote_no:
            self.quote_no = _next_no(Enquiry, "quote_no", timezone.localdate().strftime("QT-%y%m-"))

    @property
    def items_total(self):
        """Sum of the lines that have a final qty (the others have no amount yet)."""
        return sum((i.amount for i in self.items.all() if i.amount is not None), 0)

    @property
    def qty_pending(self):
        """True while any design has no final qty – the quotation total then depends on it."""
        return any(i.final_qty is None for i in self.items.all())

    @property
    def rate_pending(self):
        """True while any design has only an expected rate (no final rate yet)."""
        return any(i.unit_price is None for i in self.items.all())

    @property
    def grand_total(self):
        """None until every design has a final qty and a final rate."""
        if self.qty_pending or self.rate_pending:
            return None
        return self.items_total + self.screen_charges + self.sample_charges

    @property
    def est_total(self):
        """(low, high) estimate while the total is still NA – from final or expected qty and rates; None if a line has no rate."""
        lo = hi = self.screen_charges + self.sample_charges
        for i in self.items.all():
            r = i.est_amount
            if r is None:
                return None
            lo, hi = lo + r[0], hi + r[1]
        return lo, hi

    @property
    def has_expected_rates(self):
        return any(i.rate_from is not None for i in self.items.all())

    @property
    def total_qty(self):
        return sum(i.quantity for i in self.items.all())

    @property
    def total_final_qty(self):
        return sum(i.final_qty or 0 for i in self.items.all())

    @property
    def is_priced(self):
        items = list(self.items.all())
        return bool(items) and all(i.unit_price or i.rate_from for i in items)


class EnquiryItem(models.Model):
    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name="items")
    product_type = models.ForeignKey(ProductType, on_delete=models.PROTECT)
    technique = models.ForeignKey(Technique, on_delete=models.PROTECT)
    design_name = models.CharField(max_length=120)
    print_position = models.CharField(max_length=60, default="Front")
    print_colors = models.CharField("Print colours", max_length=40, blank=True,
                                    help_text="e.g. 4 or Multicolour – empty = not shown on the quotation")
    print_size = models.CharField(max_length=40, blank=True, help_text="e.g. A4, 10 x 12 in")
    body_colors = models.JSONField(default=list, blank=True)
    quantity = models.PositiveIntegerField("Expected qty", help_text="What the customer expects, from the enquiry")
    final_qty = models.PositiveIntegerField("Final qty", null=True, blank=True,
                                            help_text="Confirmed quantity – the line amount is worked out on this")
    unit_price = models.DecimalField("Final rate", max_digits=10, decimal_places=2, null=True, blank=True)
    # expected rate while the final rate isn't confirmed, e.g. Rs 25–30 (rate_to empty = one figure)
    rate_from = models.DecimalField("Expected rate from", max_digits=10, decimal_places=2, null=True, blank=True)
    rate_to = models.DecimalField("Expected rate to", max_digits=10, decimal_places=2, null=True, blank=True)
    reference = models.ImageField("Design reference", upload_to="rfq/", blank=True)
    notes = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["id"]

    @property
    def amount(self):
        """Final rate × final qty; None ("NA") until both are known."""
        return None if self.final_qty is None or self.unit_price is None else self.unit_price * self.final_qty

    @property
    def colours_label(self):
        """"1 colour", "4 colours", "Multicolour" or "" – a plain number gets the word colour(s) added."""
        v = (self.print_colors or "").strip()
        if v.isdigit():
            return f"{v} colour" + ("" if v == "1" else "s")
        return v

    @property
    def expected_rate(self):
        """"25 – 30", "25" or "" – for display."""
        f = lambda d: f"{d:,.2f}".rstrip("0").rstrip(".")
        if self.rate_from is None:
            return ""
        return f(self.rate_from) + (f" – {f(self.rate_to)}" if self.rate_to and self.rate_to != self.rate_from else "")

    @property
    def est_amount(self):
        """(low, high) for this line: the amount if known, else rate(s) × final or expected qty; None with no rate at all."""
        if self.amount is not None:
            return self.amount, self.amount
        q = self.job_qty
        if self.unit_price is not None:
            return self.unit_price * q, self.unit_price * q
        if self.rate_from is None:
            return None
        return self.rate_from * q, (self.rate_to or self.rate_from) * q

    @property
    def job_qty(self):
        return self.final_qty or self.quantity

    @property
    def colors(self):
        return [c[1] for c in self.body_colors if len(c) == 2]

    @property
    def color_names(self):
        return ", ".join(c[0] for c in self.body_colors if len(c) == 2)


class DocNoChange(models.Model):
    """Every time someone edits a document number. Old numbers stay reserved for that document,
    so printed copies (job-card QR codes, challans) still lead to it."""
    kind = models.CharField(max_length=10)
    obj_id = models.PositiveIntegerField()
    old = models.CharField(max_length=30, db_index=True)
    new = models.CharField(max_length=30)
    member = models.ForeignKey(TeamMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-at"]
        verbose_name = "document number change"

    def __str__(self):
        return f"{self.kind}: {self.old} → {self.new}"


# Accounts & billing live in their own module; importing here registers the models.
from .models_finance import *  # noqa: E402,F401,F403

# Raw-material store, vendor bills and job costing.
from .models_store import *  # noqa: E402,F401,F403
