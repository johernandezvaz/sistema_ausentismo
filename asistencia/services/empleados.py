from datetime import timedelta
from itertools import groupby

from django.db.models import Q

from ..models import Asignacion, Empleado
from .calendario import Calendario, dias_laborables, rango_fechas


def visibles(departamentos):
    """Empleados que han estado en los departamentos dados (None = todos)."""
    if departamentos is None:
        return Empleado.objects.all()
    return Empleado.objects.filter(
        pk__in=Asignacion.objects.filter(departamento__in=departamentos).values("empleado")
    )


def buscar(departamentos, texto, limite=15):
    """Coincidencias por número o nombre; cada palabra debe aparecer."""
    qs = visibles(departamentos).select_related("departamento")
    for palabra in texto.split():
        qs = qs.filter(Q(numero__icontains=palabra) | Q(nombre__icontains=palabra))
    return qs.order_by("-activo", "nombre")[:limite]


def calendario_periodo(empleado, filtros):
    """Meses del periodo con el estado de cada día: laborable, descanso, ausencia o fuera."""
    cal = Calendario()
    laborables = {fecha: depto for fecha, depto, _ in dias_laborables(empleado, filtros.desde, filtros.hasta, cal)}
    ajenos = set()
    if filtros.departamentos is not None:
        ajenos = {f for f, d in laborables.items() if d not in filtros.departamentos}
        laborables = {f: d for f, d in laborables.items() if f not in ajenos}
    # Aquí sí se muestran los tipos que no cuentan como ausentismo
    dias = empleado.dias_ausencia.filter(fecha__range=(filtros.desde, filtros.hasta)).select_related("tipo")
    if filtros.tipo:
        dias = dias.filter(tipo=filtros.tipo)
    tipos = {d.fecha: d.tipo for d in dias if d.fecha in laborables}

    def estado(fecha):
        if fecha in tipos:
            tipo = tipos[fecha]
            return {"clase": "ausencia", "tipo": tipo, "titulo": tipo.nombre}
        if fecha in laborables:
            return {"clase": "", "titulo": "Día laborable"}
        if fecha in cal.inhabiles:
            return {"clase": "descanso", "titulo": cal.inhabiles[fecha]}
        if fecha in ajenos:
            return {"clase": "fuera", "titulo": "En otro departamento"}
        vigente = fecha >= empleado.fecha_ingreso and not (empleado.fecha_baja and fecha > empleado.fecha_baja)
        if filtros.desde <= fecha <= filtros.hasta and vigente:
            return {"clase": "descanso", "titulo": "Descanso"}
        return {"clase": "fuera", "titulo": "Fuera del periodo"}

    meses = []
    inicio = filtros.desde.replace(day=1)
    fin = (filtros.hasta.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    for _, fechas in groupby(rango_fechas(inicio, fin), key=lambda f: (f.year, f.month)):
        fechas = list(fechas)
        meses.append(
            {
                "fecha": fechas[0],
                "huecos": range(fechas[0].weekday()),
                "dias": [{"fecha": f, **estado(f)} for f in fechas],
            }
        )
    return meses, sorted(set(tipos.values()), key=lambda t: t.orden)
