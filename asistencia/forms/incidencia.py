from django import forms
from django.db.models import Q

from ..models import Incidencia, TipoAusentismo
from ..services import empleados
from ..services.calendario import dias_laborables


class FechaInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class IncidenciaForm(forms.ModelForm):
    class Meta:
        model = Incidencia
        fields = ["empleado", "tipo", "fecha_inicio", "fecha_fin", "comentario"]
        widgets = {
            "empleado": forms.HiddenInput,
            "fecha_inicio": FechaInput,
            "fecha_fin": FechaInput,
            "comentario": forms.Textarea(attrs={"rows": 3, "maxlength": 255}),
        }
        error_messages = {"empleado": {"required": "Elige un empleado de la lista."}}

    def __init__(self, *args, departamentos=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.departamentos = departamentos
        self.fields["empleado"].queryset = empleados.visibles(departamentos)
        self.fields["tipo"].queryset = TipoAusentismo.objects.filter(Q(activo=True) | Q(pk=self.instance.tipo_id))
        self.fields["tipo"].empty_label = "Elige un tipo"

    def _post_clean(self):
        super()._post_clean()
        if self.errors or self.departamentos is None:
            return
        # El supervisor solo registra días dentro de sus departamentos
        inc = self.instance
        dias = dias_laborables(inc.empleado, inc.fecha_inicio, inc.fecha_fin)
        if not {depto for _, depto, _ in dias} <= set(self.departamentos):
            self.add_error("fecha_inicio", "En esas fechas el empleado no está en tus departamentos.")
