from django.http import Http404, HttpResponse
from django.shortcuts import render

from ..forms.importacion import ImportarForm
from ..permisos import superadmin_requerido
from ..services import importacion
from .comunes import XLSX

MAX_ERRORES = 500


@superadmin_requerido
def importar(request):
    form = ImportarForm(request.POST or None, request.FILES or None)
    resultado = None
    if request.method == "POST" and form.is_valid():
        datos = form.cleaned_data
        try:
            resultado = importacion.importar(
                datos["clase"],
                datos["archivo"],
                request.user,
                datos["solo_validar"],
                datos["fecha_ingreso"] if datos["clase"] == "empleados" else None,
            )
        except importacion.ArchivoInvalido as e:
            form.add_error("archivo", str(e))
    return render(
        request,
        "importar.html",
        {
            "seccion": "importar",
            "form": form,
            "clase": form["clase"].value() or "empleados",
            "r": resultado,
            "errores": resultado.errores[:MAX_ERRORES] if resultado else [],
        },
    )


@superadmin_requerido
def plantilla(request, clase):
    if clase not in importacion.COLUMNAS:
        raise Http404
    respuesta = HttpResponse(content_type=XLSX)
    respuesta["Content-Disposition"] = f'attachment; filename="plantilla_{clase}.xlsx"'
    importacion.crear_plantilla(clase).save(respuesta)
    return respuesta
