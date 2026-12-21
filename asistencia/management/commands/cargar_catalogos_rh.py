from django.core.management.base import BaseCommand
from django.db import transaction

from asistencia.models import Departamento, Turno

LUNES_A_VIERNES = {}
MARTES_A_SABADO = {"lunes": False, "sabado": True}

# clave: (nombre, días). Los días de los turnos 5, 6 y 8 se supusieron de lunes a viernes.
TURNOS = {
    "1": ("Turno 1 · 07:00 a 16:00", LUNES_A_VIERNES),
    "2": ("Turno 2 · 16:00 a 00:00", LUNES_A_VIERNES),
    "3": ("Turno 3 · 00:00 a 07:00", MARTES_A_SABADO),
    "5": ("Turno 5 · 08:00 a 17:30", LUNES_A_VIERNES),
    "6": ("Turno 6 · 07:00 a 16:30", LUNES_A_VIERNES),
    "8": ("Turno 8 · 06:00 a 15:30", LUNES_A_VIERNES),
}
AREAS = {
    "RRHH": "Recursos Humanos",
    "LOG": "Logística",
    "CAL": "Calidad",
    "MOL": "Moldeo",
    "ING": "Ingeniería",
    "PIN": "Pintura",
    "ADM": "Administración",
}


class Command(BaseCommand):
    help = "Crea los turnos y las áreas que definió RH. No modifica los que ya existen."

    @transaction.atomic
    def handle(self, *args, **opciones):
        nuevos = 0
        for clave, (nombre, dias) in TURNOS.items():
            nuevos += Turno.objects.get_or_create(clave=clave, defaults={"nombre": nombre, **dias})[1]
        for clave, nombre in AREAS.items():
            nuevos += Departamento.objects.get_or_create(clave=clave, defaults={"nombre": nombre})[1]
        self.stdout.write(f"Listo: {nuevos} registros nuevos ({len(TURNOS)} turnos y {len(AREAS)} áreas en total).")
