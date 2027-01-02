"""Load Mehran Prints master data + realistic demo jobs.

    python manage.py seed_demo          # adds master data, demo jobs if none exist
    python manage.py seed_demo --reset  # wipes jobs first
"""
import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from django.contrib.auth.models import User
from django.core.files.base import ContentFile

from erp.access import ROLE_PRESETS
from erp.models_store import (Material, MaterialIssue, MaterialReceipt, ReceiptLine, Vendor, VendorBill, VendorBillLine,
                               VendorPayment)
from erp.models_finance import (BusinessProfile, Expense, ExpenseCategory, Invoice, InvoiceLine, MoneyAccount, Payment,
                                Transfer)
from erp.models import (BODY_COLORS, STAGE_KEYS, STAGE_META, Customer, Delivery, Enquiry, EnquiryItem, Event, Machine,
                        MachineLog,
                        Order, ProductionRun, TeamMember,
                        ProductType, QualityCheck, SampleRound, ScreenSet, StockLot, Technique)

TECHNIQUES = [
    ("Machine Screen Printing", "screens", "#2f8cff"),
    ("Heat Transfer", "heat", "#ff8a3d"),
    ("Sublimation", "sublimation", "#38c6f4"),
    ("Table Printing", "table", "#9b7bff"),
]
PRODUCTS = [("T-Shirt", "tshirt"), ("Hoodie", "hoodie"), ("Trousers", "trousers"), ("Jacket", "jacket"),
            ("Towel", "towel"), ("Fabric", "thread")]
MACHINES = [
    # name, model, spec, kind, target
    ("Machine No 1", "M&R Challenger", "12C / 10S", "screen", 2200),
    ("Machine No 2", "M&R Challenger", "8C / 10S", "screen", 2000),
    ("Machine No 3", "M&R Formula 5090", "14C / 16S", "screen", 2600),
    ("Machine No 4", "M&R Formula 5070", "14C / 16S", "screen", 2600),
    ("Machine No 5", "M&R Challenger", "8C / 10S", "screen", 2000),
    ("Manual Press 1", "Sampling press", "", "manual_press", 150),
    ("Manual Press 2", "Sampling press", "", "manual_press", 150),
    ("Automatic ATMA", "ATMA heat press", "Automatic", "heat_auto", 900),
    ("Manual ADDA", "ADDA heat press", "Manual", "heat_manual", 500),
]
# Fictional demo customers
CUSTOMERS = [
    ("Saba Knit Exports", "Imran", "Karachi", "EU", "#2f8cff"),
    ("Rahbar Apparel", "Sana", "Lahore", "USA", "#3fcf6e"),
    ("Noor Sportswear", "Kashif", "Sialkot", "UK", "#ff8a3d"),
    ("Kiran Home Textiles", "Ayesha", "Faisalabad", "EU", "#ff6fb1"),
    ("Zarnab Garments", "Bilal", "Karachi", "Canada", "#9b7bff"),
    ("Seaport Knitwear Co.", "Farhan", "Karachi", "USA", "#38c6f4"),
]
DESIGNS = [
    ("Ocean Wave Logo", "T-Shirt", "Machine Screen Printing", 6000, "#0b3d91,#38c6f4,#ffffff", "Front"),
    ("Retro Sunset 1987", "T-Shirt", "Machine Screen Printing", 12000, "#ff8a3d,#ffd166,#e63946,#7b2cbf,#111111", "Back"),
    ("Varsity Arch", "Hoodie", "Machine Screen Printing", 4500, "#e63946,#ffffff,#111111", "Front"),
    ("Mountain Trail", "Hoodie", "Heat Transfer", 2500, "#2a9d8f,#ffffff", "Left chest"),
    ("Palm Leaf Panel", "T-Shirt", "Machine Screen Printing", 8000, "#2a9d8f,#3fcf6e,#ffd166", "Front"),
    ("Kids Dino Party", "T-Shirt", "Machine Screen Printing", 9000, "#3fcf6e,#ffd166,#ff70a6,#3a86ff,#111111,#ffffff", "Front"),
    ("Spa Stripe Border", "Towel", "Table Printing", 5000, "#3a86ff,#ffffff", "Border"),
    ("Neon Run Club", "Jacket", "Heat Transfer", 1800, "#ff70a6,#ffd166", "Back"),
    ("Abstract Marble", "T-Shirt", "Heat Transfer", 3000, "#7b2cbf,#3a86ff,#ff70a6", "All over"),
    ("Side Stripe Logo", "Trousers", "Heat Transfer", 6000, "#ffffff,#111111", "Leg"),
    ("Cherry Blossom", "Fabric", "Table Printing", 10000, "#ff70a6,#ffffff,#2a9d8f,#111111", "All over"),
    ("Est. 1995 Crest", "Hoodie", "Machine Screen Printing", 7000, "#f4a261,#111111,#ffffff,#e63946", "Front"),
    ("Tropical Sunset", "Towel", "Sublimation", 4000, "#ff8a3d,#ffd166,#ff70a6", "Full"),
    ("Basic Brand Tag", "T-Shirt", "Heat Transfer", 20000, "#111111", "Neck"),
    ("Galaxy Gamer", "T-Shirt", "Machine Screen Printing", 8000, "#7b2cbf,#3a86ff,#ff70a6,#ffffff,#111111,#ffd166,#2a9d8f", "Front"),
    ("Rain Shell Reflect", "Jacket", "Heat Transfer", 2200, "#8d99ae,#ffffff", "Back"),
    ("Camo Jogger", "Trousers", "Machine Screen Printing", 5000, "#2a9d8f,#8d99ae,#111111", "Leg"),
    ("Summer Fruits", "T-Shirt", "Machine Screen Printing", 6500, "#e63946,#ffd166,#3fcf6e,#ff70a6", "Front"),
    ("Lighthouse Bay", "Hoodie", "Machine Screen Printing", 3500, "#3a86ff,#ffffff,#e63946", "Back"),
    ("Monogram Repeat", "Fabric", "Table Printing", 12000, "#111111,#f4a261", "All over"),
    ("Hello Weekend", "T-Shirt", "Machine Screen Printing", 7500, "#ffd166,#111111", "Front"),
    ("Pastel Tie-Dye", "T-Shirt", "Heat Transfer", 2800, "#ff70a6,#3a86ff,#ffd166", "All over"),
]
# Target stage for each demo job (same order as DESIGNS)
TARGET = ["production", "production", "production", "qc", "production", "wait_approval", "wait_bulk", "sampling",
          "ready", "production", "design", "screens", "wait_fabric", "delivered", "wait_approval", "delivered",
          "wait_fabric", "design", "sample_dispatch", "wait_bulk", "qc", "delivered"]
