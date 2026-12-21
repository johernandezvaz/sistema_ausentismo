"""Importación desde .xlsx o .csv.

Para adaptar otro origen (p. ej. Namex) basta con agregar alias a las columnas.
"""
import csv
import io
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from zipfile import BadZipFile

from django.core.exceptions import ValidationError
from django.db import transaction
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils.exceptions import InvalidFileException

from ..models import Departamento, Empleado, Incidencia, TipoAusentismo, Turno
from .calendario import Calendario
from .incidencias import validar

MAX_FILAS = 20000
FILAS_ANTES_DEL_ENCABEZADO = 10

# Departamentos del sistema de RH → área (clave del departamento en este sistema).
# Se compara el inicio del texto ya normalizado; gana la primera regla que coincide.
AREAS_RH = [
    ("control_de_calidad", "CAL"),
    ("swat", "CAL"),
    ("pintura", "PIN"),
    ("servicios_tecnicos/moldes", "MOL"),
    ("servicios_tecnicos", "ING"),
    ("produccion", "MOL"),
    ("ingenieria", "ING"),
    ("mejora_continua", "ING"),
    ("materiales", "LOG"),
    ("servicio_al_cliente", "LOG"),
    ("recursos_humanos", "RRHH"),
    ("cocina", "RRHH"),
    ("finanzas", "ADM"),
    ("gerencia", "ADM"),
    ("sistemas", "ADM"),
]
FORMATOS_FECHA = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y")


class ArchivoInvalido(Exception):
    """El archivo no se puede leer o le faltan columnas."""


class ErrorCelda(Exception):
    def __init__(self, columna, motivo):
        super().__init__(motivo)
        self.columna, self.motivo = columna, motivo


def normalizar(texto):
    """Minúsculas, sin acentos y con guion bajo, para comparar encabezados y claves."""
    plano = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return "_".join(plano.lower().replace(".", " ").replace("_", " ").split())


def a_texto(valor):
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    return " ".join(str(valor).split())


