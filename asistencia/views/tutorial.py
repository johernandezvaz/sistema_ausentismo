from django.http import JsonResponse
from django.views.decorators.http import require_POST

from ..tutorial import TUTORIAL_VERSION, marcar_visto


@require_POST
def visto(request):
    """Marca el tutorial como visto (al terminarlo u omitirlo). La protección CSRF la da el middleware."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Inicia sesión para continuar."}, status=403)
    # Un superusuario sin perfil no tiene dónde guardarlo: no se le crea uno
    guardado = bool(marcar_visto(request.user))
    return JsonResponse({"version": TUTORIAL_VERSION, "guardado": guardado})