# Demo team – CHANGE these PINs / passwords before real use
EXPENSE_CATS = [  # name, urdu, colour icon, colour
    ("Ink & chemicals", "انک اور کیمیکل", "test-tube", "#9b7bff"),
    ("Screens & mesh", "اسکرین", "screens", "#38c6f4"),
    ("Salaries & wages", "تنخواہ", "money-bag", "#3fcf6e"),
    ("Electricity", "بجلی", "high-voltage", "#ffb547"),
    ("Gas", "گیس", "heat", "#ff8a3d"),
    ("Rent", "کرایہ", "house", "#8b97b0"),
    ("Transport & fuel", "ٹرانسپورٹ", "fuel-pump", "#2f8cff"),
    ("Machine repair", "مشین مرمت", "maintenance", "#ff5d6c"),
    ("Packaging", "پیکنگ", "stock", "#c08a5b"),
    ("Tea & food", "چائے کھانا", "hot-beverage", "#ff6fb1"),
    ("Office & stationery", "دفتری سامان", "clipboard", "#64708a"),
    ("Phone & internet", "فون انٹرنیٹ", "telephone-receiver", "#38c6f4"),
    ("Cleaning", "صفائی", "broom", "#94a1bb"),
    ("Other", "دیگر", "money-with-wings", "#ffb547"),
]
EXPENSE_VENDORS = {
    "Ink & chemicals": ["Rex Inks (demo)", "Colour House", "Chem Traders"],
    "Transport & fuel": ["Rickshaw", "Suzuki pickup", "PSO pump"],
    "Packaging": ["Poly bag supplier", "Carton house"],
    "Screens & mesh": ["Mesh & frames shop", "Emulsion supplier"],
    "Cleaning": ["Sweeper", "Hardware store"],
    "Office & stationery": ["Stationery shop", "Print shop"],
}
EXPENSE_NOTES = {
    "Ink & chemicals": ["Plastisol white 5 kg", "Discharge base", "Emulsion + remover", "Puff additive", "Ink reducer"],
    "Transport & fuel": ["Rickshaw to customer", "Diesel for pickup", "Delivery to Korangi"],
    "Packaging": ["Poly bags 1000 pcs", "Cartons 50 pcs", "Packing tape"],
    "Screens & mesh": ["77T mesh roll", "4 new aluminium frames", "Emulsion 1 L"],
    "Cleaning": ["Floor cleaning", "Detergent + cloth"],
    "Office & stationery": ["Challan books", "Printer toner", "Registers"],
}
ACCOUNTS = [  # name, kind, bank, title, number, IBAN, opening balance, print on invoices, colour  (all demo values)
    ("Cash in hand", "cash", "", "", "", "", "85000", False, "#3fcf6e"),
    ("Meezan current", "bank", "Meezan Bank", "Mehran Prints", "0101-0105987654", "PK00MEZN0001010105987654", "1250000", True,
     "#9b7bff"),
    ("HBL business", "bank", "HBL", "Mehran Prints", "1234-7900456703", "PK00HABB0012347900456703", "640000", True, "#2f8cff"),
    ("JazzCash", "wallet", "JazzCash", "Mehran Prints", "0300-0000000", "", "12000", False, "#ff6fb1"),
]

TEAM = [
    # username, full name, role preset, PIN, password
    ("admin", "Factory Admin", "Admin", "1234", "admin123"),
    ("sana", "Sana Office", "Office / Sales", "7777", "sana1234"),
    ("faisal", "Faisal", "Supervisor", "5555", ""),
    ("kamran", "Kamran", "Designer", "6666", ""),
    ("aslam", "Aslam", "Machine Operator", "1111", ""),
    ("rizwan", "Rizwan", "Machine Operator", "2222", ""),
    ("nadeem", "Nadeem", "QC Inspector", "3333", ""),
    ("shahid", "Shahid", "Store / Dispatch", "4444", ""),
    ("imran", "Imran", "Colour Master", "8888", ""),
]
VENDORS = [  # name, contact, city, pay within days, colour (all fictional demo vendors)
    ("Rex Inks (demo)", "Mr. Rehan", "Karachi", 30, "#ff6fb1"),
    ("Colour House", "Mr. Saleem", "Karachi", 15, "#9b7bff"),
    ("Chem Traders", "Mr. Javed", "Karachi", 30, "#38c6f4"),
    ("Mesh & frames shop", "Mr. Tariq", "Karachi", 21, "#3fcf6e"),
    ("Emulsion supplier", "Mr. Kashif", "Lahore", 30, "#ffb547"),
    ("Poly bag supplier", "Mr. Anwar", "Karachi", 15, "#ff8c3a"),
]
MATERIALS = [  # name, urdu, kind, unit, opening qty, opening rate, alert below, vendor idx, rate, buy lot
    ("Plastisol white", "پلاسٹیسول سفید", "ink", "kg", 40, 1050, 25, 0, 1100, 20),
    ("Plastisol black", "پلاسٹیسول کالا", "ink", "kg", 25, 980, 15, 0, 1000, 15),
    ("Plastisol red", "پلاسٹیسول لال", "ink", "kg", 8, 1150, 8, 1, 1200, 10),
    ("Plastisol royal blue", "پلاسٹیسول نیلا", "ink", "kg", 10, 1150, 8, 1, 1180, 10),
    ("Water-based clear base", "واٹر بیس", "ink", "kg", 30, 650, 20, 1, 700, 25),
    ("Discharge base", "ڈسچارج بیس", "chemical", "kg", 20, 900, 10, 2, 950, 20),
    ("Puff additive", "پف ایڈیٹو", "chemical", "kg", 6, 1400, 4, 2, 1450, 5),
    ("Ink reducer", "ریڈیوسر", "chemical", "litre", 15, 520, 10, 2, 540, 20),
    ("Screen wash", "اسکرین واش", "chemical", "litre", 30, 300, 20, 2, 320, 40),
    ("Photo emulsion", "ایملشن", "emulsion", "kg", 6, 4200, 3, 4, 4400, 5),
    ("Emulsion remover", "ایملشن ریموور", "emulsion", "litre", 10, 750, 5, 4, 780, 10),
    ("Mesh 77T (per metre)", "میش 77", "mesh", "metre", 12, 1800, 8, 3, 1850, 10),
    ("Sublimation paper roll", "سبلیمیشن پیپر", "paper", "roll", 4, 9500, 2, 3, 9800, 3),
    ("Poly bags 12x16", "پولی بیگ", "packaging", "packet", 30, 450, 20, 5, 480, 40),
]
RFQS = [
    # customer idx, status, channel, [(design, product, technique, qty, colours, size, price)]
    (1, "new", "whatsapp", [("Retro Racing Club", "T-Shirt", "Machine Screen Printing", 8000, 4, "A4", None),
                            ("Racing Stripe Sleeve", "T-Shirt", "Heat Transfer", 8000, 1, "3 x 10 in", None)]),
    (3, "new", "email", [("Bath Linen Damask", "Towel", "Table Printing", 6000, 2, "Border 4 in", None)]),
    (0, "quoted", "visit", [("Winter Peak Logo", "Hoodie", "Machine Screen Printing", 5000, 3, "12 x 12 in", 38),
                            ("Peak Back Print", "Hoodie", "Machine Screen Printing", 5000, 5, "A3", 62)]),
    (4, "accepted", "phone", [("Monsoon Floral", "Fabric", "Table Printing", 9000, 4, "Repeat 24 in", 55)]),
    (2, "lost", "whatsapp", [("Team Jersey Numbers", "T-Shirt", "Heat Transfer", 1500, 1, "8 in", 24)]),
]
STAFF = []  # filled with TeamMember objects at runtime


