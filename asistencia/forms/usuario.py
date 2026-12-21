from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordChangeForm

from ..models import Departamento, PerfilUsuario


class UsuarioForm(forms.ModelForm):
    rol = forms.ChoiceField(choices=PerfilUsuario.Rol.choices, initial=PerfilUsuario.Rol.CONSULTA)
    departamentos = forms.ModelMultipleChoiceField(
        Departamento.objects.filter(activo=True), required=False, widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = get_user_model()
        fields = ["username", "first_name", "last_name", "email"]

    def clean_username(self):
        username = self.cleaned_data["username"]
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Ya existe un usuario con ese nombre.")
        return username

    def clean(self):
        datos = super().clean()
        if datos.get("rol") == PerfilUsuario.Rol.SUPERVISOR and not datos.get("departamentos"):
            self.add_error("departamentos", "Elige al menos un departamento para el supervisor.")
        return datos


class CambiarContrasenaForm(PasswordChangeForm):
    def clean(self):
        datos = super().clean()
        nueva = datos.get("new_password1")
        if nueva and nueva == datos.get("old_password"):
            self.add_error("new_password1", "La nueva contraseña debe ser distinta de la actual.")
        return datos
