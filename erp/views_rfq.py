"""Enquiries (RFQ) → priced quotation → jobs."""
from urllib.parse import quote

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .access import require
from .helpers import parse_colors, resolve_customer, to_date, to_int, to_money
from .models import BODY_COLORS, Customer, Enquiry, EnquiryItem, Event, Order, ProductType, Technique
from .models_finance import BusinessProfile

POSITIONS = ["Front", "Back", "Front + Back", "Left chest", "Sleeve", "All over", "Leg", "Border"]


@require("rfq")
def rfq_list(request):
    qs = Enquiry.objects.select_related("customer").prefetch_related("items")
    st = request.GET.get("status", "")
    q = request.GET.get("q", "").strip()
    if st:
        qs = qs.filter(status=st)
    if q:
        qs = qs.filter(Q(rfq_no__icontains=q) | Q(quote_no__icontains=q) | Q(customer__name__icontains=q) |
                       Q(items__design_name__icontains=q)).distinct()
    counts = {k: Enquiry.objects.filter(status=k).count() for k, _ in Enquiry.STATUS}
    return render(request, "erp/rfq/list.html", {"enquiries": qs, "st": st, "q": q, "statuses": Enquiry.STATUS,
                                                 "counts": counts})


@require("rfq")
def rfq_new(request):
    if request.method == "POST":
        p = request.POST
        customer = resolve_customer(p)
        rows = [i for i in p.getlist("row") if p.get(f"items-{i}-design_name", "").strip()]
        if not customer or not rows:
            messages.warning(request, "Pick a customer and add at least one design.")
        else:
            e = Enquiry.objects.create(customer=customer, contact_person=p.get("contact_person", "")[:80],
                                       channel=p.get("channel", "whatsapp"), required_by=to_date(p.get("required_by")),
                                       notes=p.get("notes", ""), created_by=request.member)
            for i in rows:
                f = lambda k, d="": p.get(f"items-{i}-{k}", d)  # noqa: E731
                EnquiryItem.objects.create(
                    enquiry=e, design_name=f("design_name").strip()[:120],
                    product_type=get_object_or_404(ProductType, pk=to_int(f("product"))),
                    technique=get_object_or_404(Technique, pk=to_int(f("technique"))),
                    print_position=f("position", "Front")[:60], print_colors=to_int(f("print_colors"), 1) or 1,
                    print_size=f("print_size")[:40], quantity=to_int(f("qty"), 0) or 1,
                    body_colors=parse_colors(p.getlist(f"items-{i}-colors")),
                    reference=request.FILES.get(f"items-{i}-reference") or "", notes=f("notes")[:200],
                )
            messages.success(request, f"Enquiry {e.rfq_no} saved – now add prices.")
            return redirect("rfq_detail", pk=e.pk)
    return render(request, "erp/rfq/new.html", {
        "customers": Customer.objects.all(), "products": ProductType.objects.filter(is_active=True),
        "techniques": Technique.objects.filter(is_active=True), "body_colors": BODY_COLORS, "positions": POSITIONS,
        "channels": [c for c in Enquiry.CHANNELS if c[0] != "website"],  # website ones come in by themselves
    })


