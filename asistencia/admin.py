from django import forms
from django.contrib import admin
from django.contrib.admin.widgets import AdminDateWidget
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from .models import (
    DIAS_SEMANA,
    Asignacion,
    Configuracion,
    Departamento,
    DiaInhabil,
    Empleado,
    Incidencia,
    PerfilUsuario,
    TipoAusentismo,
    Turno,
)

Usuario = get_user_model()
admin.site.unregister(Usuario)


class PerfilInline(admin.StackedInline):
    model = PerfilUsuario
    can_delete = False
    filter_horizontal = ["departamentos"]


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    inlines = [PerfilInline]
    list_display = ["username", "first_name", "last_name", "rol", "is_active"]
    list_select_related = ["perfil"]
    list_filter = ["perfil__rol", "is_active"]

    @admin.display(description="rol")
    def rol(self, obj):
        perfil = getattr(obj, "perfil", None)
        return perfil.get_rol_display() if perfil else "—"

    def has_add_permission(self, request):
        # Las altas se hacen en la pantalla Usuarios, con contraseña temporal
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    def user_change_password(self, request, id, form_url=""):
        respuesta = super().user_change_password(request, id, form_url)
        # La contraseña que pone alguien más también es temporal
        if request.method == "POST" and respuesta.status_code == 302 and str(request.user.pk) != id:
            PerfilUsuario.objects.filter(usuario=id).update(debe_cambiar_contrasena=True)
        return respuesta


@admin.register(Departamento)
class DepartamentoAdmin(admin.ModelAdmin):
    list_display = ["clave", "nombre", "activo"]
    list_filter = ["activo"]
    search_fields = ["clave", "nombre"]


@admin.register(Turno)
class TurnoAdmin(admin.ModelAdmin):
    list_display = ["clave", "nombre", "dias_texto", "activo"]
    list_filter = ["activo"]
    search_fields = ["clave", "nombre"]
    fieldsets = [
        (None, {"fields": ["clave", "nombre", "activo"]}),
        (
            "Días que labora",
            {
                "fields": [DIAS_SEMANA],
                "description": "Cambiar los días recalcula también el historial de este turno. "
                "Si el horario cambia a partir de una fecha, crea otro turno y reasigna a los empleados.",
            },
        ),
    ]

    @admin.display(description="días")
    def dias_texto(self, obj):
        return obj.dias_texto


class EmpleadoForm(forms.ModelForm):
    vigente_desde = forms.DateField(
        label="Cambio vigente desde",
        required=False,
        widget=AdminDateWidget,
        help_text="Fecha en que aplica el nuevo departamento o turno (vacío = hoy). "
        "Las ausencias anteriores se quedan en el departamento previo.",
    )

    class Meta:
        model = Empleado
        fields = "__all__"


class AsignacionInline(admin.TabularInline):
    model = Asignacion
    extra = 0
    can_delete = False
    fields = readonly_fields = ["departamento", "turno", "desde", "hasta"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Empleado)
class EmpleadoAdmin(admin.ModelAdmin):
    form = EmpleadoForm
    inlines = [AsignacionInline]
    list_display = ["numero", "nombre", "departamento", "turno", "puesto", "fecha_ingreso", "fecha_baja", "activo"]
    list_filter = ["activo", "departamento", "turno"]
    list_select_related = ["departamento", "turno"]
    search_fields = ["numero", "nombre"]
    fields = [
        "numero",
        "nombre",
        "puesto",
        "departamento",
        "turno",
        "vigente_desde",
        "fecha_ingreso",
        "fecha_baja",
        "activo",
    ]

    def save_model(self, request, obj, form, change):
        obj.save(vigente_desde=form.cleaned_data.get("vigente_desde"))


@admin.register(TipoAusentismo)
class TipoAusentismoAdmin(admin.ModelAdmin):
    list_display = ["orden", "clave", "nombre", "color", "cuenta_como_ausentismo", "activo"]
    list_display_links = ["clave", "nombre"]
    list_filter = ["activo", "cuenta_como_ausentismo"]
    readonly_fields = ["color"]


@admin.register(Incidencia)
class IncidenciaAdmin(admin.ModelAdmin):
    list_display = ["empleado", "tipo", "fecha_inicio", "fecha_fin", "dias", "registrado_por"]
    list_filter = ["tipo", "empleado__departamento"]
    list_select_related = ["empleado", "tipo", "registrado_por"]
    search_fields = ["empleado__numero", "empleado__nombre"]
    autocomplete_fields = ["empleado"]
    date_hierarchy = "fecha_inicio"
    readonly_fields = ["dias", "registrado_por", "creado", "actualizado"]

    def save_model(self, request, obj, form, change):
        if not change:
            obj.registrado_por = request.user
        super().save_model(request, obj, form, change)


@admin.register(DiaInhabil)
class DiaInhabilAdmin(admin.ModelAdmin):
    list_display = ["fecha", "descripcion"]
    date_hierarchy = "fecha"


@admin.register(Configuracion)
class ConfiguracionAdmin(admin.ModelAdmin):
    fieldsets = [
        ("Días laborables (empleados sin turno)", {"fields": [DIAS_SEMANA]}),
        ("Semáforo", {"fields": ["umbral_meta", "umbral_vigilancia"]}),
        ("Periodos", {"fields": ["periodos_hasta_hoy"]}),
    ]

    def has_add_permission(self, request):
        return not Configuracion.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
