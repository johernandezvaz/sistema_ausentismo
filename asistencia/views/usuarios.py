from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.views import PasswordChangeView
from django.shortcuts import get_object_or_404, render
from django.urls import reverse_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from ..forms.usuario import CambiarContrasenaForm, UsuarioForm
from ..models import PerfilUsuario
from ..permisos import superadmin_requerido
from ..services import usuarios as servicio


@superadmin_requerido
def lista(request):
    usuarios = (
        get_user_model().objects.select_related("perfil").prefetch_related("perfil__departamentos").order_by("username")
    )
    return render(request, "usuarios/lista.html", {"seccion": "usuarios", "usuarios": usuarios})


@superadmin_requerido
@never_cache
def crear(request):
    form = UsuarioForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        datos = form.cleaned_data
        temporal = servicio.crear_usuario(form.instance, datos["rol"], datos["departamentos"])
        return _mostrar_temporal(request, form.instance, temporal, "Usuario creado")
    return render(request, "usuarios/formulario.html", {"seccion": "usuarios", "form": form})


@superadmin_requerido
@require_POST
@never_cache
def restablecer(request, pk):
    usuario = get_object_or_404(servicio.restablecibles(), pk=pk)
    return _mostrar_temporal(
        request, usuario, servicio.restablecer_contrasena(usuario), "Contraseña restablecida"
    )


def _mostrar_temporal(request, usuario, temporal, titulo):
    """La contraseña solo se muestra en esta respuesta; no se guarda en texto."""
    return render(
        request,
        "usuarios/temporal.html",
        {"seccion": "usuarios", "usuario": usuario, "temporal": temporal, "titulo": titulo},
    )


class CambiarContrasena(PasswordChangeView):
    form_class = CambiarContrasenaForm
    template_name = "registration/cambiar_contrasena.html"
    success_url = reverse_lazy("dashboard")

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        PerfilUsuario.objects.filter(usuario=self.request.user).update(debe_cambiar_contrasena=False)
        messages.success(self.request, "Contraseña actualizada")
        return respuesta
