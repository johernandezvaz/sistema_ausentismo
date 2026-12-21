from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta
from functools import cached_property

from django.db.models import Count, Q

from ..models import Asignacion, Configuracion, Departamento, IncidenciaDia, TipoAusentismo
from .calendario import Calendario, ContadorDias, recortar

ESTADOS = {"ok": "En meta", "warning": "Vigilancia", "critical": "Fuera de meta"}
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
DIAS_TENDENCIA_SEMANAL = 62


def porcentaje(parte, total):
    return parte / total * 100 if total else None


def semaforo(pct, conf):
    if pct is None:
        return None
    if pct <= conf.umbral_meta:
        return "ok"
    return "warning" if pct <= conf.umbral_vigilancia else "critical"


@dataclass
class Acumulado:
    """Días programados y de ausencia de una persona, un departamento o el total."""

    programados: int = 0
    por_tipo: Counter = field(default_factory=Counter)
    estado: str | None = None
    desglose: list = field(default_factory=list)

    @property
    def ausencias(self):
        return self.por_tipo.total()

    @property
    def pct(self):
        return porcentaje(self.ausencias, self.programados)

    @property
    def estado_texto(self):
        return ESTADOS.get(self.estado)


@dataclass
class FilaPersona(Acumulado):
    pk: int = 0
    numero: str = ""
    nombre: str = ""
    puesto: str = ""
    activo: bool = True
    eventos: int = 0
    departamentos: list = field(default_factory=list)  # en orden cronológico dentro del periodo

    @property
    def departamento(self):
        return " → ".join(self.departamentos)


@dataclass
class FilaTurno(Acumulado):
    """Un turno, en total o dentro de un departamento."""

    pk: int | None = None
    nombre: str = ""
    plantilla: int = 0
    con_ausencia: int = 0


@dataclass
class FilaDepartamento(Acumulado):
    pk: int = 0
    nombre: str = ""
    plantilla: int = 0
    con_ausencia: int = 0
    pct_del_total: float | None = None


def filtrar_dias(filtros):
    """IncidenciaDia del periodo que cuentan como ausencia (o del tipo filtrado)."""
    qs = IncidenciaDia.objects.filter(fecha__range=(filtros.desde, filtros.hasta))
    if filtros.departamentos is not None:
        qs = qs.filter(departamento__in=filtros.departamentos)
    if filtros.turno:
        qs = qs.filter(turno=filtros.turno)
    if filtros.tipo:
        return qs.filter(tipo=filtros.tipo)
    return qs.filter(tipo__cuenta_como_ausentismo=True)


