from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models import F, Q
from django.utils import timezone

COLORES_TIPO = {
    "tipo-1": "#257de0",
    "tipo-2": "#f47230",
    "tipo-3": "#00b894",
    "tipo-4": "#f2a600",
    "tipo-5": "#ee7fac",
    "tipo-6": "#008a17",
    "tipo-7": "#6a4ce2",
    "tipo-8": "#ec4647",
    "tipo-otro": "#9aa1ad",
}
DIAS_SEMANA = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")


class DiasSemana(models.Model):
    """Días de la semana que se laboran."""

    lunes = models.BooleanField(default=True)
    martes = models.BooleanField(default=True)
    miercoles = models.BooleanField("miércoles", default=True)
    jueves = models.BooleanField(default=True)
    viernes = models.BooleanField(default=True)
    sabado = models.BooleanField("sábado", default=False)
    domingo = models.BooleanField(default=False)

    class Meta:
        abstract = True

    @property
    def dias_laborables(self):
        return frozenset(i for i, dia in enumerate(DIAS_SEMANA) if getattr(self, dia))

    def clean(self):
        if not self.dias_laborables:
            raise ValidationError("Marca al menos un día laborable.")


class Departamento(models.Model):
    clave = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=120)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Turno(DiasSemana):
    clave = models.CharField(max_length=20, unique=True)
    nombre = models.CharField(max_length=80)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["clave"]

    def __str__(self):
        return self.nombre

    @property
    def dias_texto(self):
        cortos = ("Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do")
        return " ".join(cortos[i] for i in sorted(self.dias_laborables))


class Empleado(models.Model):
    numero = models.CharField("número de empleado", max_length=20, unique=True)
    nombre = models.CharField("nombre completo", max_length=160)
    departamento = models.ForeignKey(Departamento, models.PROTECT, related_name="empleados")
    turno = models.ForeignKey(
        Turno,
        models.PROTECT,
        null=True,
        blank=True,
        related_name="empleados",
        help_text="Sin turno se usan los días laborables de la configuración.",
    )
    puesto = models.CharField(max_length=120, blank=True)
    fecha_ingreso = models.DateField("fecha de ingreso")
    fecha_baja = models.DateField("fecha de baja", null=True, blank=True, help_text="Último día laborado.")
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.numero} · {self.nombre}"

    def clean(self):
        if self.fecha_baja and self.fecha_ingreso and self.fecha_baja < self.fecha_ingreso:
            raise ValidationError({"fecha_baja": "La baja no puede ser anterior al ingreso."})
        if not self.activo and not self.fecha_baja:
            raise ValidationError({"fecha_baja": "Indica la fecha de baja para desactivar al empleado."})

    def save(self, *args, vigente_desde=None, cal=None, **kwargs):
        """`vigente_desde`: fecha en que aplica el cambio de departamento o turno (hoy por defecto)."""
        from .services.asignaciones import sincronizar

        if self.fecha_baja:
            self.activo = self.fecha_baja >= timezone.localdate()
        with transaction.atomic():
            previo = Empleado.objects.filter(pk=self.pk).values("fecha_ingreso", "fecha_baja").first()
            super().save(*args, **kwargs)
            sincronizar(self, previo, vigente_desde, cal)


class Asignacion(models.Model):
    """Historial de departamento y turno de cada empleado."""

    empleado = models.ForeignKey(Empleado, models.CASCADE, related_name="asignaciones")
    departamento = models.ForeignKey(Departamento, models.PROTECT, related_name="asignaciones")
    turno = models.ForeignKey(Turno, models.PROTECT, null=True, blank=True, related_name="asignaciones")
    desde = models.DateField()
    hasta = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = "asignación"
        verbose_name_plural = "historial de departamento y turno"
        ordering = ["empleado", "desde"]
        constraints = [
            models.UniqueConstraint(fields=["empleado", "desde"], name="asignacion_unica_por_inicio"),
            models.CheckConstraint(
                condition=Q(hasta__isnull=True) | Q(hasta__gte=F("desde")), name="asignacion_rango_valido"
            ),
        ]

    def __str__(self):
        return f"{self.departamento} desde {self.desde:%d/%m/%Y}"


