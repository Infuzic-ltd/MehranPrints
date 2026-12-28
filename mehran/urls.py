from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Mehran Prints – Setup"
admin.site.site_title = "Mehran Prints ERP"
admin.site.index_title = "Master data (machines, techniques, products, customers)"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("website.urls")),  # public homepage at "/" (staff are sent on to the ERP)
    path("", include("erp.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
