from datetime import timedelta

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Habito(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="habitos")
    nombre = models.CharField(max_length=80)
    descripcion = models.CharField(max_length=200, blank=True)
    meta_semanal = models.PositiveSmallIntegerField(
        default=7, validators=[MinValueValidator(1), MaxValueValidator(7)],
        help_text="Días por semana que quieres cumplirlo",
    )
    color = models.CharField(max_length=7, default="#e4572e")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nombre"]
        constraints = [models.UniqueConstraint(fields=["usuario", "nombre"], name="habito_unico_por_usuario")]

    def __str__(self):
        return self.nombre

    def fechas_cumplidas(self):
        # usa el prefetch si existe
        return {r.fecha for r in self.registros.all()}

    def racha(self, fechas=None):
        """Días consecutivos cumplidos; sigue viva si el último fue hoy o ayer."""
        fechas = fechas if fechas is not None else self.fechas_cumplidas()
        dia = timezone.localdate()
        if dia not in fechas:
            dia -= timedelta(days=1)
        total = 0
        while dia in fechas:
            total += 1
            dia -= timedelta(days=1)
        return total


class RegistroHabito(models.Model):
    habito = models.ForeignKey(Habito, on_delete=models.CASCADE, related_name="registros")
    fecha = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["-fecha"]
        constraints = [models.UniqueConstraint(fields=["habito", "fecha"], name="un_registro_por_dia")]

    def __str__(self):
        return f"{self.habito} {self.fecha}"


class Entrenamiento(models.Model):
    class Tipo(models.TextChoices):
        FUERZA = "fuerza", "Fuerza"
        CARDIO = "cardio", "Cardio"
        MOVILIDAD = "movilidad", "Movilidad / yoga"
        DEPORTE = "deporte", "Deporte"
        OTRO = "otro", "Otro"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="entrenamientos")
    fecha = models.DateField(default=timezone.localdate)
    tipo = models.CharField(max_length=10, choices=Tipo.choices, default=Tipo.FUERZA)
    titulo = models.CharField(max_length=100)
    duracion_min = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(600)])
    intensidad = models.PositiveSmallIntegerField(
        default=3, validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="1 = suave, 5 = máxima",
    )
    notas = models.TextField(blank=True)

    class Meta:
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"{self.titulo} ({self.fecha})"


class Pago(models.Model):
    """Pago del plan Ritmo Pro via Webpay Plus (Transbank)."""
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        APROBADO = "aprobado", "Aprobado"
        RECHAZADO = "rechazado", "Rechazado"
        ANULADO = "anulado", "Anulado"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pagos")
    buy_order = models.CharField(max_length=26, unique=True)
    monto = models.PositiveIntegerField()
    token = models.CharField(max_length=100, blank=True, db_index=True)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    codigo_respuesta = models.IntegerField(null=True, blank=True)
    tarjeta_ultimos4 = models.CharField(max_length=4, blank=True)
    fecha_autorizacion = models.DateTimeField(null=True, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]

    def __str__(self):
        return f"{self.buy_order} {self.estado}"
