from django.contrib import admin

from .models import Entrenamiento, Habito, RegistroHabito

admin.site.register(Habito)
admin.site.register(RegistroHabito)
admin.site.register(Entrenamiento)


from .models import Pago  # noqa: E402


@admin.register(Pago)
class PagoAdmin(admin.ModelAdmin):
    list_display = ("buy_order", "usuario", "monto", "estado", "creado")
    list_filter = ("estado",)
