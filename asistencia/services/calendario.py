from datetime import timedelta
from itertools import accumulate

from ..models import Configuracion, DiaInhabil, Turno

UN_DIA = timedelta(days=1)


def rango_fechas(desde, hasta):
    for n in range((hasta - desde).days + 1):
        yield desde + timedelta(days=n)


class Calendario:
    """Turnos, días inhábiles y configuración cargados una sola vez."""

    def __init__(self, conf=None):
        conf = conf or Configuracion.actual()
        self.inhabiles = dict(DiaInhabil.objects.values_list("fecha", "descripcion"))
        self.turnos = {t.pk: t for t in Turno.objects.all()}
        self.semanas = {pk: t.dias_laborables for pk, t in self.turnos.items()}
        self.semanas[None] = conf.dias_laborables

    def labora(self, turno_id, fecha):
        return fecha.weekday() in self.semanas[turno_id] and fecha not in self.inhabiles


class ContadorDias:
    """Cuenta días laborables por turno en tiempo constante dentro de un periodo."""

    def __init__(self, cal, desde, hasta):
        self.desde, self.hasta = desde, hasta
        fechas = list(rango_fechas(desde, hasta))
        self._acumulado = {
            turno: [0, *accumulate(int(cal.labora(turno, f)) for f in fechas)] for turno in cal.semanas
        }

    def dias(self, turno_id, desde, hasta):
        desde, hasta = max(desde, self.desde), min(hasta, self.hasta)
        if desde > hasta:
            return 0
        acumulado = self._acumulado[turno_id]
        return acumulado[(hasta - self.desde).days + 1] - acumulado[(desde - self.desde).days]


def recortar(desde, hasta, *limites):
    """Intersecta un rango con otros; un límite None queda abierto. Devuelve None si no hay cruce."""
    for inicio, fin in limites:
        if inicio and inicio > desde:
            desde = inicio
        if fin and fin < hasta:
            hasta = fin
    return (desde, hasta) if desde <= hasta else None


def dias_laborables(empleado, desde, hasta, cal=None):
    """[(fecha, departamento_id, turno_id)] que el empleado debía laborar, según su asignación en cada fecha."""
    cal = cal or Calendario()
    dias = []
    for asig in sorted(empleado.asignaciones.all(), key=lambda a: a.desde):
        tramo = recortar(
            desde, hasta, (asig.desde, asig.hasta), (empleado.fecha_ingreso, empleado.fecha_baja)
        )
        if tramo:
            dias += [(f, asig.departamento_id, asig.turno_id) for f in rango_fechas(*tramo) if cal.labora(asig.turno_id, f)]
    return dias
