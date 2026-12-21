from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ..models import Incidencia
from .ausentismo import Ausentismo, filtrar_dias
from .graficas import series_tipo

NAVY, PRIMARY, GRIS = "0E254E", "1D559A", "DFE1E7"
COLOR_ESTADO = {"ok": ("1E7D32", "E6F2E8"), "warning": ("A15C00", "FBF0DD"), "critical": ("B42318", "FBE9E7")}
ICONO_ESTADO = {"ok": "✓", "warning": "!", "critical": "✕"}
PCT, ENTERO, FECHA = "0.0%", "#,##0", "dd/mm/yyyy"


def _fraccion(pct):
    return None if pct is None else pct / 100


def _fuente(**estilo):
    return Font(name="Calibri", **{"size": 11, **estilo})


def _solido(color):
    return PatternFill("solid", fgColor=color)


def _celda(hoja, fila, columna, valor, formato=None, **estilo):
    celda = hoja.cell(fila, columna, valor)
    if isinstance(valor, str):
        celda.data_type = "s"  # un texto que empiece con "=" no debe evaluarse como fórmula
    if formato:
        celda.number_format = formato
    for atributo, v in estilo.items():
        setattr(celda, atributo, v)
    return celda


def _titulo(hoja, texto, filtros):
    _celda(hoja, 1, 1, texto, font=_fuente(bold=True, size=16, color=NAVY))
    partes = [f"Del {filtros.desde:%d/%m/%Y} al {filtros.hasta:%d/%m/%Y}"]
    partes.append(f"Departamento: {filtros.departamento or ('Todos' if filtros.permitidos is None else 'Todos los asignados')}")
    partes.append(f"Turno: {filtros.turno or 'Todos'}")
    partes.append(f"Tipo: {filtros.tipo or 'Todos los que cuentan como ausentismo'}")
    _celda(hoja, 2, 1, " · ".join(partes), font=_fuente(color="6B7280"))
    hoja.sheet_view.showGridLines = False


def _encabezados(hoja, fila, columnas, colores=None):
    """Encabezado navy; las columnas de tipo llevan su color en el borde inferior."""
    for i, (texto, ancho) in enumerate(columnas, 1):
        celda = _celda(hoja, fila, i, texto, font=_fuente(bold=True, color="FFFFFF"), fill=_solido(NAVY))
        celda.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if i == 1 else "center")
        color = (colores or {}).get(i)
        if color:
            celda.border = Border(bottom=Side("thick", color=color.lstrip("#").upper()))
        hoja.column_dimensions[get_column_letter(i)].width = ancho
    hoja.row_dimensions[fila].height = 48


def _tabla(hoja, columnas, filas, formatos, colores=None, fila_inicial=4):
    _encabezados(hoja, fila_inicial, columnas, colores)
    borde = Border(bottom=Side("thin", color=GRIS))
    for n, valores in enumerate(filas, fila_inicial + 1):
        for i, (valor, formato) in enumerate(zip(valores, formatos, strict=True), 1):
            _celda(hoja, n, i, valor, formato, border=borde)
    ultima = fila_inicial + len(filas)
    hoja.freeze_panes = hoja.cell(fila_inicial + 1, 1)
    if filas:
        hoja.auto_filter.ref = f"A{fila_inicial}:{get_column_letter(len(columnas))}{ultima}"
    return ultima


def _estado(hoja, fila, columna, dato):
    if dato.estado:
        tinta, fondo = COLOR_ESTADO[dato.estado]
        _celda(
            hoja,
            fila,
            columna,
            f"{ICONO_ESTADO[dato.estado]} {dato.estado_texto}",
            font=_fuente(bold=True, color=tinta),
            fill=_solido(fondo),
        )


def _resumen(hoja, r, filtros):
    _titulo(hoja, "Reporte de ausentismo", filtros)
    mayor, primera = r.mayor_departamento, next(iter(r.top_personas(1)), None)
    datos = [
        ("% de ausentismo general", _fraccion(r.general.pct), PCT),
        ("Días de ausencia", r.general.ausencias, ENTERO),
        ("Días programados", r.general.programados, ENTERO),
        ("Personas con al menos una ausencia", r.personas_con_ausencia, ENTERO),
        ("Plantilla del periodo", len(r.personas), ENTERO),
        ("% de la plantilla con ausencias", _fraccion_de(r.personas_con_ausencia, len(r.personas)), PCT),
        ("Departamento con mayor %", mayor.nombre if mayor else "—", None),
        ("% de ese departamento", _fraccion(mayor.pct) if mayor else None, PCT),
        ("Persona con más ausencias", f"{primera.nombre} ({primera.departamento})" if primera else "—", None),
        ("Días de ausencia de esa persona", primera.ausencias if primera else None, ENTERO),
    ]
    izquierda = Alignment(horizontal="left")
    for n, (texto, valor, formato) in enumerate(datos, 4):
        _celda(hoja, n, 1, texto, font=_fuente(color="4B5563"))
        _celda(hoja, n, 2, valor, formato, font=_fuente(bold=True, color=NAVY), alignment=izquierda)
    _estado(hoja, 4, 3, r.general)

    fila = 4 + len(datos) + 1
    _celda(hoja, fila, 1, "Personas con más ausencias", font=_fuente(bold=True, size=13, color=NAVY))
    columnas = [("Nombre", 38), ("Departamento", 34), ("Número", 18), ("Días de ausencia", 14), ("% ausentismo", 14)]
    _encabezados(hoja, fila + 1, columnas)
    for n, p in enumerate(r.top_personas(), fila + 2):
        valores = (p.nombre, p.departamento, p.numero, p.ausencias, _fraccion(p.pct))
        for i, (valor, formato) in enumerate(zip(valores, (None, None, None, ENTERO, PCT), strict=True), 1):
            _celda(hoja, n, i, valor, formato)