def a_fecha(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    for formato in FORMATOS_FECHA:
        try:
            return datetime.strptime(str(valor).strip(), formato).date()
        except ValueError:
            continue
    raise ValueError("No es una fecha válida; usa dd/mm/aaaa.")


@dataclass
class Columna:
    nombre: str
    ejemplo: str
    requerida: bool = False
    convertir: Callable = a_texto
    alias: tuple = ()
    nota: str = ""


COLUMNAS = {
    "empleados": [
        Columna("numero_empleado", "1001", True, alias=("numero", "num", "no_empleado", "num_empleado")),
        Columna(
            "nombre",
            "Ana López Ruiz",
            True,
            alias=("nombre_completo", "nombre_del_empleado"),
            nota="También acepta «APELLIDO,APELLIDO, NOMBRES» como lo exporta RH.",
        ),
        Columna(
            "departamento",
            "MOL",
            True,
            alias=("dept_desc", "depto", "area"),
            nota="Clave o nombre del área; también acepta el departamento de RH (p. ej. PINTURA/OPERADORES).",
        ),
        Columna("turno", "1", nota="Clave o nombre. Sin turno se usan los días de la configuración."),
        Columna("puesto", "Operadora", nota="Vacío con un departamento de RH = se guarda ese departamento."),
        Columna(
            "fecha_ingreso",
            "15/01/2024",
            False,
            a_fecha,
            nota="dd/mm/aaaa. Vacía en un empleado nuevo = la fecha de inicio que elijas al importar.",
        ),
        Columna("fecha_baja", "", False, a_fecha, nota="Último día laborado. Vacía = sigue activo."),
        Columna(
            "vigente_desde",
            "",
            False,
            a_fecha,
            nota="Fecha en que aplica un cambio de departamento o turno. Vacía = hoy.",
        ),
    ],
    "incidencias": [
        Columna("numero_empleado", "1001", True, alias=("numero", "no_empleado", "num_empleado")),
        Columna("tipo", "1", True, alias=("tipo_ausentismo",), nota="Número de RH o nombre del tipo de ausentismo."),
        Columna("fecha_inicio", "03/02/2026", True, a_fecha, ("inicio", "fecha"), "dd/mm/aaaa"),
        Columna("fecha_fin", "04/02/2026", False, a_fecha, ("fin",), "Vacía = un solo día."),
        Columna("comentario", "Avisó por teléfono"),
    ],
}


@dataclass
class Resultado:
    solo_validar: bool
    total: int = 0
    creados: int = 0
    actualizados: int = 0
    sin_cambios: int = 0
    errores: list = field(default_factory=list)  # (fila, columna, motivo)

    @property
    def validas(self):
        return self.creados + self.actualizados + self.sin_cambios

    @property
    def con_error(self):
        return len({fila for fila, _, _ in self.errores})


def leer_archivo(archivo):
    """Devuelve las filas como listas de valores, incluido el encabezado."""
    nombre = archivo.name.lower()
    if nombre.endswith(".xlsx"):
        try:
            libro = load_workbook(archivo, read_only=True, data_only=True)
            filas = [list(f) for f in libro.worksheets[0].iter_rows(values_only=True)]
            libro.close()
            return filas
        except (BadZipFile, InvalidFileException, KeyError, ValueError, OSError, IndexError) as e:
            raise ArchivoInvalido("No se pudo abrir el archivo de Excel; guárdalo de nuevo como .xlsx.") from e
    if nombre.endswith(".csv"):
        crudo = archivo.read()
        try:
            texto = crudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = crudo.decode("cp1252", errors="replace")
        encabezado = texto.partition("\n")[0]
        separador = max(",;\t", key=encabezado.count)
        try:
            return list(csv.reader(io.StringIO(texto, newline=""), delimiter=separador))
        except csv.Error as e:
            raise ArchivoInvalido("El CSV está dañado o tiene un formato no reconocido.") from e
    raise ArchivoInvalido("Formato no admitido; usa .xlsx o .csv.")


def _buscar_encabezado(filas, columnas):
    """(índice de la fila de encabezado, mapa); tolera títulos o filas vacías arriba."""
    primer_error = None
    for n, fila in enumerate(filas[:FILAS_ANTES_DEL_ENCABEZADO]):
        try:
            return n, _mapear(fila, columnas)
        except ArchivoInvalido as e:
            primer_error = primer_error or e
    raise primer_error


def nombre_rh(texto):
    """«MARQUEZ,CAMPOS, JESUS ARTURO» → «Jesus Arturo Marquez Campos»; otro formato queda igual."""
    partes = [p.strip() for p in texto.split(",")]
    if len(partes) != 3 or not all(partes):
        return texto
    paterno, materno, nombres = partes
    return " ".join((nombres, paterno, materno)).title()


def _mapear(encabezado, columnas):
    """{índice: Columna} según nombre o alias."""
    por_nombre = {n: c for c in columnas for n in (c.nombre, *c.alias)}
    mapa = {}
    for i, celda in enumerate(encabezado):
        columna = por_nombre.get(normalizar(celda))
        if columna and columna not in mapa.values():
            mapa[i] = columna
    faltan = [c.nombre for c in columnas if c.requerida and c not in mapa.values()]
    if faltan:
        raise ArchivoInvalido(f"Faltan columnas obligatorias: {', '.join(faltan)}.")
    return mapa


def _convertir(valores, mapa):
    """Convierte una fila; devuelve (datos, errores)."""
    datos, errores = {}, []
    for i, columna in mapa.items():
        valor = valores[i] if i < len(valores) else None
        if valor is None or not str(valor).strip():
            if columna.requerida:
                errores.append((columna.nombre, "Es obligatorio."))
            continue
        try:
            datos[columna.nombre] = columna.convertir(valor)
        except ValueError as e:
            errores.append((columna.nombre, f"{e} Valor: «{valor}»."))
    return datos, errores


class _Catalogo:
    """Busca por clave o por nombre sin distinguir mayúsculas ni acentos."""

    def __init__(self, qs):
        objetos = list(qs)
        self.claves = {normalizar(o.clave): o for o in objetos}
        self.indice = {normalizar(o.nombre): o for o in objetos} | self.claves

    def buscar(self, columna, valor):
        objeto = self.indice.get(normalizar(valor))
        if objeto is None:
            raise ErrorCelda(columna, f"«{valor}» no existe en el catálogo.")
        return objeto

    def area_rh(self, valor):
        """Área que corresponde a un departamento de RH, o None."""
        texto = normalizar(valor)
        clave = next((area for inicio, area in AREAS_RH if texto.startswith(inicio)), None)
        return self.claves.get(normalizar(clave)) if clave else None


class _ImportadorEmpleados:
    # Nombre del campo del modelo → columna del archivo
    campos = {"numero": "numero_empleado"}

    def __init__(self, usuario, fecha_ingreso=None):
        self.fecha_ingreso = fecha_ingreso
        self.cal = Calendario()
        self.departamentos = _Catalogo(Departamento.objects.all())
        self.turnos = _Catalogo(Turno.objects.all())
        self.existentes = {e.numero: e for e in Empleado.objects.all()}
        self.vistos = set()

    def procesar(self, datos):
        numero = datos["numero_empleado"]
        if numero in self.vistos:
            raise ErrorCelda("numero_empleado", "El número está repetido en el archivo.")
        self.vistos.add(numero)
        nuevos = {
            campo: datos[campo] for campo in ("nombre", "puesto", "fecha_ingreso", "fecha_baja") if campo in datos
        }
        nuevos["nombre"] = nombre_rh(datos["nombre"])
        try:
            nuevos["departamento"] = self.departamentos.buscar("departamento", datos["departamento"])
        except ErrorCelda:
            area = self.departamentos.area_rh(datos["departamento"])
            if area is None:
                raise ErrorCelda(
                    "departamento", f"«{datos['departamento']}» no existe ni corresponde a un área conocida."
                ) from None
            nuevos["departamento"] = area
            nuevos.setdefault("puesto", datos["departamento"])
        if "turno" in datos:
            nuevos["turno"] = self.turnos.buscar("turno", datos["turno"])

        # Las celdas vacías conservan el valor actual
        empleado = self.existentes.get(numero)
        es_nuevo = empleado is None
        if es_nuevo and "fecha_ingreso" not in nuevos:
            if not self.fecha_ingreso:
                raise ErrorCelda("fecha_ingreso", "Es obligatoria o elige una fecha de inicio al importar.")
            nuevos["fecha_ingreso"] = self.fecha_ingreso
        empleado = empleado or Empleado(numero=numero)
        vigente = datos.get("vigente_desde")
        cambia = es_nuevo or any(getattr(empleado, c) != v for c, v in nuevos.items())
        if not cambia and not (vigente and self._corrige_fecha(empleado, vigente)):
            return "sin_cambios"
        for campo, valor in nuevos.items():
            setattr(empleado, campo, valor)
        empleado.full_clean(validate_unique=False)
        empleado.save(vigente_desde=vigente, cal=self.cal)
        return "creados" if es_nuevo else "actualizados"

    @staticmethod
    def _corrige_fecha(empleado, vigente):
        inicios = list(empleado.asignaciones.order_by("desde").values_list("desde", flat=True))
        return len(inicios) > 1 and inicios[-1] != vigente


class _ImportadorIncidencias:
    campos = {"empleado": "numero_empleado"}

    def __init__(self, usuario, fecha_ingreso=None):
        self.usuario = usuario
        self.cal = Calendario()
        self.tipos = _Catalogo(TipoAusentismo.objects.all())
        self.empleados = {e.numero: e for e in Empleado.objects.prefetch_related("asignaciones")}

    def procesar(self, datos):
        empleado = self.empleados.get(datos["numero_empleado"])
        if empleado is None:
            raise ErrorCelda("numero_empleado", f"No existe el empleado «{datos['numero_empleado']}».")
        incidencia = Incidencia(
            empleado=empleado,
            tipo=self.tipos.buscar("tipo", datos["tipo"]),
            fecha_inicio=datos["fecha_inicio"],
            fecha_fin=datos.get("fecha_fin", datos["fecha_inicio"]),
            comentario=datos.get("comentario", ""),
            registrado_por=self.usuario,
        )
        igual = Incidencia.objects.filter(
            empleado=empleado,
            tipo=incidencia.tipo,
            fecha_inicio=incidencia.fecha_inicio,
            fecha_fin=incidencia.fecha_fin,
        )
        if igual.exists():
            return "sin_cambios"
        incidencia.clean_fields(exclude=["empleado", "tipo", "registrado_por"])
        validar(incidencia, self.cal)
        incidencia.save(cal=self.cal)
        return "creados"


IMPORTADORES = {"empleados": _ImportadorEmpleados, "incidencias": _ImportadorIncidencias}


def importar(clase, archivo, usuario=None, solo_validar=False, fecha_ingreso=None):
    """Importa las filas válidas y reporta las demás; con `solo_validar` no guarda nada."""
    filas = leer_archivo(archivo)
    if not filas:
        raise ArchivoInvalido("El archivo está vacío.")
    if len(filas) - 1 > MAX_FILAS:
        raise ArchivoInvalido(f"El archivo excede {MAX_FILAS:,} filas; divídelo en partes.")
    inicio, mapa = _buscar_encabezado(filas, COLUMNAS[clase])
    resultado = Resultado(solo_validar)
    with transaction.atomic():
        importador = IMPORTADORES[clase](usuario, fecha_ingreso)
        for n, valores in enumerate(filas[inicio + 1 :], start=inicio + 2):
            if not any(v is not None and str(v).strip() for v in valores):
                continue
            resultado.total += 1
            datos, errores = _convertir(valores, mapa)
            if not errores:
                errores = _procesar(importador, datos, resultado)
            resultado.errores += [(n, columna, motivo) for columna, motivo in errores]
        if solo_validar:
            transaction.set_rollback(True)
    if not resultado.total:
        raise ArchivoInvalido("El archivo no tiene filas de datos.")
    return resultado


def _procesar(importador, datos, resultado):
    try:
        with transaction.atomic():
            estado = importador.procesar(datos)
    except ErrorCelda as e:
        return [(e.columna, e.motivo)]
    except ValidationError as e:
        if not hasattr(e, "error_dict"):
            return [("", m) for m in e.messages]
        return [
            (importador.campos.get(campo, campo if campo != "__all__" else ""), motivo)
            for campo, motivos in e.message_dict.items()
            for motivo in motivos
        ]
    setattr(resultado, estado, getattr(resultado, estado) + 1)
    return []


def crear_plantilla(clase):
    """Libro con los encabezados y una hoja de instrucciones."""
    columnas = COLUMNAS[clase]
    libro = Workbook()
    hoja = libro.active
    hoja.title = clase.capitalize()
    hoja.append([c.nombre for c in columnas])
    hoja.freeze_panes = "A2"
    ayuda = libro.create_sheet("Instrucciones")
    ayuda.append(["Columna", "Obligatoria", "Ejemplo", "Notas"])
    for c in columnas:
        ayuda.append([c.nombre, "Sí" if c.requerida else "No", c.ejemplo, c.nota])
    for h in (hoja, ayuda):
        for celda in h[1]:
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor="0E254E")
            h.column_dimensions[celda.column_letter].width = 22
    ayuda.column_dimensions["D"].width = 70
    return libro
