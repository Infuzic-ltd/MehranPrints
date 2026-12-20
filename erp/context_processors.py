from django.conf import settings
from django.utils import timezone

from .access import Can, get_member


def erp_globals(request):
    hour = timezone.localtime().hour
    greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
    member = get_member(request.user) if hasattr(request, "user") else None
    new_rfqs = 0
    if member and member.has("rfq"):
        from .models import Enquiry
        new_rfqs = Enquiry.objects.filter(status="new").count()
    low_stock = 0
    if member and member.has("store") and not getattr(request, "_no_low_stock", False):
        from .models_store import Material, attach_stock
        low_stock = len([m for m in attach_stock(Material.objects.filter(active=True, min_stock__gt=0)) if m.is_low])
    return {"greeting": greeting, "now": timezone.localtime(), "me": member, "can": Can(member),
            "kiosk_idle": settings.KIOSK_IDLE_SECONDS, "new_rfqs": new_rfqs, "low_stock": low_stock}
