from django.db.models import Q
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import Asignacion, Configuracion, DiaInhabil, Incidencia, PerfilUsuario, Turno
from .permisos import sincronizar_acceso_admin
from .services.incidencias import recalcular


@receiver(pre_save, sender=DiaInhabil)
@receiver(pre_save, sender=Turno)
@receiver(pre_save, sender=Configuracion)
def recordar_previo(sender, instance, **kwargs):
    instance._previo = sender.objects.filter(pk=instance.pk).first()


@receiver(post_save, sender=DiaInhabil)
@receiver(post_delete, sender=DiaInhabil)
def recalcular_por_festivo(sender, instance, **kwargs):
    previo = getattr(instance, "_previo", None)
    cruza = Q()
    for fecha in {instance.fecha, previo.fecha if previo else instance.fecha}:
        cruza |= Q(fecha_inicio__lte=fecha, fecha_fin__gte=fecha)
    recalcular(Incidencia.objects.filter(cruza))


@receiver(post_save, sender=Turno)
@receiver(post_save, sender=Configuracion)
def recalcular_por_dias(sender, instance, **kwargs):
    previo = instance._previo
    if previo and previo.dias_laborables == instance.dias_laborables:
        return
    filtro = {"turno": instance} if sender is Turno else {"turno__isnull": True}
    empleados = Asignacion.objects.filter(**filtro).values("empleado")
    recalcular(Incidencia.objects.filter(empleado__in=empleados))


@receiver(post_save, sender=PerfilUsuario)
@receiver(post_delete, sender=PerfilUsuario)
def actualizar_acceso_admin(sender, instance, **kwargs):
    sincronizar_acceso_admin(instance.usuario)
