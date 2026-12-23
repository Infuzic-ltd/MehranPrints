"""Document numbers: generated automatically, editable afterwards, always unique.

* next_number() hands out PREFIX + running number. It looks at every number with that prefix
  (and every number that was changed away from), so a hand-typed number such as
  "QT-2612-05A" or "INV-2612-0090" never breaks or repeats the series.
* change_number() renames a document after checking the format, that no other document
  has the number (ignoring case) and that no other document used it before. Every change
  is kept in DocNoChange, so printed copies with the old number still find the document
  (job-card QR codes, for example).
"""
import re

from django.apps import apps
from django.db import IntegrityError, transaction

ALLOWED = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/\-_.# ]*$")

# kind: (app model, number field, feature needed to edit, label)
KINDS = {
    "rfq": ("Enquiry", "rfq_no", "rfq", "Enquiry no."),
    "quote": ("Enquiry", "quote_no", "rfq", "Quotation no."),
    "job": ("Order", "job_no", "jobs", "Job no."),
    "challan": ("Delivery", "challan_no", "challans", "Challan no."),
    "invoice": ("Invoice", "invoice_no", "invoices", "Invoice no."),
    "receipt": ("Payment", "receipt_no", "payments", "Receipt no."),
    "grn": ("MaterialReceipt", "grn_no", "store_receive", "GRN no."),
    "bill": ("VendorBill", "bill_no", "vendor_bills", "Bill ref."),
    "vpay": ("VendorPayment", "payment_no", "vendor_payments", "Voucher no."),
}


class NumberError(ValueError):
    pass


def _model(kind):
    return apps.get_model("erp", KINDS[kind][0])


def retired(kind):
    """Numbers documents of this kind used to have (old values from DocNoChange)."""
    return apps.get_model("erp", "DocNoChange").objects.filter(kind=kind)


def next_number(model, field, prefix, width=4):
    """PREFIX + the next running number for model.field, skipping anything already used."""
    kind = next((k for k, (m, f, *_) in KINDS.items() if m == model.__name__ and f == field), None)
    used = list(model.objects.filter(**{f"{field}__istartswith": prefix}).values_list(field, flat=True))
    if kind:
        used += list(retired(kind).filter(old__istartswith=prefix).values_list("old", flat=True))
    rx = re.compile("^" + re.escape(prefix) + r"(\d+)$", re.I)
    n = max((int(m.group(1)) for v in used if v and (m := rx.match(v))), default=0) + 1
    taken = {v.upper() for v in used if v}
    while f"{prefix}{n:0{width}d}".upper() in taken:
        n += 1
    return f"{prefix}{n:0{width}d}"


def clean_number(kind, value):
    value = " ".join((value or "").split())
    max_len = _model(kind)._meta.get_field(KINDS[kind][1]).max_length
    if not value:
        raise NumberError("The number can't be empty.")
    if len(value) > max_len:
        raise NumberError(f"Keep it to {max_len} characters or fewer.")
    if not ALLOWED.match(value):
        raise NumberError("Use letters, digits, spaces and - / _ . # only, starting with a letter or digit.")
    return value


def check_free(kind, value, obj=None):
    """Raise NumberError if another document has, or used to have, this number."""
    model, field = _model(kind), KINDS[kind][1]
    clash = model.objects.filter(**{f"{field}__iexact": value})
    if obj is not None:
        clash = clash.exclude(pk=obj.pk)
    if clash.exists():
        raise NumberError(f"{value} is already used by another document. Numbers must be unique.")
    old = retired(kind).filter(old__iexact=value)
    if obj is not None:
        old = old.exclude(obj_id=obj.pk)
    if old.exists():
        raise NumberError(f"{value} was used before by another document, so it can't be reused.")


def change_number(kind, obj, value, member=None):
    """Rename obj's number. Returns (old, new); raises NumberError with a plain message."""
    field = KINDS[kind][1]
    old = getattr(obj, field) or ""
    if not old:
        raise NumberError("This document has no number yet.")
    value = clean_number(kind, value)
    if value == old:
        return old, value
    check_free(kind, value, obj)
    setattr(obj, field, value)
    try:
        with transaction.atomic():
            obj.save(update_fields=[field])
            apps.get_model("erp", "DocNoChange").objects.create(kind=kind, obj_id=obj.pk, old=old, new=value,
                                                                member=member)
    except IntegrityError:  # someone took it a moment ago
        setattr(obj, field, old)
        raise NumberError(f"{value} is already used by another document. Numbers must be unique.")
    return old, value


def find_by_old(kind, value):
    """The id of the document that used to have this number, or None."""
    ch = retired(kind).filter(old__iexact=value).order_by("-at").first()
    return ch.obj_id if ch else None
