"""Prepare a clean live database: factory master data + one admin. No demo jobs, customers or bills.

    python manage.py migrate
    python manage.py setup_live              # asks for the admin's name, username, password and PIN

Safe to run again: master data is only added when missing, and an existing admin is left alone.
"""
import getpass
import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from erp.models import Machine, ProductType, TeamMember, Technique
from erp.models_finance import BusinessProfile, ExpenseCategory, MoneyAccount
from erp.models_store import Material

from .seed_demo import EXPENSE_CATS, MACHINES, MATERIALS, PRODUCTS, TECHNIQUES


class Command(BaseCommand):
    help = "Clean live start: machines, techniques, products, expense categories, materials list and one admin."

    def handle(self, *args, **opts):
        with transaction.atomic():
            self._master_data()
        self._admin()

    def _master_data(self):
        tech = {}
        for n, icon, color in TECHNIQUES:
            tech[n] = Technique.objects.get_or_create(name=n, defaults={"icon": icon, "color": color})[0]
        for n, icon in PRODUCTS:
            ProductType.objects.get_or_create(name=n, defaults={"icon": icon})
        for sort, (n, model, spec, kind, target) in enumerate(MACHINES):
            t = tech["Machine Screen Printing"] if kind in ("screen", "manual_press") else tech["Heat Transfer"]
            Machine.objects.get_or_create(name=n, defaults=dict(model_name=model, spec=spec, kind=kind, technique=t,
                                                                target_per_shift=target, sort=sort))
        for sort, (n, urdu, icon, color) in enumerate(EXPENSE_CATS):
            ExpenseCategory.objects.get_or_create(name=n, defaults=dict(urdu=urdu, icon=icon, color=color, sort=sort))
        # the materials list only – stock starts at zero; set opening stock and rates in Store › Materials setup
        for sort, (name, urdu, kind, unit, _oq, _orate, low, *_rest) in enumerate(MATERIALS):
            Material.objects.get_or_create(name=name, defaults=dict(urdu=urdu, kind=kind, unit=unit, min_stock=low, sort=sort))
        if not MoneyAccount.objects.exists():
            MoneyAccount.objects.create(name="Cash in hand", kind="cash", color="#3fcf6e", sort=0)
        BusinessProfile.get()  # creates the default row; fill it in Bank & billing setup
        self.stdout.write(self.style.SUCCESS(
            f"Master data ready: {Machine.objects.count()} machines, {Technique.objects.count()} techniques, "
            f"{ProductType.objects.count()} products, {ExpenseCategory.objects.count()} expense categories, "
            f"{Material.objects.count()} materials."))

    def _admin(self):
        if TeamMember.objects.filter(is_admin=True, user__is_active=True).exists():
            self.stdout.write("An admin already exists – left unchanged.")
            return
        env = os.environ.get
        name = env("ADMIN_NAME") or input("Admin's full name: ").strip() or "Admin"
        username = (env("ADMIN_USERNAME") or input("Admin username [admin]: ").strip() or "admin").lower()
        password = env("ADMIN_PASSWORD") or getpass.getpass("Admin password (8+ characters): ")
        if len(password) < 8:
            raise CommandError("Password must be at least 8 characters.")
        if not env("ADMIN_PASSWORD") and getpass.getpass("Password again: ") != password:
            raise CommandError("Passwords did not match.")
        pin = env("ADMIN_PIN") or getpass.getpass("Kiosk PIN (4 digits): ")
        if not (pin.isdigit() and len(pin) == 4) or pin in ("1234", "0000", "1111"):
            raise CommandError("PIN must be 4 digits and not an easy one like 1234.")
        with transaction.atomic():
            user, _ = User.objects.get_or_create(username=username, defaults={"first_name": name})
            user.is_superuser = user.is_staff = True
            user.set_password(password)
            user.save()
            m, _ = TeamMember.objects.get_or_create(user=user, defaults={"full_name": name})
            m.full_name, m.role_title, m.is_admin, m.features = name, "Admin", True, []
            m.set_pin(pin)
            m.record_password(password)
            m.save()
        self.stdout.write(self.style.SUCCESS(f"Admin '{username}' created. Add the rest of the team in Manage Team."))
