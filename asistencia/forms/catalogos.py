from django import forms
from django.db.models import Q

from ..models import DIAS_SEMANA, Configuracion, Departamento, DiaInhabil, Empleado, TipoAusentismo, Turno
from .incidencia import FechaInput


class Seccion:
    """Grupo de campos del formulario; las casillas se muestran juntas en un recuadro."""

    def __init__(self, form, campos, titulo="", descripcion="", casillas=False):
        self.campos = [form[c] for c in campos]
        self.titulo, self.descripcion, self.casillas = titulo, descripcion, casillas


class CatalogoForm(forms.ModelForm):
    # Campos que ocupan las dos columnas
    anchos = ()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre in self.anchos:
            self.fields[nombre].ancho = True

    def secciones(self):
        return [Seccion(self, [c for c in self.fields if c not in DIAS_SEMANA])]


class DepartamentoForm(CatalogoForm):
    class Meta:
        model = Departamento
        fields = ["clave", "nombre", "activo"]


class TurnoForm(CatalogoForm):
    class Meta:
        model = Turno
        fields = ["clave", "nombre", *DIAS_SEMANA, "activo"]

    def secciones(self):
        return [
            Seccion(self, ["clave", "nombre"]),
            Seccion(
                self,
                DIAS_SEMANA,
                "Días que labora",
                "Cambiar los días recalcula también el historial de este turno. Si el horario cambia "
                "a partir de una fecha, crea otro turno y reasigna a los empleados.",
                casillas=True,
            ),
            Seccion(self, ["activo"]),
        ]


class EmpleadoForm(CatalogoForm):
    vigente_desde = forms.DateField(
        label="Cambio vigente desde",
        required=False,
        widget=FechaInput,
        help_text="Fecha en que aplica el nuevo departamento o turno (vacío = hoy). "
        "Las ausencias anteriores se quedan en el departamento previo.",
    )
    anchos = ("nombre",)

    class Meta:
        model = Empleado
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
        widgets = {"fecha_ingreso": FechaInput, "fecha_baja": FechaInput}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        actual = self.instance
        self.fields["departamento"].queryset = Departamento.objects.filter(
            Q(activo=True) | Q(pk=actual.departamento_id)
        )
        self.fields["departamento"].empty_label = "Elige un departamento"
        self.fields["turno"].queryset = Turno.objects.filter(Q(activo=True) | Q(pk=actual.turno_id))
        self.fields["turno"].empty_label = "Sin turno"
        if not actual.pk:
            # En el alta la asignación empieza en la fecha de ingreso
            del self.fields["vigente_desde"]

    def save(self, commit=True):
        empleado = super().save(commit=False)
        if commit:
            empleado.save(vigente_desde=self.cleaned_data.get("vigente_desde"))
        return empleado


class TipoAusentismoForm(CatalogoForm):
    class Meta:
        model = TipoAusentismo
        fields = ["clave", "nombre", "orden", "cuenta_como_ausentismo", "activo"]
        help_texts = {
            "orden": "Del 1 al 8, si cuenta como ausentismo, el tipo tiene color propio; el resto se agrupa en «Otros».",
            "cuenta_como_ausentismo": "Si se desmarca, se registra pero no suma al % de ausentismo.",
        }


class DiaInhabilForm(CatalogoForm):
    anchos = ("descripcion",)

    class Meta:
        model = DiaInhabil
        fields = ["fecha", "descripcion"]
        widgets = {"fecha": FechaInput}
        help_texts = {"fecha": "Al guardarlo se recalculan las incidencias que cruzan esa fecha."}


class ConfiguracionForm(CatalogoForm):
    class Meta:
        model = Configuracion
        fields = [*DIAS_SEMANA, "umbral_meta", "umbral_vigilancia", "periodos_hasta_hoy"]
        widgets = {
            "umbral_meta": forms.NumberInput(attrs={"step": "0.01"}),
            "umbral_vigilancia": forms.NumberInput(attrs={"step": "0.01"}),
        }

    def secciones(self):
        return [
            Seccion(
                self,
                DIAS_SEMANA,
                "Días laborables de empleados sin turno",
                "Cambiarlos recalcula las incidencias de los empleados que no tienen turno.",
                casillas=True,
            ),
            Seccion(self, ["umbral_meta", "umbral_vigilancia"], "Semáforo"),
            Seccion(self, ["periodos_hasta_hoy"], "Periodos"),
        ]
