import random
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from asistencia.models import (
    Departamento,
    DiaInhabil,
    Empleado,
    Incidencia,
    PerfilUsuario,
    TipoAusentismo,
    Turno,
)
from asistencia.services.calendario import Calendario, dias_laborables

PREFIJO = "DEMO-"
TOTAL = 120
DIAS_HISTORIA = 182

# clave: (nombre, peso en plantilla, factor de ausentismo, puestos)
DEPARTAMENTOS = {
    "PROD": ("Producción", 42, 1.5, ["Operador", "Operador de línea", "Líder de celda"]),
    "ALM": ("Almacén", 18, 1.2, ["Almacenista", "Montacarguista"]),
    "MTTO": ("Mantenimiento", 16, 0.7, ["Técnico mecánico", "Técnico eléctrico"]),
    "CAL": ("Calidad", 16, 0.8, ["Inspector de calidad", "Analista de laboratorio"]),
    "LOG": ("Logística", 14, 1.0, ["Auxiliar de embarques", "Coordinador de rutas"]),
    "ADM": ("Administración", 14, 0.4, ["Analista", "Auxiliar administrativo"]),
}
TURNOS = {
    "T1": ("Matutino (lunes a viernes)", {}),
    "T2": ("Vespertino (lunes a sábado)", {"sabado": True}),
    "T3": ("Fin de semana (jueves a domingo)", {d: False for d in ("lunes", "martes", "miercoles")}
           | {"sabado": True, "domingo": True}),
}
# clave: (peso, duración mínima y máxima en días naturales)
TIPOS = {
    "1": (34, 1, 1),
    "12": (18, 1, 2),
    "8": (16, 2, 7),
    "10": (3, 5, 20),
    "9": (0.4, 84, 84),
    "4": (9, 1, 2),
    "5": (10, 1, 2),
    "13": (2, 1, 3),
    "2": (14, 5, 10),
}
COMENTARIOS = {
    "1": ["", "", "No avisó", "No contestó el teléfono"],
    "12": ["Presentó comprobante", "Asunto familiar", "Cita médica"],
    "8": ["Folio IMSS entregado", ""],
    "13": ["Acta administrativa"],
}
NOMBRES = "Ana Luis María José Carmen Juan Rosa Pedro Laura Miguel Sofía Jorge Elena Raúl Patricia Andrés Verónica Óscar Diana Héctor Gabriela Iván Norma Sergio Claudia Fernando Leticia Arturo Mónica Ricardo".split()
FEMENINOS = set("Ana María Carmen Rosa Laura Sofía Elena Patricia Verónica Diana Gabriela Norma Claudia Leticia Mónica".split())
APELLIDOS = "García Hernández Martínez López González Pérez Rodríguez Sánchez Ramírez Cruz Flores Gómez Morales Vázquez Reyes Jiménez Torres Díaz Gutiérrez Ruiz Mendoza Aguilar Ortiz Castillo Romero Núñez".split()
USUARIOS = {
    "demo_admin": ("admin", "Demo RH", []),
    "demo_supervisor": ("supervisor", "Demo Supervisor", ["PROD", "ALM"]),
    "demo_consulta": ("consulta", "Demo Gerencia", []),
}


def festivos(anio):
    def lunes(mes, n):
        primero = date(anio, mes, 1)
        return primero + timedelta(days=-primero.weekday() % 7 + 7 * (n - 1))

    return {
        date(anio, 1, 1): "Año Nuevo",
        lunes(2, 1): "Día de la Constitución",
        lunes(3, 3): "Natalicio de Benito Juárez",
        date(anio, 5, 1): "Día del Trabajo",
        date(anio, 9, 16): "Día de la Independencia",
        lunes(11, 3): "Día de la Revolución",
        date(anio, 12, 25): "Navidad",
    }


