from django.db import migrations

TIPOS = [
    ("FI", "Falta injustificada"),
    ("FJ", "Falta justificada"),
    ("IEG", "Incapacidad enfermedad general"),
    ("IRT", "Incapacidad riesgo de trabajo"),
    ("IM", "Incapacidad maternidad"),
    ("PSG", "Permiso sin goce"),
    ("PCG", "Permiso con goce"),
    ("SUS", "Suspensión"),
    ("VAC", "Vacaciones"),
]


def crear_tipos(apps, schema_editor):
    Tipo = apps.get_model("asistencia", "TipoAusentismo")
    for orden, (clave, nombre) in enumerate(TIPOS, 1):
        Tipo.objects.get_or_create(
            clave=clave,
            defaults={
                "nombre": nombre,
                "orden": orden,
                "color": f"tipo-{orden}" if orden <= 8 else "tipo-otro",
                "cuenta_como_ausentismo": clave != "VAC",
            },
        )


class Migration(migrations.Migration):
    dependencies = [("asistencia", "0001_inicial")]
    operations = [migrations.RunPython(crear_tipos, migrations.RunPython.noop)]
