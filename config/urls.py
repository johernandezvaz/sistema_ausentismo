from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Asistencia · Catálogos"
admin.site.site_title = "Asistencia"
admin.site.index_title = "Administración"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("asistencia.urls")),
]
