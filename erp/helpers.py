"""Small parsing helpers shared by kiosk and office forms."""
import re
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation

from .models import Customer

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
AVATAR_COLORS = ["#2f8cff", "#3fcf6e", "#ff8a3d", "#9b7bff", "#ff6fb1", "#38c6f4", "#ffb547", "#ff5d6c"]


def to_int(v, default=0):
    """Whole number from a form box. Accepts "5,000", "5 000", "5000 pcs" and "5000.0" too."""
    try:
        return max(0, int(v))
    except (TypeError, ValueError):
        pass
    m = re.fullmatch(r"(\d+)(?:\.0*)?(?:pcs?|pieces?)?\.?", re.sub(r"[,\s]", "", str(v or "")), re.I)
    return int(m.group(1)) if m else default


def to_money(v):
    try:
        d = Decimal(str(v).replace(",", "").strip() or "0")
        return max(d, Decimal("0")).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return Decimal("0")


def to_qty(v):
    """'2.5' → Decimal('2.500'); bad or negative → 0. Store quantities keep grams / ml (3 decimals)."""
    try:
        d = Decimal(str(v).replace(",", "").strip() or "0")
        return max(d, Decimal("0")).quantize(Decimal("0.001"))
    except (InvalidOperation, ValueError):
        return Decimal("0")


def to_date(v):
    try:
        return date.fromisoformat(v or "")
    except ValueError:
        return None


def to_datetime(d, t):
    """('2026-12-20', '14:30') → aware datetime in the factory's time zone, or None."""
    day = to_date(d)
    try:
        hh, mm = (int(x) for x in (t or "").split(":")[:2])
        if day is None or not (0 <= hh < 24 and 0 <= mm < 60):
            return None
    except ValueError:
        return None
    from django.utils import timezone
    return timezone.make_aware(datetime.combine(day, time(hh, mm)))


def parse_colors(values):
    """['Black|#111111', ...] → [['Black', '#111111'], ...] (validated, de-duplicated)."""
    out = []
    for raw in values:
        name, _, hexv = raw.partition("|")
        if HEX.match(hexv):
            pair = [name.strip()[:30] or hexv.lower(), hexv.lower()]
            if pair not in out:
                out.append(pair)
    return out


def resolve_customer(post, field="customer"):
    """Existing customer by id, or a new one typed into the search box ("+ Add new customer")."""
    new_name = post.get(f"new_{field}", "").strip()[:120]
    if new_name:
        existing = Customer.objects.filter(name__iexact=new_name).first()
        if existing:
            return existing
        return Customer.objects.create(name=new_name, color=AVATAR_COLORS[Customer.objects.count() % len(AVATAR_COLORS)])
    return Customer.objects.filter(pk=to_int(post.get(field))).first()


_ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
         "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _words_99(n):
    return _ONES[n] if n < 20 else (_TENS[n // 10] + (" " + _ONES[n % 10] if n % 10 else ""))


def _words_999(n):
    h, r = divmod(n, 100)
    return " ".join(p for p in [(_ONES[h] + " Hundred") if h else "", _words_99(r) if r else ""] if p)


def amount_in_words(value):
    """Pakistani style: 1,25,000.50 → 'Rupees One Lakh Twenty Five Thousand and Fifty Paisa Only'."""
    try:
        d = Decimal(str(value or 0)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return ""
    rupees, paisa = int(abs(d)), int((abs(d) % 1) * 100)
    parts, n = [], rupees
    for size, name in ((10 ** 7, "Crore"), (10 ** 5, "Lakh"), (1000, "Thousand")):
        q, n = divmod(n, size)
        if q:
            parts.append(f"{amount_in_words_int(q)} {name}")
    if n:
        parts.append(_words_999(n))
    text = "Rupees " + (" ".join(parts) if parts else "Zero")
    if paisa:
        text += f" and {_words_99(paisa)} Paisa"
    return text + " Only"


def amount_in_words_int(n):
    """Whole number in words (used for the crore/lakh/thousand groups)."""
    if n < 1000:
        return _words_999(n)
    parts = []
    for size, name in ((10 ** 7, "Crore"), (10 ** 5, "Lakh"), (1000, "Thousand")):
        q, n = divmod(n, size)
        if q:
            parts.append(f"{amount_in_words_int(q)} {name}")
    if n:
        parts.append(_words_999(n))
    return " ".join(parts)


def to_signed_money(v):
    """Like to_money but keeps a minus sign (opening balances can be advances)."""
    try:
        return Decimal(str(v).replace(",", "").strip() or "0").quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return Decimal("0")
