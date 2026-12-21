from datetime import date

from django import forms
from django.utils import timezone

from ..services.importacion import COLUMNAS

MAX_MB = 10


class ImportarForm(forms.Form):
    clase = forms.ChoiceField(choices=[(c, c.capitalize()) for c in COLUMNAS], initial="empleados")
    archivo = forms.FileField(error_messages={"required": "Elige un archivo .xlsx o .csv."})
    solo_validar = forms.BooleanField(required=False)
    fecha_ingreso = forms.DateField(
        required=False,
        initial=lambda: date(timezone.localdate().year + (timezone.localdate().month > 1), 1, 1),
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]
        if archivo.size > MAX_MB * 1024 * 1024:
            raise forms.ValidationError(f"El archivo excede {MAX_MB} MB.")
        return archivo
