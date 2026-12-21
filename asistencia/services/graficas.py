from ..models import COLORES_TIPO

OTROS = "Otros"


def _redondear(valor):
    return None if valor is None else round(valor, 2)


def series_tipo(tipos):
    """Agrupa los tipos sin color propio en "Otros": [(nombre, color, ids)]."""
    propios = [(t.nombre, t.hex, [t.pk]) for t in tipos if t.color != "tipo-otro"]
    otros = [t for t in tipos if t.color == "tipo-otro"]
    if otros:
        nombre = otros[0].nombre if len(otros) == 1 else OTROS
        propios.append((nombre, COLORES_TIPO["tipo-otro"], [t.pk for t in otros]))
    return propios


def datos_graficas(r):
    """Datos para Chart.js a partir de un cálculo de ausentismo."""
    series = series_tipo([d["tipo"] for d in r.tipos])
    total = r.general.ausencias
    por_tipo = sorted(
        ((nombre, color, sum(r.general.por_tipo[pk] for pk in ids)) for nombre, color, ids in series),
        key=lambda s: -s[2],
    )
    con_ausencias = sorted((d for d in r.departamentos if d.ausencias), key=lambda d: -d.ausencias)
    return {
        "departamentos": {
            "etiquetas": [d.nombre for d in r.departamentos],
            "valores": [_redondear(d.pct) for d in r.departamentos],
            "detalle": [
                [f"{d.ausencias:,} de {d.programados:,} días", f"Plantilla: {d.plantilla:,}"]
                for d in r.departamentos
            ],
        },
        "tipos": {
            "etiquetas": [s[0] for s in por_tipo],
            "colores": [s[1] for s in por_tipo],
            "valores": [s[2] for s in por_tipo],
            "detalle": [[f"{s[2] / total * 100:.1f} % de las ausencias"] for s in por_tipo],
        },
        "apiladas": {
            "etiquetas": [d.nombre for d in con_ausencias],
            "series": [
                {
                    "nombre": nombre,
                    "color": color,
                    "valores": [sum(d.por_tipo[pk] for pk in ids) for d in con_ausencias],
                }
                for nombre, color, ids in series
            ],
        },
        "tendencia": {
            "etiquetas": [p["etiqueta"] for p in r.tendencia],
            "valores": [_redondear(p["pct"]) for p in r.tendencia],
            "detalle": [
                [
                    f"{p['desde']:%d/%m/%Y} al {p['hasta']:%d/%m/%Y}",
                    f"{p['ausencias']:,} de {p['programados']:,} días",
                ]
                for p in r.tendencia
            ],
        },
    }