def _fraccion_de(parte, total):
    return parte / total if total else None


def _por_departamento(hoja, r, filtros, series):
    _titulo(hoja, "Ausentismo por departamento", filtros)
    fijas = [
        ("Departamento", 30),
        ("Plantilla", 11),
        ("Días programados", 13),
        ("Días de ausencia", 12),
        ("% ausentismo", 13),
        ("% del total", 11),
        ("Semáforo", 18),
    ]
    columnas = fijas + [(nombre, 18) for nombre, _, _ in series]
    colores = {len(fijas) + i: color for i, (_, color, _) in enumerate(series, 1)}
    filas = [
        (
            d.nombre,
            d.plantilla,
            d.programados,
            d.ausencias,
            _fraccion(d.pct),
            _fraccion(d.pct_del_total),
            None,
            *(sum(d.por_tipo[pk] for pk in ids) for _, _, ids in series),
        )
        for d in r.departamentos
    ]
    formatos = [None, ENTERO, ENTERO, ENTERO, PCT, PCT, None] + [ENTERO] * len(series)
    ultima = _tabla(hoja, columnas, filas, formatos, colores)
    for n, d in enumerate(r.departamentos, 5):
        _estado(hoja, n, 7, d)
    if not filas:
        return
    alto = max(7, len(filas) * 0.9 + 3)
    categorias = Reference(hoja, min_col=1, min_row=5, max_row=ultima)

    grafica = _barras("Ausentismo % por departamento", alto)
    grafica.add_data(Reference(hoja, min_col=5, min_row=4, max_row=ultima), titles_from_data=True)
    grafica.set_categories(categorias)
    grafica.legend = None
    grafica.y_axis.number_format = "0%"
    grafica.series[0].graphicalProperties.solidFill = PRIMARY
    grafica.dataLabels = DataLabelList(showVal=True, showSerName=False, showCatName=False, showLegendKey=False)
    hoja.add_chart(grafica, f"A{ultima + 3}")

    if series:
        apilada = _barras("Días de ausencia por tipo y departamento", alto)
        apilada.grouping, apilada.overlap = "stacked", 100
        apilada.add_data(
            Reference(hoja, min_col=8, max_col=7 + len(series), min_row=4, max_row=ultima), titles_from_data=True
        )
        apilada.set_categories(categorias)
        apilada.legend.position = "b"
        apilada.y_axis.number_format = ENTERO
        for serie, (_, color, _) in zip(apilada.series, series, strict=True):
            serie.graphicalProperties.solidFill = color.lstrip("#").upper()
            serie.graphicalProperties.line.solidFill = "FFFFFF"
        hoja.add_chart(apilada, f"G{ultima + 3}")


def _por_turno(hoja, r, filtros):
    _titulo(hoja, "Ausentismo por departamento y turno", filtros)
    columnas = [
        ("Departamento", 30),
        ("Turno", 28),
        ("Plantilla", 11),
        ("Días programados", 13),
        ("Días de ausencia", 12),
        ("% ausentismo", 13),
        ("Semáforo", 18),
    ]
    renglones = [(None, t) for t in r.turnos]
    for fila in r.por_turno:
        renglones += [(fila["departamento"], c) for c in fila["celdas"] if c]
    filas = [
        (d.nombre if d else "Todos", t.nombre, t.plantilla, t.programados, t.ausencias, _fraccion(t.pct), None)
        for d, t in renglones
    ]
    _tabla(hoja, columnas, filas, [None, None, ENTERO, ENTERO, ENTERO, PCT, None])
    for n, (d, t) in enumerate(renglones, 5):
        _estado(hoja, n, 7, t)
        if d is None:
            for i in range(1, 7):
                hoja.cell(n, i).font = _fuente(bold=True, color=NAVY)