@require("rfq")
def rfq_detail(request, pk):
    e = get_object_or_404(Enquiry.objects.select_related("customer", "created_by", "quoted_by"), pk=pk)
    items = list(e.items.select_related("product_type", "technique"))
    if request.method == "POST":
        action = request.POST.get("action", "save")
        if action in ("save", "submit") and e.status in ("new", "quoted"):
            p = request.POST
            for it in items:
                it.unit_price = to_money(p.get(f"price-{it.pk}")) or None
                it.quantity = to_int(p.get(f"qty-{it.pk}"), 0) or it.quantity
                final = (p.get(f"final-{it.pk}") or "").strip()
                it.final_qty = (to_int(final, 0) or None) if final else None
                it.save(update_fields=["unit_price", "quantity", "final_qty"])
            e.print_expected_qty = p.get("print_expected_qty") == "1"
            e.print_final_qty = p.get("print_final_qty") == "1"
            e.screen_charges = to_money(p.get("screen_charges"))
            e.sample_charges = to_money(p.get("sample_charges"))
            e.delivery_days = to_int(p.get("delivery_days"), 0) or None  # empty = leave the line off
            e.valid_until = to_date(p.get("valid_until"))
            e.terms = p.get("terms", "")
            if action == "submit":
                if not all(it.unit_price for it in items):
                    e.save()
                    messages.warning(request, "Add a price for every design before submitting.")
                    return redirect("rfq_detail", pk=e.pk)
                e.issue_quote_no()
                e.status, e.quoted_at, e.quoted_by = "quoted", timezone.now(), request.member
                e.save()
                messages.success(request, f"Quotation {e.quote_no} ready – print it or send on WhatsApp.")
                return redirect(f"{reverse('quotation', args=[e.pk])}?print=1")
            e.save()
            messages.success(request, "Prices saved.")
        elif action == "accepted" and e.status == "quoted":
            e.status = "accepted"
            e.save(update_fields=["status"])
            messages.success(request, f"{e.quote_no} marked accepted 🎉")
        elif action == "lost" and e.status in ("new", "quoted"):
            e.status = "lost"
            e.save(update_fields=["status"])
            messages.info(request, f"{e.rfq_no} marked lost.")
        elif action == "reopen" and e.status in ("lost", "accepted"):
            e.status = "quoted" if e.quote_no else "new"
            e.save(update_fields=["status"])
        elif action == "convert" and e.status == "accepted":
            made = []
            for it in items:
                o = Order.objects.create(
                    customer=e.customer, product_type=it.product_type, technique=it.technique,
                    design_name=it.design_name, style_ref=e.quote_no, print_position=it.print_position,
                    quantity=it.job_qty, body_colors=it.body_colors, due_date=e.required_by,
                    artwork=it.reference.name if it.reference else "", enquiry_item=it, created_by=request.member)
                Event.objects.create(order=o, title=f"Job opened from quotation {e.quote_no}", stage_to="design",
                                     member=request.member)
                made.append(o.job_no)
            e.status = "converted"
            e.save(update_fields=["status"])
            messages.success(request, f"Created {len(made)} job(s): {', '.join(made)}")
        return redirect("rfq_detail", pk=e.pk)

    def wa_line(it):
        qty = f"{it.final_qty:,} pcs" if it.final_qty is not None else f"expected {it.quantity:,} pcs"
        return f"• {it.design_name} ({it.product_type}) – {qty} @ Rs {it.unit_price or 0:,.2f}/pc"
    total = (f"Total: Rs {e.grand_total:,.2f}" if e.grand_total is not None
             else "Total: depends on the final quantity")
    wa_text = (f"Assalam-o-Alaikum {e.contact_person or e.customer.name},\nQuotation {e.quote_no} from Mehran Prints:\n" +
               "\n".join(wa_line(it) for it in items) +
               f"\n{total}" + (f" · Delivery {e.delivery_days} days after approval." if e.delivery_days else ".")
               ) if e.quote_no else ""
    return render(request, "erp/rfq/detail.html", {
        "e": e, "items": items, "editable": e.status in ("new", "quoted"),
        "wa_link": f"https://wa.me/{e.customer.whatsapp}?text={quote(wa_text)}" if e.customer.whatsapp and wa_text else "",
        "jobs": Order.objects.filter(enquiry_item__enquiry=e),
    })


@require("rfq")
def quotation(request, pk):
    e = get_object_or_404(Enquiry.objects.select_related("customer", "quoted_by"), pk=pk)
    return render(request, "erp/rfq/quotation.html", {
        "e": e, "items": e.items.select_related("product_type", "technique"), "auto_print": request.GET.get("print") == "1",
        "bp_note": BusinessProfile.get().quotation_note,
    })
