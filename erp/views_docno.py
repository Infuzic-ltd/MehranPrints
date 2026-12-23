"""Change a document's number (quotation, invoice, challan, …) – see erp/numbering.py."""
from django.apps import apps
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .access import require
from .numbering import KINDS, NumberError, change_number


@require_POST
@require()
def change_docno(request, kind, pk):
    if kind not in KINDS:
        raise Http404
    model_name, field, feature, label = KINDS[kind]
    nxt = request.POST.get("next") or "/"
    if not url_has_allowed_host_and_scheme(nxt, {request.get_host()}, require_https=request.is_secure()):
        nxt = "/"
    if not request.member.has(feature):
        messages.error(request, f"You don't have access to change the {label.lower()}")
        return redirect(nxt)
    obj = get_object_or_404(apps.get_model("erp", model_name), pk=pk)
    try:
        old, new = change_number(kind, obj, request.POST.get("value"), request.member)
    except NumberError as e:
        messages.error(request, f"{label} not changed: {e}")
        return redirect(nxt)
    if old != new:
        if kind == "job":
            apps.get_model("erp", "Event").objects.create(order=obj, title=f"Job no. changed from {old} to {new}",
                                                          member=request.member)
        messages.success(request, f"{label} changed from {old} to {new}. {old} stays reserved and won't be given to another document.")
    return redirect(nxt)
