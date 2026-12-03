"""Asigna permisos por objeto (django-guardian) al dueno cuando se crea un Habito o Entrenamiento."""
from django.db.models.signals import post_save
from django.dispatch import receiver
from guardian.shortcuts import assign_perm

from .models import Entrenamiento, Habito


def _asignar(instance, modelo):
    for accion in ("view", "change", "delete"):
        assign_perm(f"core.{accion}_{modelo}", instance.usuario, instance)


@receiver(post_save, sender=Habito)
def permisos_habito(sender, instance, created, **kwargs):
    if created:
        _asignar(instance, "habito")


@receiver(post_save, sender=Entrenamiento)
def permisos_entrenamiento(sender, instance, created, **kwargs):
    if created:
        _asignar(instance, "entrenamiento")
