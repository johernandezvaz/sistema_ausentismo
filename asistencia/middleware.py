from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse

from .permisos import debe_cambiar_contrasena


class ContrasenaTemporalMiddleware:
    """Con contraseña temporal solo se puede cambiarla o cerrar sesión."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.permitidas = {reverse("cambiar_contrasena"), reverse("logout")}

    def __call__(self, request):
        if request.path not in self.permitidas and debe_cambiar_contrasena(request.user):
            if request.headers.get("Sec-Fetch-Mode") == "cors":
                return JsonResponse({"error": "Cambia tu contraseña temporal para continuar."}, status=403)
            return redirect("cambiar_contrasena")
        return self.get_response(request)
