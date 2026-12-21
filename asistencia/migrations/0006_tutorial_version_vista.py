from django.db import migrations, models

# Versión vigente al crear el campo. Se fija aquí (no se importa TUTORIAL_VERSION)
# para que la migración no cambie si después se sube la versión.
VERSION_INICIAL = 1


def marcar_existentes(apps, schema_editor):
    """Los usuarios actuales ya conocen la plataforma; solo los que tienen
    contraseña temporal pendiente verán el tutorial al cambiarla."""
    Perfil = apps.get_model("asistencia", "PerfilUsuario")
    Perfil.objects.filter(debe_cambiar_contrasena=False).update(tutorial_version_vista=VERSION_INICIAL)


class Migration(migrations.Migration):
    dependencies = [
        ("asistencia", "0005_turno_en_dias_y_tipos_rh"),
    ]

    operations = [
        migrations.AddField(
            model_name="perfilusuario",
            name="tutorial_version_vista",
            field=models.PositiveSmallIntegerField(
                blank=True,
                help_text="El tutorial vuelve a salir si es menor que la versión actual; vacío para que salga de nuevo.",
                null=True,
                verbose_name="versión del tutorial vista",
            ),
        ),
        migrations.RunPython(marcar_existentes, migrations.RunPython.noop),
    ]
