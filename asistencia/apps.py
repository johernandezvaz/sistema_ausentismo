from django.apps import AppConfig

PUERTO = "4565"


class AsistenciaConfig(AppConfig):
    name = "asistencia"
    verbose_name = "Asistencia"

    def ready(self):
        from django.core.management.commands import runserver

        from . import signals  # noqa: F401

        # `manage.py runserver` sin puerto usa el de la aplicación (lo heredan las versiones
        # de staticfiles y whitenoise)
        runserver.Command.default_port = PUERTO
