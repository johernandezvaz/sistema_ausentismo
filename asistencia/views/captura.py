from urllib.parse import urlencode

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date

from ..models import TipoAusentismo
from ..permisos import ADMIN, SUPERVISOR, departamentos_para, rol_requerido
from ..services.captura import filas_captura, guardar_captura
from ..services.incidencias import es_editable


@rol_requerido(ADMIN, SUPERVISOR)
def captura(request):
    datos = request.POST if request.method == "POST" else request.GET
    departamentos = list(departamentos_para(request).filter(activo=True))
    departamento = next((d for d in departamentos if str(d.pk) == datos.get("departamento")), None)
    if departamento is None and request.method == "GET" and departamentos:
        departamento = departamentos[0]
    try:
        fecha = parse_date(datos.get("fecha", ""))
    except ValueError:
        fecha = None

    if request.method == "POST":
        if not (departamento and fecha):
            messages.error(request, "No se guardó: el departamento o la fecha no son válidos.")
            return redirect("captura")
        marcadas, conflictos = guardar_captura(departamento, fecha, request.POST, request.user)
        messages.success(request, f"Captura guardada · {marcadas} incidencia{'' if marcadas == 1 else 's'}")
        if conflictos:
            messages.error(request, f"Sin guardar porque alguien más las modificó: {', '.join(conflictos)}.")
        consulta = urlencode({"departamento": departamento.pk, "fecha": fecha.isoformat()})
        return redirect(f"{reverse('captura')}?{consulta}")

    fecha = fecha or timezone.localdate()
    filas, descansan = filas_captura(departamento, fecha) if departamento else ([], 0)
    for fila in filas:
        fila.editable = fila.bloqueada and es_editable(fila.incidencia, request.deptos)
    return render(
        request,
        "captura.html",
        {
            "seccion": "captura",
            "departamentos": departamentos,
            "departamento": departamento,
            "fecha": fecha,
            "filas": filas,
            "descansan": descansan,
            "tipos": TipoAusentismo.objects.filter(activo=True),
        },
    )
