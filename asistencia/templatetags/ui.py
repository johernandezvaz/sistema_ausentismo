from django import template
from django.templatetags.static import static
from django.utils.html import format_html

register = template.Library()

ICONOS_ESTADO = {"ok": "check", "warning": "triangle-alert", "critical": "x"}
SIN_DATO = "—"


@register.filter
def num(valor):
    return SIN_DATO if valor is None else f"{valor:,}"


@register.filter
def pct(valor):
    return SIN_DATO if valor is None else f"{valor:.1f} %"


@register.simple_tag
def icono(nombre, clase=""):
    return format_html(
        '<svg class="icono {}" aria-hidden="true"><use href="{}#{}"></use></svg>',
        clase,
        static("icons/sprite.svg"),
        nombre,
    )


@register.simple_tag
def badge(fila):
    """Semáforo con ícono y texto."""
    if not fila.estado:
        return ""
    return format_html(
        '<span class="badge badge-{}">{}{}</span>',
        fila.estado,
        icono(ICONOS_ESTADO[fila.estado]),
        fila.estado_texto,
    )


@register.simple_tag
def chip(tipo, dias=None):
    sufijo = "" if dias is None else format_html(" · <b>{}</b>", num(dias))
    return format_html(
        '<span class="tipo-chip"><i class="punto" style="background:{}"></i><span>{}{}</span></span>', tipo.hex, tipo.nombre, sufijo
    )


@register.simple_tag
def barra_pct(fila, maximo):
    """Valor, mini-barra relativa al máximo de la tabla y semáforo."""
    ancho = round((fila.pct or 0) / maximo * 100) if maximo else 0
    return format_html(
        '<span class="pct"><b>{}</b><span class="mini-barra"><i style="width:{}%"></i></span>{}</span>',
        pct(fila.pct),
        ancho,
        badge(fila),
    )


@register.simple_tag(takes_context=True)
def url_con(context, **cambios):
    """Query string actual con cambios; un valor vacío quita el parámetro."""
    datos = context["request"].GET.copy()
    for clave, valor in cambios.items():
        if valor in (None, ""):
            datos.pop(clave, None)
        else:
            datos[clave] = valor
    return "?" + datos.urlencode()


@register.simple_tag(takes_context=True)
def th(context, campo, texto, clase=""):
    """Encabezado ordenable: alterna ascendente y descendente."""
    actual = context.get("orden", "")
    activo = actual.lstrip("-") == campo
    descendente = actual.startswith("-")
    nuevo = campo if activo and descendente else f"-{campo}"
    if not activo and clase != "num":
        nuevo = campo
    orden_aria = ("descending" if descendente else "ascending") if activo else "none"
    return format_html(
        '<th class="{}" aria-sort="{}"><a href="{}">{} <span class="flecha">{}</span></a></th>',
        clase,
        orden_aria,
        url_con(context, orden=nuevo, pagina=""),
        texto,
        ("▼" if descendente else "▲") if activo else "",
    )