class Command(BaseCommand):
    help = "Seed master data and demo jobs"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true")
        parser.add_argument("--allow-postgres", action="store_true", help="Seed a Postgres database (never the live one)")

    def handle(self, *args, reset=False, allow_postgres=False, **kw):
        from django.db import connection
        if connection.vendor != "sqlite" and not allow_postgres:
            from django.core.management.base import CommandError
            raise CommandError("seed_demo creates demo logins with known PINs. It only runs on the local SQLite database. "
                               "Use setup_live for the live site.")
        rnd = random.Random(7)
        if reset:
            for model in (VendorPayment, VendorBillLine, VendorBill, MaterialIssue, ReceiptLine, MaterialReceipt, Payment,
                          InvoiceLine, Invoice, Expense, Transfer):
                model.objects.all().delete()
            Order.objects.all().delete()
            MachineLog.objects.all().delete()
        tech = {n: Technique.objects.update_or_create(name=n, defaults={"icon": i, "color": c})[0] for n, i, c in TECHNIQUES}
        prod = {n: ProductType.objects.update_or_create(name=n, defaults={"icon": i})[0] for n, i in PRODUCTS}
        for s, (n, model, spec, kind, tgt) in enumerate(MACHINES):
            t = tech["Machine Screen Printing"] if kind in ("screen", "manual_press") else tech["Heat Transfer"]
            Machine.objects.update_or_create(name=n, defaults=dict(model_name=model, spec=spec, kind=kind, technique=t,
                                                                   target_per_shift=tgt, sort=s))
        team = self._team()
        STAFF[:] = [m for m in team if not m.is_admin]
        custs = [Customer.objects.update_or_create(name=n, defaults=dict(contact_person=c, city=city, buyer_market=m, color=col,
                                                                        whatsapp="92300000000%d" % i))[0]
                 for i, (n, c, city, m, col) in enumerate(CUSTOMERS)]
        for c, addr in zip(custs, ["Plot 12, Sector 7-A, Korangi Industrial Area", "Main Ferozepur Road", "Small Industrial Estate",
                                   "Sargodha Road", "SITE Area, Manghopir Road", "Port Qasim Export Zone"]):
            c.address = addr
            c.save(update_fields=["address"])
        if reset:
            Enquiry.objects.all().delete()
        if not Enquiry.objects.exists():
            self._rfqs(custs, prod, tech, team, rnd)
        if Order.objects.exists():
            self.stdout.write("Jobs already exist – use --reset to rebuild demo jobs.")
            return

        now = timezone.now()
        screens = list(Machine.objects.filter(kind="screen"))
        heats = list(Machine.objects.filter(kind__in=["heat_auto", "heat_manual"]))
        presses = list(Machine.objects.filter(kind="manual_press"))
        for i, (name, pname, tname, qty, _inks, pos) in enumerate(DESIGNS):
            target = TARGET[i]
            ti = STAGE_KEYS.index(target)
            # each step takes 1–3 days; walk backwards from "now"
            slow = target in ("delivered", "ready", "qc")  # finished jobs started earlier
            durations = [rnd.randint(3, 5) if target == "delivered" else rnd.randint(2, 4) if slow else rnd.randint(1, 3) for _ in range(ti + 1)]
            durations[-1] = rnd.randint(0, 4)  # time spent in current stage
            start = now - timedelta(days=sum(durations), hours=rnd.randint(1, 8))
            o = Order(customer=custs[i % len(custs)], product_type=prod[pname], technique=tech[tname], design_name=name,
                      style_ref=f"PO-{4400 + i * 7}", print_position=pos, quantity=qty,
                      body_colors=[list(c) for c in rnd.sample(BODY_COLORS[:12], rnd.randint(1, 3))],
                      priority="urgent" if i in (1, 5, 14) else "normal", created_at=start,
                      due_date=(start + timedelta(days=rnd.randint(14, 26))).date(), stage=target)
            o.job_no = f"MP-{start:%y%m}-{i + 1:03d}"
            o.save()
            t = start
            Event.objects.create(order=o, title="Artwork received – job opened", stage_to="design", created_at=t,
                                 member=team[1], entered_by=team[1])
            for k in range(ti):
                t = min(t + timedelta(days=durations[k], hours=rnd.randint(1, 6)), now - timedelta(hours=3 * (ti - k) + 1))
                self._step(o, STAGE_KEYS[k], STAGE_KEYS[k + 1], t, rnd, presses, screens, heats, now)
            o.stage_changed_at = t
            o.save(update_fields=["stage_changed_at"])

        # machine live status: screen jobs on M&R machines, heat-transfer jobs on ATMA
        plan = {"Machine No 1": "running", "Machine No 2": "running", "Machine No 3": "running", "Machine No 4": "setup",
                "Machine No 5": "maintenance", "Manual Press 1": "running", "Manual Press 2": "idle",
                "Automatic ATMA": "running", "Manual ADDA": "idle"}
        prod_jobs = list(Order.objects.filter(stage="production").order_by("id"))
        home = {}
        for m in Machine.objects.all():
            m.status = plan.get(m.name, "idle")
            m.status_since = now - timedelta(minutes=rnd.randint(20, 300))
            m.current_order = None
            if m.status in ("running", "setup"):
                if m.kind == "manual_press":
                    m.current_order = Order.objects.filter(stage="sampling").first()
                else:
                    want_heat = m.kind.startswith("heat")
                    job = next((o for o in prod_jobs if (o.technique.name == "Heat Transfer") == want_heat), None)
                    if job:
                        prod_jobs.remove(job)
                        m.current_order, home[job.pk] = job, m
            m.save()

        # production runs that respect received stock, inside each job's production window
        for o in Order.objects.filter(stage__in=["production", "qc", "ready", "delivered"]):
            heat = o.technique.name == "Heat Transfer"
            pool = heats if heat else screens
            begin = o.events.filter(stage_to="production").order_by("created_at").first().created_at
            if o.stage == "production":
                end = now
                target = int(o.received_qty * rnd.uniform(.35, .8))
            else:
                end = o.events.filter(stage_to="qc").order_by("created_at").first().created_at
                target = o.quantity - rnd.randint(10, 60)
            # one run per working day inside the production window
            days = [(begin + timedelta(days=i)).date() for i in range((end.date() - begin.date()).days + 1)] or [begin.date()]
            if o.stage != "production" and len(days) > 1 and days[-1] == timezone.localdate():
                days = days[:-1]  # finished jobs: today's output belongs to the live machines
            if o.stage == "production":
                target = min(target, len(days) * 1700)
            m_home = home.get(o.pk)
            done_qty = 0
            for i, day in enumerate(days):
                is_today = day == timezone.localdate()
                if is_today and m_home:
                    q = int(m_home.target_per_shift * rnd.uniform(.3, .6))
                    when = now - timedelta(minutes=rnd.randint(30, 150))
                else:
                    q = int(target / len(days) * rnd.uniform(.85, 1.15))
                    if o.stage != "production" and i == len(days) - 1:
                        q = target - done_qty  # finished jobs land exactly on target
                    when = timezone.make_aware(timezone.datetime(day.year, day.month, day.day, rnd.randint(10, 19), rnd.choice([0, 15, 30, 45])))
                done_qty += max(q, 50)
                when = min(when, now - timedelta(minutes=20))
                mins = max(20, round(max(q, 50) / rnd.uniform(280, 460) * 60 / 5) * 5)  # 280–460 pcs an hour
                ProductionRun.objects.create(order=o, machine=m_home or rnd.choice(pool), qty_printed=max(q, 50),
                                             qty_rejected=rnd.randint(0, max(1, q // 80)),
                                             started_at=when - timedelta(minutes=mins), ended_at=when,
                                             operator=rnd.choice(STAFF[3:6]), created_at=when)
            for d in o.deliveries.filter(kind="bulk"):  # deliveries match what was actually printed
                d.qty = o.printed_qty
                d.save()

        self.stdout.write(self.style.SUCCESS(f"Seeded {Order.objects.count()} demo jobs."))
        self._finance(custs, team, rnd)
        self.stdout.write(self.style.SUCCESS(f"Seeded {Invoice.objects.count()} invoices, {Payment.objects.count()} payments, "
                                             f"{Expense.objects.count()} expenses."))
        self._store(team, rnd)
        self.stdout.write(self.style.SUCCESS(f"Seeded {Material.objects.count()} materials, {MaterialReceipt.objects.count()} "
                                             f"deliveries, {MaterialIssue.objects.count()} issues, "
                                             f"{VendorBill.objects.count()} vendor bills, {VendorPayment.objects.count()} vendor payments."))
        self._machine_logs(team, rnd)
        self.stdout.write(self.style.SUCCESS(f"Seeded {MachineLog.objects.count()} machine status logs."))

    # ------------------------------------------------------------------ machine status history (30 days)
    def _machine_logs(self, team, rnd):
        if MachineLog.objects.exclude(ended_at__isnull=True).exists():
            return
        MachineLog.objects.all().delete()
        now = timezone.now()
        jobs = list(Order.objects.exclude(stage__in=["design", "screens", "wait_fabric"]))
        staff = [m for m in team if not m.is_admin] or team
        fixers = [m for m in team if "Supervisor" in m.role_title or "Manager" in m.role_title] or staff
        for m in Machine.objects.all():
            t = timezone.localtime(now - timedelta(days=30)).replace(hour=8, minute=0, second=0, microsecond=0)
            stop = m.status_since
            weights = ([("running", 50), ("setup", 16), ("idle", 26), ("maintenance", 4)] if m.kind != "manual_press"
                       else [("running", 30), ("setup", 8), ("idle", 60), ("maintenance", 2)])
            while t < stop:
                local = timezone.localtime(t)
                if local.hour >= 22 or local.hour < 8:  # night: one idle stretch until 8 AM
                    nxt = (local + timedelta(days=1 if local.hour >= 22 else 0)).replace(hour=8, minute=0)
                    st, kw = "idle", {"issue": "Break / shift change"}
                else:
                    st = rnd.choices([w[0] for w in weights], [w[1] for w in weights])[0]
                    kw = {}
                    if st == "running":
                        nxt = t + timedelta(minutes=rnd.randint(120, 420))
                        kw["order"] = rnd.choice(jobs) if jobs else None
                    elif st == "setup":
                        est = rnd.choice(MachineLog.SETUP_MINUTES[:5])
                        nxt = t + timedelta(minutes=max(10, int(est * rnd.uniform(.7, 1.5))))
                        kw.update(order=rnd.choice(jobs) if jobs else None, est_minutes=est)
                    elif st == "maintenance":
                        nxt = t + timedelta(minutes=rnd.randint(45, 360))
                        outside = rnd.random() < .3
                        kw.update(issue=rnd.choice(MachineLog.REPAIR_ISSUES),
                                  repaired_by=None if outside else rnd.choice(fixers),
                                  repaired_by_name="Ustad Rafiq (outside mechanic)" if outside else "",
                                  fix_note=rnd.choice(["Replaced part", "Adjusted and tested", "Cleaned and re-greased",
                                                       "Rewired switch", "Tightened and aligned"]))
                    else:
                        nxt = t + timedelta(minutes=rnd.randint(30, 200))
                        kw["issue"] = rnd.choice(MachineLog.IDLE_REASONS)
                nxt = min(nxt, stop)
                if nxt > t:
                    MachineLog.objects.create(machine=m, status=st, started_at=t, ended_at=nxt, member=rnd.choice(staff), **kw)
                t = nxt
            cur = {"order": m.current_order} if m.status in ("running", "setup") else {}
            if m.status == "setup":
                cur["est_minutes"] = 60
            if m.status == "maintenance":
                cur.update(issue="Motor / gearbox", repaired_by=fixers[0], note="Gearbox noise, waiting for spare")
            if m.status == "idle":
                cur["issue"] = "No job loaded"
            MachineLog.objects.create(machine=m, status=m.status, started_at=stop, member=rnd.choice(staff), **cur)

    # ------------------------------------------------------------------ store, vendor bills, job costing demo
    def _store(self, team, rnd):
        from decimal import Decimal as D
        today = timezone.localdate()
        by_role = {m.role_title: m for m in team}
        admin = next(m for m in team if m.is_admin)
        keeper = by_role.get("Store / Dispatch", admin)
        colour = by_role.get("Colour Master", keeper)
        office = by_role.get("Office / Sales", admin)
        vendors = [Vendor.objects.update_or_create(name=n, defaults=dict(contact_person=c, city=city, payment_days=days, color=col,
                                                                          phone="0300-000000%d" % i))[0]
                   for i, (n, c, city, days, col) in enumerate(VENDORS)]
        mats = []
        for i, (name, urdu, kind, unit, oq, orate, low, vi, rate, lot) in enumerate(MATERIALS):
            m = Material.objects.update_or_create(name=name, defaults=dict(
                urdu=urdu, kind=kind, unit=unit, opening_qty=D(oq), opening_rate=D(orate), min_stock=D(low),
                last_rate=D(orate), sort=i))[0]
            mats.append((m, vendors[vi], D(rate), D(lot)))
        stock = {m.pk: m.opening_qty for m, *_ in mats}
        start = today - timedelta(days=45)
        jobs = list(Order.objects.exclude(stage__in=["wait_fabric", "sample_dispatch", "wait_approval"]))
        screens = list(Machine.objects.filter(kind="screen"))
        receipts = []
        for n in range(46):
            day = start + timedelta(days=n)
            if day.weekday() == 6:  # Sunday off
                continue
            # deliveries: buy whatever is running low, plus a random top-up now and then
            orders = {}
            for m, v, rate, lot in mats:
                if stock[m.pk] <= m.min_stock * D("1.3") or rnd.random() < .05:
                    if m.name in ("Plastisol red", "Puff additive") and day > today - timedelta(days=8):
                        continue  # leave two items low for the demo
                    orders.setdefault(v.pk, (v, []))[1].append((m, rate, lot))
            for v, lines in orders.values():
                recent = day > today - timedelta(days=6)
                r = MaterialReceipt.objects.create(vendor=v, date=day, vendor_challan=f"DC-{rnd.randint(1000, 9999)}",
                                                   received_by=keeper, entered_by=keeper,
                                                   created_at=timezone.make_aware(timezone.datetime(day.year, day.month, day.day, 11)))
                for m, rate, lot in lines:
                    price = (rate * D(rnd.uniform(.97, 1.04))).quantize(D("1"))
                    ReceiptLine.objects.create(receipt=r, material=m, qty=lot,
                                               rate=D(0) if recent and rnd.random() < .5 else price)
                    stock[m.pk] += lot
                    m.last_rate = price
                    m.save(update_fields=["last_rate"])
                receipts.append(r)
            # issues: colour master hands out colour and chemicals for the day's jobs
            live = [o for o in jobs if o.created_at.date() <= day and (o.stage_changed_at.date() >= day or o.stage not in ("delivered",))]
            for _ in range(rnd.randint(2, 5)):
                if not live:
                    break
                o = rnd.choice(live)
                m, *_ = rnd.choice(mats[:11])
                want = D(rnd.choice([0.5, 1, 1.5, 2, 2.5, 3, 4, 5])) if m.unit in ("kg", "litre") else D(1)
                if stock[m.pk] - want < 0:
                    continue
                stock[m.pk] -= want
                MaterialIssue.objects.create(date=day, material=m, qty=want, order=o,
                                             machine=rnd.choice(screens) if m.kind == "ink" else None,
                                             member=colour, entered_by=colour,
                                             created_at=timezone.make_aware(timezone.datetime(day.year, day.month, day.day, 9, 30)))
            # floor use with no job: screen wash, emulsion, poly bags
            for m, *_ in mats:
                if m.name in ("Screen wash", "Mesh 77T (per metre)", "Poly bags 12x16") and rnd.random() < .35 and stock[m.pk] >= 2:
                    q = D(2)
                    stock[m.pk] -= q
                    MaterialIssue.objects.create(date=day, material=m, qty=q, member=keeper, entered_by=keeper,
                                                 note="Floor use")
        # vendor bills: everything older than a week is billed, one bill per vendor per fortnight
        groups = {}
        for r in receipts:
            if r.date > today - timedelta(days=7):
                continue
            groups.setdefault((r.vendor_id, (r.date - start).days // 14), []).append(r)
        bills = []
        for (vid, _), rs in sorted(groups.items(), key=lambda kv: kv[1][-1].date):
            v = rs[0].vendor
            date = rs[-1].date + timedelta(days=rnd.randint(0, 3))
            b = VendorBill.objects.create(vendor=v, vendor_bill_no=f"{v.name[:3].upper()}-{rnd.randint(100, 999)}", date=date,
                                          due_date=date + timedelta(days=v.payment_days), entered_by=office,
                                          tax_rate=D(0), discount=D(rnd.choice([0, 0, 0, 500])))
            for k, l in enumerate(ReceiptLine.objects.filter(receipt__in=rs).select_related("material")):
                if not l.rate:
                    l.rate = l.material.last_rate
                    l.save(update_fields=["rate"])
                VendorBillLine.objects.create(bill=b, receipt_line=l, material=l.material, description=l.material.name,
                                              unit=l.material.unit, qty=l.qty, rate=l.rate, sort=k)
            if rnd.random() < .3:
                VendorBillLine.objects.create(bill=b, description="Transport / loading", unit="", qty=D(1),
                                              rate=D(rnd.choice([800, 1200, 1500])), sort=99)
            bills.append(b)
        # two colours used heavily this week, so the store shows low-stock alerts
        hot = [o for o in jobs if o.stage == "production"] or jobs
        for m, *_ in mats:
            if m.name in ("Plastisol red", "Puff additive") and stock[m.pk] > m.min_stock * D("0.6"):
                q = (stock[m.pk] - m.min_stock * D("0.6")).quantize(D("0.5"))
                if q > 0:
                    stock[m.pk] -= q
                    MaterialIssue.objects.create(date=today, material=m, qty=q, order=rnd.choice(hot), member=colour,
                                                 entered_by=colour, machine=rnd.choice(screens))
        for m, *_ in mats:
            m.recost_pending()
        # payments: old bills paid, newer ones part paid, a couple left overdue
        accounts = list(MoneyAccount.objects.filter(active=True).order_by("pk"))
        cash = next((a for a in accounts if a.kind == "cash"), accounts[0])
        bank = max(accounts, key=lambda a: a.current_balance)
        for k, b in enumerate(bills):
            total, age = b.total, (today - b.date).days
            if age > 25 and k % 5 != 3:
                plan = [total]
            elif age > 12:
                plan = [(total * D("0.5")).quantize(D("1"))] if k % 2 else []
            else:
                plan = []
            for amt in plan:
                when = min(b.date + timedelta(days=rnd.randint(5, 20)), today)
                big = amt > 12000
                VendorPayment.objects.create(vendor=b.vendor, bill=b, date=when, amount=amt,
                                             method="bank" if big else "cash", account=bank if big else cash,
                                             reference=f"IBFT {rnd.randint(100000, 999999)}" if big else "",
                                             member=admin, entered_by=office)

    # ------------------------------------------------------------------ accounts & billing demo
    def _finance(self, custs, team, rnd):
        from decimal import Decimal as D
        today = timezone.localdate()
        admin = next(m for m in team if m.is_admin)
        office = next((m for m in team if m.role_title == "Office / Sales"), admin)
        prof = BusinessProfile.get()
        prof.address, prof.city, prof.phone = "Plot B-17, SITE Area (demo address)", "Karachi", "021-0000 0000"
        prof.email, prof.ntn = "accounts@example.com", "0000000-0"
        prof.save()
        cats = {}
        for n, (name, urdu, icon, color) in enumerate(EXPENSE_CATS):
            cats[name] = ExpenseCategory.objects.update_or_create(name=name, defaults=dict(urdu=urdu, icon=icon, color=color,
                                                                                           sort=n))[0]
        start = today - timedelta(days=60)
        acc = {}
        for n, (name, kind, bank, title, number, iban, opening, on_inv, color) in enumerate(ACCOUNTS):
            acc[name] = MoneyAccount.objects.update_or_create(name=name, defaults=dict(
                kind=kind, bank_name=bank, account_title=title, account_number=number, iban=iban, opening_balance=D(opening),
                opening_date=start, show_on_invoice=on_inv, color=color, sort=n))[0]
        cash, meezan, hbl = acc["Cash in hand"], acc["Meezan current"], acc["HBL business"]
        staff = [m for m in team if not m.is_admin]

        def spend(day, cat, lo, hi, account=cash, to="", what="", step=500):
            Expense.objects.create(date=day, category=cats[cat], amount=D(rnd.randrange(lo, hi + 1, step)), account=account,
                                   paid_to=to, description=what, member=rnd.choice(staff), entered_by=rnd.choice([admin, office]),
                                   created_at=timezone.make_aware(timezone.datetime(day.year, day.month, day.day,
                                                                                    rnd.randint(9, 18), rnd.randint(0, 59))))
        for back in range(45, -1, -1):
            day = today - timedelta(days=back)
            if day.weekday() == 6:  # Sunday off
                continue
            spend(day, "Tea & food", 300, 1500, to="Canteen", what="Tea for floor staff", step=50)
            for _ in range(rnd.randint(1, 3)):
                cat = rnd.choice(["Ink & chemicals", "Transport & fuel", "Packaging", "Screens & mesh", "Cleaning",
                                  "Office & stationery"])
                big = cat in ("Ink & chemicals", "Screens & mesh")
                spend(day, cat, 2000 if big else 300, 18000 if big else 4000,
                      account=meezan if big and rnd.random() < .5 else cash,
                      to=rnd.choice(EXPENSE_VENDORS[cat]), what=rnd.choice(EXPENSE_NOTES[cat]), step=100 if not big else 500)
            if rnd.random() < .12:
                spend(day, "Machine repair", 2500, 26000, to="Akhtar Engineering", what="Squeegee / pallet repair")
            if day.day == 1:
                spend(day, "Salaries & wages", 880000, 940000, account=meezan, to="Staff payroll", what="Monthly salaries",
                      step=5000)
                spend(day, "Rent", 150000, 150000, account=hbl, to="Landlord", what="Factory rent")
            if day.day == 10:
                spend(day, "Electricity", 160000, 230000, account=meezan, to="K-Electric", what="Electricity bill", step=1000)
                spend(day, "Gas", 38000, 52000, account=meezan, to="SSGC", what="Gas bill", step=1000)
                spend(day, "Phone & internet", 6000, 9000, account=hbl, to="PTCL", what="Internet + phones", step=100)
            if day.weekday() == 0:  # Monday petty-cash top-up
                Transfer.objects.create(date=day, from_account=meezan, to_account=cash, amount=D(rnd.choice([40000, 50000, 60000])),
                                        note="Petty cash top-up", member=admin, entered_by=admin)
        # ---------------- invoices for delivered / ready jobs
        rates = {"Machine Screen Printing": (18, 45), "Heat Transfer": (12, 26), "Sublimation": (30, 60),
                 "Table Printing": (25, 50)}
        billable = [o for o in Order.objects.filter(stage__in=["delivered", "ready"]).select_related("technique", "customer",
                                                                                                    "product_type")
                    if o.delivered_qty]

        def pay(inv, amount, when, method=None):
            when = min(when, today)
            method = method or rnd.choice(["bank", "bank", "cheque", "online", "cash"])
            Payment.objects.create(customer=inv.customer, invoice=inv, amount=amount, date=when, method=method,
                                   account=cash if method == "cash" else rnd.choice([meezan, meezan, hbl]),
                                   reference="" if method == "cash" else f"{'CHQ' if method == 'cheque' else 'TXN'}-{rnd.randint(100000, 999999)}",
                                   member=office, entered_by=office,
                                   created_at=timezone.make_aware(timezone.datetime(when.year, when.month, when.day, 12, 0)))

        def bill(customer, inv_date, lines, plan, po=""):
            inv = Invoice(customer=customer, date=inv_date, due_date=inv_date + timedelta(days=30), po_ref=po,
                          terms=prof.invoice_terms, bank_account=meezan, created_by=office)
            if plan != "draft":
                inv.issue()
                inv.issued_at = timezone.make_aware(timezone.datetime(inv_date.year, inv_date.month, inv_date.day, 15, 0))
            inv.save()
            for k, (order, desc, detail, qty, rate) in enumerate(lines):
                InvoiceLine.objects.create(invoice=inv, order=order, description=desc, detail=detail, qty=qty, rate=rate, sort=k)
            if plan == "draft":
                return
            total = inv.total
            if plan == "paid1":
                pay(inv, total, inv_date + timedelta(days=rnd.randint(3, 12)))
            elif plan == "paid2":
                half = (total * D("0.5")).quantize(D("1"))
                pay(inv, half, inv_date + timedelta(days=2))
                pay(inv, total - half, inv_date + timedelta(days=rnd.randint(9, 16)))
            elif plan in ("partial", "overdue_part"):
                pay(inv, (total * D(rnd.choice(["0.3", "0.4", "0.6"]))).quantize(D("1")), inv_date + timedelta(days=rnd.randint(2, 8)))

        def rate_for(tech):
            lo, hi = rates.get(tech, (20, 40))
            return D(rnd.randrange(lo * 4, hi * 4 + 1)) / 4

        # earlier jobs (before these demo jobs) so the ledgers have some history
        history = ["paid2", "paid1", "overdue", "partial", "paid1", "overdue_part", "paid2", "unpaid", "paid1", "partial"]
        past_designs = ["Summer Splash", "Club Crest", "Marathon 10K", "Kids Safari", "Retro Stripe", "Mountain Logo",
                        "Varsity Script", "Floral Panel", "Tech Grid", "Beach Club"]
        for n, plan in enumerate(history):
            c = custs[n % len(custs)]
            days_ago = 58 - n * 5 if not plan.startswith("overdue") else rnd.randint(38, 50)
            tech = rnd.choice(list(rates))
            product = rnd.choice(["T-Shirt", "Hoodie", "Trousers", "Towel"])
            qty = rnd.randrange(2000, 9001, 250)
            lines = [(None, f"{past_designs[n]} – {product} · {tech}", f"Earlier job · PO PO-{rnd.randint(3000, 3999)}", qty,
                      rate_for(tech))]
            if n % 3 == 0:
                lines.append((None, "Screen / setup charges", "", rnd.randint(4, 10), D(1500)))
            bill(c, today - timedelta(days=days_ago), lines, plan, po=f"PO-{rnd.randint(3000, 3999)}")
        # the demo jobs that are delivered / ready to deliver
        plans = ["partial", "unpaid", "paid1", "draft"]
        for n, o in enumerate(billable):
            d = o.deliveries.filter(kind="bulk").order_by("created_at").first()
            inv_date = min(timezone.localtime(d.created_at).date() + timedelta(days=1) if d else today, today)
            bill(o.customer, inv_date, [(o, f"{o.design_name} – {o.product_type.name} · {o.technique.name}",
                                         f"Job {o.job_no} · PO {o.style_ref} · {o.print_position}", o.delivered_qty,
                                         rate_for(o.technique.name))], plans[n % len(plans)], po=o.style_ref)
        # old dues from before the system + an advance
        c0, c1 = custs[0], custs[3]
        c0.opening_balance = D("185000")
        c0.save(update_fields=["opening_balance"])
        Payment.objects.create(customer=c1, amount=D("100000"), date=today - timedelta(days=4), method="bank", account=hbl,
                               reference="TXN-ADV-4471", notes="Advance for next order", member=office, entered_by=office)
        Payment.objects.create(customer=c0, amount=D("85000"), date=today - timedelta(days=9), method="cheque", account=meezan,
                               reference="CHQ-220931", notes="Against old balance", member=office, entered_by=office)

    def _step(self, o, frm, to, t, rnd, presses, screens, heats, now):
        by = rnd.choice(STAFF)
        title, qty, note = STAGE_META[to]["label"], None, ""
        if frm == "design":
            title = "Design ready"
        elif frm == "screens":
            n = rnd.randint(1, 6)
            ScreenSet.objects.create(order=o, count=n, mesh=rnd.choice(["55T", "77T", "90T"]), rack=f"R-{rnd.randint(1, 18):02d}", created_at=t)
            title, qty = f"{n} screens made", n
        elif frm == "wait_fabric":
            title, qty = "Sample fabric received", rnd.choice([5, 10, 12])
        elif frm == "sampling":
            r = o.samples.count() + 1
            SampleRound.objects.create(order=o, round_no=r, press=rnd.choice(presses), pieces=3, created_at=t)
            title = f"Sample round {r} printed"
        elif frm == "sample_dispatch":
            sr = o.samples.last()
            d = Delivery.objects.create(order=o, kind="sample", qty=sr.pieces, sample_round=sr, driver="Rider",
                                        vehicle="Bike KHI-" + str(rnd.randint(100, 999)), prepared_by=by, created_at=t)
            sr.dispatched_at = t
            sr.save(update_fields=["dispatched_at"])
            title, qty = f"Samples sent · challan {d.challan_no}", sr.pieces
        elif frm == "wait_approval":
            s = o.samples.last()
            # some jobs needed a resample round first
            if s and o.pk % 3 == 0 and s.round_no == 1:
                s.status, s.comments, s.decided_at = "resample", "Red slightly dark, move print 2 cm up", t
                s.save()
                Event.objects.create(order=o, title="Resample requested", note=s.comments, stage_from=frm,
                                     stage_to="sampling", member=by, created_at=t - timedelta(hours=20))
                s2 = SampleRound.objects.create(order=o, round_no=2, press=rnd.choice(presses), pieces=3,
                                                created_at=t - timedelta(hours=8))
                s = s2
            if s:
                s.status, s.decided_at, s.comments = "approved", t, "Approved – go ahead"
                s.save()
            title = "Sample approved 🎉"
        elif frm == "wait_bulk":
            lots = 1 if o.quantity < 6000 else 2
            for n in range(lots):
                StockLot.objects.create(order=o, lot_no=n + 1, qty=o.quantity // lots, received_at=t + timedelta(days=n))
            title, qty = "Bulk lot 1 received", o.quantity // lots
        elif frm == "production":
            title = "Production complete → QC"
        elif frm == "qc":
            QualityCheck.objects.create(order=o, wash=True, crack=o.pk % 7 != 0, durability=True, feel=True,
                                        checked_by=by, notes="5 wash cycles @40°C", created_at=t)
            title = "QC passed ✔"
        elif frm == "ready":
            Delivery.objects.create(order=o, kind="bulk", qty=o.quantity, driver="Mukhtar", prepared_by=by,
                                    vehicle="KHI-" + str(rnd.randint(1000, 9999)), created_at=t)
            title = "Delivered to customer"
        Event.objects.create(order=o, title=title, note=note, qty=qty, stage_from=frm, stage_to=to, member=by,
                             entered_by=by, created_at=t)

    def _team(self):
        out = []
        for username, name, role, pin, pwd in TEAM:
            preset = ROLE_PRESETS[role]
            user, _ = User.objects.get_or_create(username=username, defaults={"first_name": name})
            user.is_superuser = user.is_staff = bool(preset.get("admin"))
            user.set_password(pwd) if pwd else user.set_unusable_password()
            user.save()
            m, _ = TeamMember.objects.get_or_create(user=user, defaults={"full_name": name})
            m.full_name, m.role_title, m.is_admin = name, role, bool(preset.get("admin"))
            m.features = [] if m.is_admin else list(preset["features"])
            m.color = ["#ffb547", "#ff6fb1", "#9b7bff", "#38c6f4", "#3fcf6e", "#2f8cff", "#ff8a3d", "#ff5d6c"][len(out) % 8]
            m.set_pin(pin)
            m.record_password(pwd or "")
            m.save()
            out.append(m)
        return out

    def _rfqs(self, custs, prod, tech, team, rnd):
        now = timezone.now()
        for n, (ci, status, channel, lines) in enumerate(RFQS):
            created = now - timedelta(days=(len(RFQS) - n) * 2, hours=rnd.randint(1, 9))
            e = Enquiry(customer=custs[ci], channel=channel, status=status, contact_person=custs[ci].contact_person,
                        required_by=(created + timedelta(days=21)).date(), created_by=team[1], created_at=created,
                        notes="Buyer wants soft hand feel." if n % 2 else "")
            e.rfq_no = f"RFQ-{created:%y%m}-{n + 1:03d}"
            if status != "new":
                e.quote_no = f"QT-{created:%y%m}-{n + 1:03d}"
                e.quoted_at, e.quoted_by = created + timedelta(hours=20), team[1]
                e.valid_until = (created + timedelta(days=30)).date()
                e.screen_charges, e.sample_charges = 2500 * len(lines), 1500
            e.save()
            for design, pname, tname, qty, pc, size, price in lines:
                it = EnquiryItem(enquiry=e, product_type=prod[pname], technique=tech[tname], design_name=design,
                                 print_colors=str(pc), print_size=size, quantity=qty, unit_price=price,
                                 body_colors=[list(c) for c in rnd.sample(BODY_COLORS[:12], rnd.randint(1, 3))])
                it.reference.save(f"ref-{e.rfq_no}-{design[:10]}.png", ContentFile(_ref_image(design, rnd)), save=False)
                it.save()


def _ref_image(text, rnd):
    """A simple generated 'design reference' picture for demo RFQs."""
    import io

    from PIL import Image, ImageDraw, ImageFont

    w = h = 360
    c1 = tuple(rnd.randint(30, 230) for _ in range(3))
    c2 = tuple(rnd.randint(30, 230) for _ in range(3))
    img = Image.new("RGB", (w, h), c1)
    d = ImageDraw.Draw(img)
    for i in range(h):  # vertical gradient
        t = i / h
        d.line([(0, i), (w, i)], fill=tuple(int(a + (b - a) * t) for a, b in zip(c1, c2)))
    d.ellipse([70, 50, 290, 270], outline="white", width=10)
    d.polygon([(180, 80), (250, 230), (110, 230)], fill=(255, 255, 255))
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 26)
    except OSError:
        font = ImageFont.load_default()
    words = text.upper()[:22]
    tw = d.textlength(words, font=font)
    d.text(((w - tw) / 2, 292), words, fill="white", font=font)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
