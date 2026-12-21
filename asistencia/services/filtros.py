from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import urlencode

from django.utils import timezone
from django.utils.dateparse import parse_date

from ..models import Configuracion, Departamento, TipoAusentismo, Turno

MAX_DIAS_PERIODO = 366 * 5
PERSONALIZADO = "personalizado"


def periodos(hoy=None, hasta_hoy=True):
    """Periodos predefinidos: {clave: (etiqueta, desde, hasta)}."""
    hoy = hoy or timezone.localdate()
    inicio_mes = hoy.replace(day=1)
    fin_anterior = inicio_mes - timedelta(days=1)
    fin_mes = (inicio_mes + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return {
        "mes": ("Este mes", inicio_mes, hoy if hasta_hoy else fin_mes),
        "mes_anterior": ("Mes anterior", fin_anterior.replace(day=1), fin_anterior),
        "90d": ("90 días", hoy - timedelta(days=89), hoy),
        "anio": ("Este año", date(hoy.year, 1, 1), hoy if hasta_hoy else date(hoy.year, 12, 31)),
    }


@dataclass
class Filtros:
    desde: date
    hasta: date
    departamento: Departamento | None = None
    tipo: TipoAusentismo | None = None
    turno: Turno | None = None
    permitidos: list | None = None  # departamentos del supervisor; None = todos
    periodo: str = PERSONALIZADO
    error: str = ""
    hasta_hoy: bool = True

    @property
    def departamentos(self):
        """Ids a consultar; None = todos."""
        return [self.departamento.pk] if self.departamento else self.permitidos

    def query(self, **cambios):
        datos = {
            "periodo": self.periodo,
            "desde": self.desde.isoformat(),
            "hasta": self.hasta.isoformat(),
            "departamento": self.departamento.pk if self.departamento else "",
            "tipo": self.tipo.pk if self.tipo else "",
            "turno": self.turno.pk if self.turno else "",
            **cambios,
        }
        return urlencode({k: v for k, v in datos.items() if v not in ("", None)})

    @property
    def query_periodo(self):
        """Solo el periodo, para enlazar a los detalles."""
        return self.query(departamento="", tipo="")

    def segmentos(self):
        """Opciones del control de periodo."""
        opciones = periodos(hasta_hoy=self.hasta_hoy)
        return [
            {
                "clave": clave,
                "etiqueta": etiqueta,
                "activo": clave == self.periodo,
                "desde": desde.isoformat(),
                "hasta": hasta.isoformat(),
            }
            for clave, (etiqueta, desde, hasta) in opciones.items()
        ]


def leer_filtros(datos, permitidos=None, hasta_hoy=None):
    """Construye los filtros desde la URL; lo inválido cae al valor por defecto."""
    if hasta_hoy is None:
        hasta_hoy = Configuracion.actual().periodos_hasta_hoy
    opciones = periodos(hasta_hoy=hasta_hoy)
    _, desde_mes, hasta_mes = opciones["mes"]
    desde, hasta = _fecha(datos.get("desde")), _fecha(datos.get("hasta"))
    error = ""
    if (datos.get("desde") and not desde) or (datos.get("hasta") and not hasta):
        error = "Alguna fecha no es válida; se muestra el mes actual."
    elif desde and hasta and desde > hasta:
        error = "La fecha inicial es posterior a la final; se muestra el mes actual."
    elif desde and hasta and (hasta - desde).days > MAX_DIAS_PERIODO:
        error = "El periodo no puede exceder 5 años; se muestra el mes actual."
    if error or not (desde and hasta):
        desde, hasta = desde_mes, hasta_mes

    # "Este mes" y "Este año" coinciden en enero: se respeta el elegido
    iguales = [clave for clave, (_, d, h) in opciones.items() if (d, h) == (desde, hasta)]
    elegido = datos.get("periodo")
    periodo = elegido if elegido in iguales else (iguales or [PERSONALIZADO])[0]

    deptos = Departamento.objects.all()
    if permitidos is not None:
        deptos = deptos.filter(pk__in=permitidos)
    return Filtros(
        desde=desde,
        hasta=hasta,
        departamento=_objeto(deptos, datos.get("departamento")),
        tipo=_objeto(TipoAusentismo.objects.all(), datos.get("tipo")),
        turno=_objeto(Turno.objects.all(), datos.get("turno")),
        permitidos=permitidos,
        periodo=periodo,
        error=error,
        hasta_hoy=hasta_hoy,
    )


def _fecha(texto):
    try:
        return parse_date(texto or "")
    except ValueError:
        return None


def _objeto(qs, pk):
    return qs.filter(pk=pk).first() if pk and pk.isdecimal() and len(pk) < 19 else None