class Command(BaseCommand):
    help = "Carga datos de demostración; puede correrse varias veces sin duplicar."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="demo-asistencia", help="Contraseña de los usuarios demo nuevos.")
        parser.add_argument("--forzar", action="store_true", help="Permite correrlo con DEBUG=False.")

    @transaction.atomic
    def handle(self, *args, **opciones):
        if not settings.DEBUG and not opciones["forzar"]:
            raise CommandError("DEBUG=False: usa --forzar si de verdad quieres datos demo en este servidor.")
        self.azar = random.Random(2026)
        self.hoy = timezone.localdate()
        self.inicio = self.hoy - timedelta(days=DIAS_HISTORIA)

        for anio in {self.inicio.year, self.hoy.year}:
            for fecha, descripcion in festivos(anio).items():
                DiaInhabil.objects.get_or_create(fecha=fecha, defaults={"descripcion": descripcion})
        deptos = {
            clave: Departamento.objects.get_or_create(clave=clave, defaults={"nombre": d[0]})[0]
            for clave, d in DEPARTAMENTOS.items()
        }
        turnos = [
            Turno.objects.get_or_create(clave=clave, defaults={"nombre": nombre, **dias})[0]
            for clave, (nombre, dias) in TURNOS.items()
        ]
        self._usuarios(deptos, opciones["password"])

        if Empleado.objects.filter(numero__startswith=PREFIJO).exists():
            self.stdout.write("Los empleados demo ya existen; no se agregó nada más.")
            return
        empleados = self._empleados(deptos, turnos)
        total = self._incidencias(empleados)
        self.stdout.write(self.style.SUCCESS(f"Listo: {len(empleados)} empleados y {total} incidencias."))

    def _usuarios(self, deptos, password):
        for username, (rol, nombre, claves) in USUARIOS.items():
            usuario, nuevo = get_user_model().objects.get_or_create(
                username=username, defaults={"first_name": nombre}
            )
            if nuevo:
                usuario.set_password(password)
                usuario.save()
                perfil = PerfilUsuario.objects.create(usuario=usuario, rol=rol)
                perfil.departamentos.set(deptos[c] for c in claves)

    def _empleados(self, deptos, turnos):
        azar, cal = self.azar, Calendario()
        claves = [c for c, d in DEPARTAMENTOS.items() for _ in range(d[1])][:TOTAL]
        empleados = []
        for n, clave in enumerate(claves, 1):
            emp = Empleado(
                numero=f"{PREFIJO}{n:03}",
                nombre=f"{azar.choice(NOMBRES)} {azar.choice(APELLIDOS)} {azar.choice(APELLIDOS)}",
                departamento=deptos[clave],
                turno=turnos[0] if clave == "ADM" else azar.choices(turnos, [60, 28, 12])[0],
                puesto=azar.choice(DEPARTAMENTOS[clave][3]),
                fecha_ingreso=self.inicio - timedelta(days=azar.randint(30, 3000)),
            )
            if n % 15 == 0:
                emp.fecha_ingreso = self.inicio + timedelta(days=azar.randint(20, 150))
            elif n % 17 == 0:
                emp.fecha_baja = self.inicio + timedelta(days=azar.randint(40, 170))
            emp.save(cal=cal)
            # Algunas personas cambian de departamento a mitad del periodo
            if n % 29 == 0:
                emp.departamento = deptos["LOG" if clave != "LOG" else "ALM"]
                emp.save(vigente_desde=self.hoy - timedelta(days=azar.randint(30, 100)), cal=cal)
            emp.factor = DEPARTAMENTOS[clave][2] * azar.uniform(0.3, 1.5) * (6 if n % 24 == 0 else 1)
            empleados.append(emp)
        return empleados

    def _incidencias(self, empleados):
        azar, cal = self.azar, Calendario()
        tipos = {t.clave: t for t in TipoAusentismo.objects.filter(clave__in=TIPOS)}
        pesos = [TIPOS[c][0] for c in tipos]
        autores = list(get_user_model().objects.filter(username__in=["demo_admin", "demo_supervisor"]))
        total = 0
        for emp in empleados:
            libre = self.inicio
            for fecha, *_ in dias_laborables(emp, self.inicio, self.hoy, cal):
                if fecha < libre or azar.random() > 0.017 * emp.factor:
                    continue
                clave = azar.choices(list(tipos), pesos)[0]
                if clave == "9" and emp.nombre.split()[0] not in FEMENINOS:
                    clave = "8"
                _, minimo, maximo = TIPOS[clave]
                fin = fecha + timedelta(days=azar.randint(minimo, maximo) - 1)
                if emp.fecha_baja:
                    fin = min(fin, emp.fecha_baja)
                Incidencia(
                    empleado=emp,
                    tipo=tipos[clave],
                    fecha_inicio=fecha,
                    fecha_fin=fin,
                    comentario=azar.choice(COMENTARIOS.get(clave, [""])),
                    registrado_por=azar.choice(autores),
                ).save(cal=cal)
                total += 1
                libre = fin + timedelta(days=1)
        return total
