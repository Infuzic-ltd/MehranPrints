from django.contrib import admin

from . import models as m


@admin.register(m.Technique)
class TechniqueAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "color", "is_active")
    list_editable = ("is_active",)


@admin.register(m.ProductType)
class ProductTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "is_active")
    list_editable = ("is_active",)


@admin.register(m.Machine)
class MachineAdmin(admin.ModelAdmin):
    list_display = ("name", "model_name", "spec", "kind", "status", "target_per_shift", "sort")
    list_editable = ("status", "target_per_shift", "sort")
    list_filter = ("kind", "status")


@admin.register(m.Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "contact_person", "whatsapp", "city", "buyer_market")
    search_fields = ("name", "contact_person", "city")


class SampleInline(admin.TabularInline):
    model = m.SampleRound
    extra = 0


class LotInline(admin.TabularInline):
    model = m.StockLot
    extra = 0


class RunInline(admin.TabularInline):
    model = m.ProductionRun
    extra = 0


@admin.register(m.Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("job_no", "design_name", "customer", "product_type", "technique", "quantity", "stage", "due_date")
    list_filter = ("stage", "technique", "product_type", "customer")
    search_fields = ("job_no", "design_name", "style_ref")
    inlines = [SampleInline, LotInline, RunInline]


@admin.register(m.Delivery)
class DeliveryAdmin(admin.ModelAdmin):
    list_display = ("challan_no", "kind", "order", "qty", "created_at")
    list_filter = ("kind",)


admin.site.register([m.Event, m.ScreenSet, m.QualityCheck])


@admin.register(m.MachineLog)
class MachineLogAdmin(admin.ModelAdmin):
    list_display = ("machine", "status", "started_at", "ended_at", "order", "est_minutes", "issue", "member")
    list_filter = ("status", "machine")
    date_hierarchy = "started_at"
# Team members are managed in the app (/team/) so permissions stay in one place.


# ---- accounts & billing (day-to-day work happens in the app; admin is for corrections)
class InvoiceLineInline(admin.TabularInline):
    model = m.InvoiceLine
    extra = 0


@admin.register(m.Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("invoice_no", "customer", "date", "due_date", "status")
    list_filter = ("status", "customer")
    search_fields = ("invoice_no", "customer__name", "po_ref")
    inlines = [InvoiceLineInline]


@admin.register(m.Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("receipt_no", "customer", "invoice", "date", "amount", "method", "account")
    list_filter = ("method", "account")
    search_fields = ("receipt_no", "customer__name", "reference")


@admin.register(m.Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("expense_no", "date", "category", "amount", "account", "paid_to", "member")
    list_filter = ("category", "account")
    search_fields = ("expense_no", "paid_to", "description")


admin.site.register([m.MoneyAccount, m.ExpenseCategory, m.Transfer, m.BusinessProfile])


# ---- raw-material store, vendor bills, vendor payments (corrections only)
@admin.register(m.Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "phone", "payment_days", "active")
    search_fields = ("name", "contact_person", "phone")


@admin.register(m.Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ("name", "urdu", "kind", "unit", "opening_qty", "min_stock", "last_rate", "active")
    list_filter = ("kind", "active")
    search_fields = ("name", "urdu")


class ReceiptLineInline(admin.TabularInline):
    model = m.ReceiptLine
    extra = 0


@admin.register(m.MaterialReceipt)
class MaterialReceiptAdmin(admin.ModelAdmin):
    list_display = ("grn_no", "vendor", "date", "vendor_challan", "received_by")
    list_filter = ("vendor",)
    search_fields = ("grn_no", "vendor__name", "vendor_challan")
    inlines = [ReceiptLineInline]


@admin.register(m.MaterialIssue)
class MaterialIssueAdmin(admin.ModelAdmin):
    list_display = ("issue_no", "date", "material", "qty", "unit_cost", "cost_pending", "order", "machine", "member")
    list_filter = ("material__kind", "cost_pending")
    search_fields = ("issue_no", "material__name", "order__job_no")


class VendorBillLineInline(admin.TabularInline):
    model = m.VendorBillLine
    extra = 0


@admin.register(m.VendorBill)
class VendorBillAdmin(admin.ModelAdmin):
    list_display = ("bill_no", "vendor", "vendor_bill_no", "date", "due_date", "status")
    list_filter = ("status", "vendor")
    search_fields = ("bill_no", "vendor__name", "vendor_bill_no")
    inlines = [VendorBillLineInline]


@admin.register(m.VendorPayment)
class VendorPaymentAdmin(admin.ModelAdmin):
    list_display = ("payment_no", "vendor", "bill", "date", "amount", "method", "account")
    list_filter = ("method", "account")
    search_fields = ("payment_no", "vendor__name", "reference")
admin.site.register(m.DocNoChange)