def _barras(titulo, alto):
    grafica = BarChart()
    grafica.type, grafica.title = "bar", titulo
    grafica.height, grafica.width, grafica.gapWidth = alto, 19, 60
    grafica.x_axis.scaling.orientation = "maxMin"
    grafica.x_axis.delete = grafica.y_axis.delete = False
    grafica.y_axis.majorGridlines.spPr = None
    return grafica


def _por_persona(hoja, r, filtros, series):
    _titulo(hoja, "Ausentismo por persona", filtros)
    fijas = [
        ("Número", 12),
        ("Nombre", 36),
        ("Departamento", 30),
        ("Puesto", 24),
        ("Días programados", 13),
        ("Días de ausencia", 12),
        ("Eventos", 10),
        ("% ausentismo", 13),
        ("Semáforo", 18),
    ]
    colores = {len(fijas) + i: color for i, (_, color, _) in enumerate(series, 1)}
    personas = sorted(r.personas, key=lambda p: (-p.ausencias, p.nombre))
    filas = [
        (
            p.numero,
            p.nombre,
            p.departamento,
            p.puesto,
            p.programados,
            p.ausencias,
            p.eventos,
            _fraccion(p.pct),
            None,
            *(sum(p.por_tipo[pk] for pk in ids) for _, _, ids in series),
        )
        for p in personas
    ]
    formatos = [None] * 4 + [ENTERO] * 3 + [PCT, None] + [ENTERO] * len(series)
    _tabla(hoja, fijas + [(nombre, 18) for nombre, _, _ in series], filas, formatos, colores)
    for n, p in enumerate(personas, 5):
        _estado(hoja, n, 9, p)


def _por_tipo(hoja, r, filtros):
    _titulo(hoja, "Ausentismo por tipo", filtros)
    columnas = [("Color", 8), ("Tipo", 34), ("Días", 12), ("% de las ausencias", 14), ("% de días programados", 16)]
    filas = [
        (None, t["tipo"].nombre, t["dias"], _fraccion(t["pct"]), _fraccion_de(t["dias"], r.general.programados))
        for t in r.tipos
    ]
    _tabla(hoja, columnas, filas, [None, None, ENTERO, PCT, PCT])
    for n, t in enumerate(r.tipos, 5):
        hoja.cell(n, 1).fill = _solido(t["tipo"].hex.lstrip("#").upper())


def _detalle(hoja, filtros):
    """Una fila por incidencia y departamento, con los días que caen en el periodo."""
    _titulo(hoja, "Detalle de incidencias", filtros)
    conteo = {}
    for incidencia, departamento in filtrar_dias(filtros).values_list("incidencia", "departamento__nombre"):
        clave = (incidencia, departamento)
        conteo[clave] = conteo.get(clave, 0) + 1
    incidencias = (
        Incidencia.objects.filter(detalle__in=filtrar_dias(filtros))
        .distinct()
        .select_related("empleado", "tipo", "registrado_por")
        .in_bulk()
    )
    renglones = sorted(
        ((incidencias[pk], depto, dias) for (pk, depto), dias in conteo.items()),
        key=lambda x: (x[0].fecha_inicio, x[0].empleado.nombre, x[1]),
    )
    filas = [
        (
            i.empleado.numero,
            i.empleado.nombre,
            depto,
            i.tipo.nombre,
            i.fecha_inicio,
            i.fecha_fin,
            dias,
            i.comentario,
            i.registrado_por.username if i.registrado_por else "",
        )
        for i, depto, dias in renglones
    ]
    columnas = [
        ("Número", 12),
        ("Nombre", 36),
        ("Departamento", 24),
        ("Tipo", 32),
        ("Fecha inicio", 13),
        ("Fecha fin", 13),
        ("Días en el periodo", 13),
        ("Comentario", 44),
        ("Registró", 16),
    ]
    _tabla(hoja, columnas, filas, [None, None, None, None, FECHA, FECHA, ENTERO, None, None])
    for n, (i, _, _) in enumerate(renglones, 5):
        hoja.cell(n, 4).border = Border(
            left=Side("thick", color=i.tipo.hex.lstrip("#").upper()), bottom=Side("thin", color=GRIS)
        )


def crear_reporte(filtros):
    r = Ausentismo(filtros)
    series = series_tipo([d["tipo"] for d in r.tipos])
    libro = Workbook()
    _resumen(libro.active, r, filtros)
    libro.active.title = "Resumen"
    _por_departamento(libro.create_sheet("Por departamento"), r, filtros, series)
    _por_turno(libro.create_sheet("Por turno"), r, filtros)
    _por_persona(libro.create_sheet("Por persona"), r, filtros, series)
    _por_tipo(libro.create_sheet("Por tipo"), r, filtros)
    _detalle(libro.create_sheet("Detalle de incidencias"), filtros)
    for hoja in libro:
        hoja.page_setup.orientation = "landscape"
        hoja.page_setup.fitToHeight = 0
        hoja.sheet_properties.pageSetUpPr.fitToPage = True
    return libro
