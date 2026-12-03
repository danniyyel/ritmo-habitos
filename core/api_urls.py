from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (EntrenamientoViewSet, EstadisticasView, HabitoViewSet, PagoIniciarView,
                    PagoListView, PlanView, ResumenView)

router = DefaultRouter()
router.register("habitos", HabitoViewSet, basename="habito")
router.register("entrenamientos", EntrenamientoViewSet, basename="entrenamiento")

urlpatterns = [
    path("resumen/", ResumenView.as_view(), name="resumen"),
    path("plan/", PlanView.as_view(), name="plan"),
    path("pagos/", PagoListView.as_view(), name="pagos"),
    path("pagos/iniciar/", PagoIniciarView.as_view(), name="pago-iniciar"),
    path("estadisticas/", EstadisticasView.as_view(), name="estadisticas"),
] + router.urls
