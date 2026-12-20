"""Role-based access: every screen and kiosk action is a *feature*.

Admins can do everything. Every feature – including Manage Team, Master data
and Enquiries/Quotations – can also be ticked for any member individually.
Guard rails: only admins can create admins, and a non-admin with "Manage team"
can only hand out features they have themselves.
"""
from functools import wraps
from urllib.parse import urlencode

from django.shortcuts import redirect, render
from django.urls import reverse

FEATURE_GROUPS = [
    ("Manager screens", "layout-dashboard", [
        ("dashboard", "Dashboard", "Live numbers, chase list, deadlines"),
        ("pipeline", "Job pipeline board", "All jobs by stage"),
        ("jobs", "All jobs & job details", "Search jobs, see full history"),
        ("machines", "Machine floor", "Live machine status & output"),
        ("customers", "Customers", "Customer list & contacts"),
    ]),
    ("Kiosk · design & samples", "palette", [
        ("new_order", "New order", "Open a new job"),
        ("design_done", "Design ready", "Mark design / separation done"),
        ("screens_made", "Screens made", "Record screens & rack"),
        ("fabric_in", "Sample fabric in", "Receive sampling fabric"),
        ("sample_done", "Sample printed", "Log sample round"),
        ("sample_dispatch", "Send samples", "Dispatch samples + challan"),
        ("sample_result", "Approval / comments", "Record customer decision"),
    ]),
    ("Kiosk · production & dispatch", "engine", [
        ("stock_in", "Bulk stock in", "Receive production lots"),
        ("production", "Log production", "Pieces printed per machine"),
        ("qc", "Quality check", "Wash · crack · durability · feel"),
        ("deliver", "Deliver bulk", "Dispatch printed stock + challan"),
        ("machine_status", "Machine status", "Running / setup / idle / repair"),
    ]),
    ("Office & admin", "shield-lock", [
        ("rfq", "Enquiries & quotations", "Log RFQs, add prices, send quotations"),
        ("team", "Manage team", "Onboard members & set their access"),
        ("master_data", "Master data setup", "Machines, techniques, products, customers"),
    ]),
    ("Accounts & billing", "report-money", [
        ("invoices", "Invoices & billing", "Make, print & send invoices from jobs"),
        ("payments", "Receive payments", "Full or part payments, advances, receipts"),
        ("expenses", "Daily expenses", "Record money spent, with receipt photo"),
        ("ledgers", "Ledgers & balances", "Customer ledgers, cash book, bank balances"),
        ("bank_setup", "Bank & billing setup", "Bank accounts, invoice QR, business details"),
    ]),
    ("Store & purchases", "package", [
        ("store", "Store stock", "Raw material stock, stock cards, materials setup"),
        ("store_receive", "Receive material", "Record deliveries from vendors (GRN)"),
        ("store_issue", "Issue material", "Take material out of the store"),
        ("issue_material", "Issue colour to a job", "Colour master: colour & chemicals used on a job"),
        ("vendor_bills", "Vendors & vendor bills", "Vendor list, bills from deliveries, vendor ledgers"),
        ("vendor_payments", "Pay vendors", "Full or part payments, payment vouchers"),
        ("job_cost", "See job costs", "Material & expense cost on each job, margin"),
    ]),
    ("Reports", "chart-bar", [
        ("reports", "Reports", "Production, stock, samples & raw material reports"),
    ]),
    ("Documents", "printer", [
        ("challans", "Print delivery challans", "Re-print any challan"),
        ("job_cards", "Print job cards", "QR job card for bundles"),
    ]),
]
ALL_FEATURES = [k for _, _, items in FEATURE_GROUPS for k, *_ in items]
FEATURE_LABELS = {k: label for _, _, items in FEATURE_GROUPS for k, label, _ in items}

ROLE_PRESETS = {
    "Admin": {"admin": True, "features": ALL_FEATURES},
    "Manager": {"features": [f for f in ALL_FEATURES if f not in ("team", "master_data", "bank_setup")]},
    "Accountant": {"features": ["jobs", "customers", "invoices", "payments", "expenses", "ledgers", "challans", "store",
                                "vendor_bills", "vendor_payments", "job_cost", "reports"]},
    "Office / Sales": {"features": ["dashboard", "pipeline", "jobs", "customers", "rfq", "new_order", "challans",
                                    "job_cards", "invoices", "payments", "ledgers"]},
    "Supervisor": {"features": ["dashboard", "pipeline", "jobs", "machines", "new_order", "design_done", "screens_made",
                                "fabric_in", "sample_done", "sample_dispatch", "sample_result", "stock_in", "production",
                                "qc", "deliver", "machine_status", "challans", "job_cards", "expenses", "store", "store_issue",
                                "issue_material", "reports"]},
    "Designer": {"features": ["new_order", "design_done", "screens_made", "job_cards"]},
    "Sampling": {"features": ["fabric_in", "sample_done", "sample_dispatch", "sample_result", "challans"]},
    "Machine Operator": {"features": ["production", "machine_status"]},
    "QC Inspector": {"features": ["qc"]},
    "Store / Dispatch": {"features": ["fabric_in", "stock_in", "sample_dispatch", "deliver", "challans", "store",
                                      "store_receive", "store_issue"]},
    "Colour Master": {"features": ["store", "store_issue", "issue_material"]},
}


class Can:
    """Template helper: {% if 'dashboard' in can %}."""

    def __init__(self, member):
        self.member = member

    def __contains__(self, feature):
        return bool(self.member and self.member.has(feature))

    @property
    def admin(self):
        return bool(self.member and self.member.is_admin)


def get_member(user):
    """Return the TeamMember for a user; superusers made with createsuperuser get one on the fly."""
    from .models import TeamMember

    if not user.is_authenticated:
        return None
    try:
        return user.member
    except TeamMember.DoesNotExist:
        if user.is_superuser:
            return TeamMember.objects.create(user=user, full_name=user.get_full_name() or user.username,
                                             role_title="Admin", is_admin=True)
        return None


def first_screen(member):
    return "dashboard" if member and member.has("dashboard") else "kiosk"


def require(feature=None, kiosk=False, admin=False):
    """View decorator: sign-in + feature check (a tuple means "any of these").
    Kiosk views bounce to the PIN screen."""

    def deco(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            member = get_member(request.user)
            if member is None or not request.user.is_active:
                login = "kiosk_login" if kiosk else "login"
                return redirect(f"{reverse(login)}?{urlencode({'next': request.get_full_path()})}")
            request.member = member
            feats = feature if isinstance(feature, (tuple, list)) else (feature,)
            allowed = member.is_admin if admin else (feature is None or any(member.has(f) for f in feats))
            if not allowed:
                return render(request, "erp/denied.html", {"feature": FEATURE_LABELS.get(feats[0], "Manage team"),
                                                           "kiosk": kiosk}, status=403)
            return view(request, *args, **kwargs)

        return wrapped

    return deco