class Ausentismo:
    """Cálculo de ausentismo de un periodo con un número fijo de consultas."""

    def __init__(self, filtros, empleado=None):
        self.filtros = filtros
        self.conf = Configuracion.actual()
        self.general = Acumulado()
        self._tipos = {t.pk: t for t in TipoAusentismo.objects.all()}
        self._nombres = dict(Departamento.objects.values_list("pk", "nombre"))
        self._personas, self._deptos = {}, {}
        self._turnos, self._celdas = {}, {}  # por turno y por (departamento, turno)
        self._tramos = []
        self._dias = filtrar_dias(filtros)
        if empleado:
            self._dias = self._dias.filter(empleado=empleado)
        self._cal = Calendario(self.conf)
        self._contador = ContadorDias(self._cal, filtros.desde, filtros.hasta)
        self._sumar_programados(empleado)
        self._sumar_ausencias()
        self._cerrar()

    def _sumar_programados(self, empleado):
        f = self.filtros
        asigs = Asignacion.objects.filter(
            Q(hasta__isnull=True) | Q(hasta__gte=f.desde),
            Q(empleado__fecha_baja__isnull=True) | Q(empleado__fecha_baja__gte=f.desde),
            desde__lte=f.hasta,
            empleado__fecha_ingreso__lte=f.hasta,
        )
        if f.departamentos is not None:
            asigs = asigs.filter(departamento__in=f.departamentos)
        if f.turno:
            asigs = asigs.filter(turno=f.turno)
        if empleado:
            asigs = asigs.filter(empleado=empleado)
        for a in asigs.select_related("empleado").order_by("empleado__nombre", "empleado", "desde"):
            emp = a.empleado
            tramo = recortar(f.desde, f.hasta, (a.desde, a.hasta), (emp.fecha_ingreso, emp.fecha_baja))
            if not tramo:
                continue
            self._tramos.append((a.turno_id, *tramo))
            dias = self._contador.dias(a.turno_id, *tramo)

            persona = self._personas.get(emp.pk)
            if persona is None:
                persona = self._personas[emp.pk] = FilaPersona(
                    pk=emp.pk, numero=emp.numero, nombre=emp.nombre, puesto=emp.puesto, activo=emp.activo
                )
                persona._ids_depto, persona._claves = set(), set()
            nombre = self._nombres[a.departamento_id]
            if persona.departamentos[-1:] != [nombre]:
                persona.departamentos.append(nombre)

            depto = self._depto(a.departamento_id)
            if a.departamento_id not in persona._ids_depto:
                persona._ids_depto.add(a.departamento_id)
                depto.plantilla += 1
            turno, celda = self._turno(a.turno_id), self._celda(a.departamento_id, a.turno_id)
            for clave, fila in ((a.turno_id, turno), ((a.departamento_id, a.turno_id), celda)):
                if clave not in persona._claves:
                    persona._claves.add(clave)
                    fila.plantilla += 1
            for acumulado in (persona, depto, turno, celda, self.general):
                acumulado.programados += dias

    def _depto(self, pk):
        if pk not in self._deptos:
            self._deptos[pk] = FilaDepartamento(pk=pk, nombre=self._nombres[pk])
        return self._deptos[pk]

    def _turno(self, pk):
        if pk not in self._turnos:
            turno = self._cal.turnos.get(pk)
            self._turnos[pk] = FilaTurno(pk=pk, nombre=turno.nombre if turno else "Sin turno")
        return self._turnos[pk]

    def _celda(self, departamento, turno):
        if (departamento, turno) not in self._celdas:
            self._celdas[departamento, turno] = FilaTurno(pk=turno, nombre=self._turno(turno).nombre)
        return self._celdas[departamento, turno]

    def _sumar_ausencias(self):
        por_depto, por_turno, por_celda = set(), set(), set()
        filas = (
            self._dias.order_by().values_list("empleado", "departamento", "turno", "tipo").annotate(n=Count("pk"))
        )
        for empleado, departamento, turno, tipo, n in filas:
            por_depto.add((empleado, departamento))
            por_turno.add((empleado, turno))
            por_celda.add((empleado, departamento, turno))
            filas_suma = (self._personas[empleado], self._depto(departamento), self._turno(turno))
            for acumulado in (*filas_suma, self._celda(departamento, turno), self.general):
                acumulado.por_tipo[tipo] += n
        for _, departamento in por_depto:
            self._deptos[departamento].con_ausencia += 1
        for _, turno in por_turno:
            self._turnos[turno].con_ausencia += 1
        for _, departamento, turno in por_celda:
            self._celdas[departamento, turno].con_ausencia += 1
        eventos = self._dias.order_by().values_list("empleado").annotate(n=Count("incidencia", distinct=True))
        for empleado, n in eventos:
            self._personas[empleado].eventos = n

    def _cerrar(self):
        filas = (*self._personas.values(), *self._deptos.values(), *self._turnos.values(), *self._celdas.values())
        for acumulado in (self.general, *filas):
            # La meta es del ausentismo total: no aplica al filtrar un tipo
            if not self.filtros.tipo:
                acumulado.estado = semaforo(acumulado.pct, self.conf)
            acumulado.desglose = self._desglosar(acumulado)
        for depto in self._deptos.values():
            depto.pct_del_total = porcentaje(depto.ausencias, self.general.ausencias)

    def _desglosar(self, acumulado):
        total = acumulado.ausencias
        return [
            {"tipo": tipo, "dias": acumulado.por_tipo[pk], "pct": porcentaje(acumulado.por_tipo[pk], total)}
            for pk, tipo in self._tipos.items()
            if acumulado.por_tipo[pk]
        ]

    @property
    def personas(self):
        return list(self._personas.values())

    @cached_property
    def departamentos(self):
        """De mayor a menor % de ausentismo."""
        return sorted(self._deptos.values(), key=lambda d: (-(d.pct or 0), d.nombre))

    @cached_property
    def turnos(self):
        """En el orden del catálogo; "Sin turno" al final."""
        orden = {pk: n for n, pk in enumerate(self._cal.turnos)}
        return sorted(self._turnos.values(), key=lambda t: orden.get(t.pk, len(orden)))

    @cached_property
    def por_turno(self):
        """Departamentos (de mayor a menor %) con una celda por turno; None si no tiene ese turno."""
        return [
            {"departamento": d, "celdas": [self._celdas.get((d.pk, t.pk)) for t in self.turnos]}
            for d in self.departamentos
        ]

    @property
    def tipos(self):
        """Desglose general en el orden fijo del catálogo."""
        return self.general.desglose

    @property
    def tipo_principal(self):
        return max(self.tipos, key=lambda t: t["dias"], default=None)

    @cached_property
    def personas_con_ausencia(self):
        return sum(1 for p in self._personas.values() if p.ausencias)

    @property
    def mayor_departamento(self):
        return next((d for d in self.departamentos if d.ausencias), None)

    def top_personas(self, limite=10):
        con_ausencias = [p for p in self._personas.values() if p.ausencias]
        return sorted(con_ausencias, key=lambda p: (-p.ausencias, -(p.pct or 0), p.nombre))[:limite]

    @cached_property
    def tendencia(self):
        """% por semana si el periodo es ≤ 2 meses, por mes si es mayor."""
        f = self.filtros
        por_fecha = dict(self._dias.order_by().values_list("fecha").annotate(n=Count("pk")))
        puntos = []
        for etiqueta, desde, hasta in cortes(f.desde, f.hasta):
            programados = 0
            for turno, inicio, fin in self._tramos:
                tramo = recortar(desde, hasta, (inicio, fin))
                if tramo:
                    programados += self._contador.dias(turno, *tramo)
            ausencias = sum(n for fecha, n in por_fecha.items() if desde <= fecha <= hasta)
            puntos.append(
                {
                    "etiqueta": etiqueta,
                    "desde": desde,
                    "hasta": hasta,
                    "programados": programados,
                    "ausencias": ausencias,
                    "pct": porcentaje(ausencias, programados),
                }
            )
        return puntos

    @property
    def tendencia_semanal(self):
        return es_semanal(self.filtros.desde, self.filtros.hasta)


def es_semanal(desde, hasta):
    return (hasta - desde).days < DIAS_TENDENCIA_SEMANAL


def cortes(desde, hasta):
    """Divide el periodo en semanas (lunes a domingo) o meses: (etiqueta, desde, hasta)."""
    semanal = es_semanal(desde, hasta)
    inicio = desde
    while inicio <= hasta:
        if semanal:
            fin = inicio + timedelta(days=6 - inicio.weekday())
            etiqueta = f"{inicio:%d/%m}"
        else:
            fin = (inicio.replace(day=1) + timedelta(days=32)).replace(day=1) - timedelta(days=1)
            etiqueta = f"{MESES[inicio.month - 1]} {inicio.year}"
        fin = min(fin, hasta)
        yield etiqueta, inicio, fin
        inicio = fin + timedelta(days=1)