class TipoAusentismo(models.Model):
    clave = models.CharField(max_length=10, unique=True)
    nombre = models.CharField(max_length=80)
    orden = models.PositiveSmallIntegerField(unique=True, validators=[MinValueValidator(1)])
    color = models.CharField(max_length=10, editable=False, default="tipo-otro")
    cuenta_como_ausentismo = models.BooleanField(default=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "tipo de ausentismo"
        verbose_name_plural = "tipos de ausentismo"
        ordering = ["orden"]

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        usa_slot = self.cuenta_como_ausentismo and 1 <= self.orden <= 8
        self.color = f"tipo-{self.orden}" if usa_slot else "tipo-otro"
        super().save(*args, **kwargs)

    @property
    def hex(self):
        return COLORES_TIPO[self.color]


class Incidencia(models.Model):
    empleado = models.ForeignKey(Empleado, models.PROTECT, related_name="incidencias")
    tipo = models.ForeignKey(TipoAusentismo, models.PROTECT, related_name="incidencias")
    fecha_inicio = models.DateField("fecha inicio", db_index=True)
    fecha_fin = models.DateField("fecha fin", db_index=True)
    dias = models.PositiveIntegerField("días laborables", default=0, editable=False)
    comentario = models.CharField(max_length=255, blank=True)
    registrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, models.SET_NULL, null=True, blank=True, editable=False, related_name="+"
    )
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-fecha_inicio", "-pk"]
        constraints = [
            models.CheckConstraint(condition=Q(fecha_fin__gte=F("fecha_inicio")), name="incidencia_rango_valido")
        ]

    def __str__(self):
        return f"{self.tipo} de {self.empleado.nombre}, {self.rango}"

    @property
    def rango(self):
        if self.fecha_inicio == self.fecha_fin:
            return f"{self.fecha_inicio:%d/%m/%Y}"
        return f"{self.fecha_inicio:%d/%m/%Y} al {self.fecha_fin:%d/%m/%Y}"

    def clean(self):
        from .services.incidencias import validar

        if self.empleado_id and self.fecha_inicio and self.fecha_fin:
            validar(self)

    def save(self, *args, cal=None, **kwargs):
        from .services.incidencias import generar_dias

        with transaction.atomic():
            super().save(*args, **kwargs)
            generar_dias(self, cal)


class IncidenciaDia(models.Model):
    """Un día laborable de ausencia; conserva el departamento y el turno donde ocurrió."""

    empleado = models.ForeignKey(Empleado, models.CASCADE, related_name="dias_ausencia")
    fecha = models.DateField()
    tipo = models.ForeignKey(TipoAusentismo, models.PROTECT, related_name="+")
    incidencia = models.ForeignKey(Incidencia, models.CASCADE, related_name="detalle")
    departamento = models.ForeignKey(Departamento, models.PROTECT, related_name="+")
    turno = models.ForeignKey(Turno, models.PROTECT, null=True, blank=True, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["empleado", "fecha"], name="un_tipo_por_empleado_y_dia")]
        indexes = [models.Index(fields=["fecha", "departamento"])]


class DiaInhabil(models.Model):
    fecha = models.DateField(unique=True)
    descripcion = models.CharField("descripción", max_length=120)

    class Meta:
        verbose_name = "día inhábil"
        verbose_name_plural = "días inhábiles"
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.fecha:%d/%m/%Y} · {self.descripcion}"


class Configuracion(DiasSemana):
    """Registro único; los días aplican a empleados sin turno."""

    umbral_meta = models.DecimalField(
        "límite en meta (%)",
        max_digits=5,
        decimal_places=2,
        default=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Hasta este % se considera en meta.",
    )
    umbral_vigilancia = models.DecimalField(
        "límite en vigilancia (%)",
        max_digits=5,
        decimal_places=2,
        default=4,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Por encima de este % está fuera de meta.",
    )
    periodos_hasta_hoy = models.BooleanField(
        "cortar periodos a hoy",
        default=True,
        help_text="«Este mes» y «Este año» terminan hoy; si se desmarca, incluyen los días futuros.",
    )

    class Meta:
        verbose_name = "configuración"
        verbose_name_plural = "configuración"

    def __str__(self):
        return "Configuración general"

    def clean(self):
        super().clean()
        if None not in (self.umbral_meta, self.umbral_vigilancia) and self.umbral_vigilancia < self.umbral_meta:
            raise ValidationError({"umbral_vigilancia": "Debe ser mayor o igual al límite en meta."})

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def actual(cls):
        return cls.objects.get_or_create(pk=1)[0]


class PerfilUsuario(models.Model):
    class Rol(models.TextChoices):
        ADMIN = "admin", "Admin"
        SUPERVISOR = "supervisor", "Supervisor"
        CONSULTA = "consulta", "Consulta"

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, models.CASCADE, related_name="perfil")
    rol = models.CharField(max_length=12, choices=Rol.choices, default=Rol.CONSULTA)
    departamentos = models.ManyToManyField(
        Departamento, blank=True, related_name="supervisores", help_text="Solo aplica a supervisores."
    )
    debe_cambiar_contrasena = models.BooleanField(
        "debe cambiar su contraseña", default=False, help_text="Se pide al entrar, antes de usar el sistema."
    )
    tutorial_version_vista = models.PositiveSmallIntegerField(
        "versión del tutorial vista",
        null=True,
        blank=True,
        help_text="El tutorial vuelve a salir si es menor que la versión actual; vacío para que salga de nuevo.",
    )

    class Meta:
        verbose_name = "perfil de usuario"
        verbose_name_plural = "perfiles de usuario"

    def __str__(self):
        return f"{self.usuario} ({self.get_rol_display()})"
