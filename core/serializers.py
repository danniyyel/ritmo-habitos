from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from .models import Entrenamiento, Habito


class HabitoSerializer(serializers.ModelSerializer):
    racha = serializers.SerializerMethodField()
    hecho_hoy = serializers.SerializerMethodField()
    ultimos_7_dias = serializers.SerializerMethodField()
    cumplidos_semana = serializers.SerializerMethodField()

    class Meta:
        model = Habito
        fields = ("id", "nombre", "descripcion", "meta_semanal", "color",
                  "racha", "hecho_hoy", "ultimos_7_dias", "cumplidos_semana")

    def _fechas(self, obj):
        return obj.fechas_cumplidas()

    def get_racha(self, obj):
        return obj.racha(self._fechas(obj))

    def get_hecho_hoy(self, obj):
        return timezone.localdate() in self._fechas(obj)

    def get_ultimos_7_dias(self, obj):
        hoy = timezone.localdate()
        fechas = self._fechas(obj)
        dias = [hoy - timedelta(days=i) for i in range(6, -1, -1)]
        return [{"fecha": d.isoformat(), "hecho": d in fechas} for d in dias]

    def get_cumplidos_semana(self, obj):
        hoy = timezone.localdate()
        lunes = hoy - timedelta(days=hoy.weekday())
        return sum(1 for f in self._fechas(obj) if lunes <= f <= hoy)

    def validate_nombre(self, value):
        usuario = self.context["request"].user
        qs = Habito.objects.filter(usuario=usuario, nombre__iexact=value.strip())
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Ya tienes un hábito con ese nombre.")
        return value.strip()


class EntrenamientoSerializer(serializers.ModelSerializer):
    tipo_display = serializers.CharField(source="get_tipo_display", read_only=True)

    class Meta:
        model = Entrenamiento
        fields = ("id", "fecha", "tipo", "tipo_display", "titulo", "duracion_min", "intensidad", "notas")

    def validate_fecha(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("No puedes registrar entrenamientos futuros.")
        return value
