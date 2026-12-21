from django.db import migrations
from django.db.models import Q


def quitar_permisos(apps, schema_editor):
    """El rol admin ya no administra usuarios."""
    for grupo in apps.get_model("auth", "Group").objects.filter(name="RH (admin)"):
        grupo.permissions.remove(
            *grupo.permissions.filter(
                Q(content_type__app_label="auth") | Q(content_type__model="perfilusuario")
            )
        )


class Migration(migrations.Migration):
    dependencies = [
        ("asistencia", "0003_contrasena_temporal"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]
    operations = [migrations.RunPython(quitar_permisos, migrations.RunPython.noop)]
