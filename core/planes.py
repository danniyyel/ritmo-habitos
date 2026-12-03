from django.conf import settings

from .models import Pago


def es_pro(user):
    return Pago.objects.filter(usuario=user, estado=Pago.Estado.APROBADO).exists()


def limite_habitos(user):
    return None if es_pro(user) else settings.LIMITE_HABITOS_FREE
