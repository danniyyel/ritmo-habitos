from datetime import timedelta

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
import logging
import uuid

from django.conf import settings
from django.db.models import Avg, Count, Sum
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
import requests as http
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from . import planes, webpay
from .models import Entrenamiento, Habito, Pago, RegistroHabito
from .permissions import PropietarioConGuardian
from .serializers import EntrenamientoSerializer, HabitoSerializer


# ---------- Páginas (sesión) ----------
def registro(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return redirect("dashboard")
    return render(request, "registration/registro.html", {"form": form})


@login_required
def dashboard(request):
    return render(request, "core/dashboard.html")


# ---------- API REST ----------
class HabitoViewSet(viewsets.ModelViewSet):
    serializer_class = HabitoSerializer
    permission_classes = [IsAuthenticated, PropietarioConGuardian]

    def get_queryset(self):
        return Habito.objects.filter(usuario=self.request.user).prefetch_related("registros")

    def perform_create(self, serializer):
        limite = planes.limite_habitos(self.request.user)
        if limite is not None and Habito.objects.filter(usuario=self.request.user).count() >= limite:
            raise PermissionDenied(f"El plan gratis permite {limite} habitos. Pasa a Ritmo Pro para tener ilimitados.")
        serializer.save(usuario=self.request.user)

    @action(detail=True, methods=["post"])
    def marcar(self, request, pk=None):
        """Alterna el cumplimiento de un día (por defecto hoy). Body opcional: {"fecha": "YYYY-MM-DD"}"""
        habito = self.get_object()
        fecha = parse_date(request.data.get("fecha") or "") or timezone.localdate()
        if fecha > timezone.localdate():
            return Response({"fecha": "No puedes marcar días futuros."}, status=status.HTTP_400_BAD_REQUEST)
        registro, creado = RegistroHabito.objects.get_or_create(habito=habito, fecha=fecha)
        if not creado:
            registro.delete()
        habito = self.get_queryset().get(pk=habito.pk)
        return Response(self.get_serializer(habito).data)


class EntrenamientoViewSet(viewsets.ModelViewSet):
    serializer_class = EntrenamientoSerializer
    permission_classes = [IsAuthenticated, PropietarioConGuardian]

    def get_queryset(self):
        qs = Entrenamiento.objects.filter(usuario=self.request.user)
        tipo = self.request.query_params.get("tipo")
        if tipo:
            qs = qs.filter(tipo=tipo)
        return qs

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)


class ResumenView(APIView):
    def get(self, request):
        hoy = timezone.localdate()
        lunes = hoy - timedelta(days=hoy.weekday())
        habitos = Habito.objects.filter(usuario=request.user).prefetch_related("registros")
        ent_semana = Entrenamiento.objects.filter(usuario=request.user, fecha__gte=lunes, fecha__lte=hoy)
        agregado = ent_semana.aggregate(minutos=Sum("duracion_min"), sesiones=Count("id"))

        dias = [hoy - timedelta(days=i) for i in range(6, -1, -1)]
        por_dia = {d: 0 for d in dias}
        for e in Entrenamiento.objects.filter(usuario=request.user, fecha__gte=dias[0], fecha__lte=hoy):
            por_dia[e.fecha] += e.duracion_min

        metas = sum(h.meta_semanal for h in habitos)
        cumplidos = sum(sum(1 for f in h.fechas_cumplidas() if lunes <= f <= hoy) for h in habitos)
        return Response({
            "minutos_semana": agregado["minutos"] or 0,
            "sesiones_semana": agregado["sesiones"],
            "mejor_racha": max((h.racha() for h in habitos), default=0),
            "cumplimiento_semana": round(min(cumplidos / metas, 1) * 100) if metas else 0,
            "minutos_por_dia": [{"fecha": d.isoformat(), "minutos": m} for d, m in por_dia.items()],
        })


# ---------- Plan Pro + Webpay Plus ----------
pagos_log = logging.getLogger("pagos")


class PlanView(APIView):
    def get(self, request):
        pro = planes.es_pro(request.user)
        return Response({
            "plan": "pro" if pro else "free",
            "habitos_usados": Habito.objects.filter(usuario=request.user).count(),
            "limite_habitos": None if pro else settings.LIMITE_HABITOS_FREE,
            "precio_pro": settings.PLAN_PRO_MONTO,
        })


class PagoIniciarView(APIView):
    """Crea la transaccion en Webpay y devuelve {url, token} para que el navegador redirija."""

    def post(self, request):
        if planes.es_pro(request.user):
            return Response({"detail": "Ya tienes Ritmo Pro."}, status=status.HTTP_400_BAD_REQUEST)
        pago = Pago.objects.create(
            usuario=request.user, monto=settings.PLAN_PRO_MONTO, buy_order=uuid.uuid4().hex[:26],
        )
        return_url = request.build_absolute_uri(reverse("pago-retorno"))
        try:
            data = webpay.crear_transaccion(pago.buy_order, str(request.user.id), pago.monto, return_url)
        except http.RequestException as exc:
            pagos_log.error("Error creando transaccion %s: %s", pago.buy_order, exc)
            pago.estado = Pago.Estado.RECHAZADO
            pago.save(update_fields=["estado"])
            return Response({"detail": "No se pudo contactar a Webpay."}, status=status.HTTP_502_BAD_GATEWAY)
        pago.token = data["token"]
        pago.save(update_fields=["token"])
        pagos_log.info("Transaccion creada %s monto=%s", pago.buy_order, pago.monto)
        return Response({"url": data["url"], "token": data["token"]}, status=status.HTTP_201_CREATED)


class PagoListView(APIView):
    def get(self, request):
        pagos = Pago.objects.filter(usuario=request.user)
        return Response([
            {"buy_order": p.buy_order, "monto": p.monto, "estado": p.estado,
             "tarjeta_ultimos4": p.tarjeta_ultimos4, "creado": p.creado}
            for p in pagos
        ])


@csrf_exempt  # Transbank redirige aqui desde su sitio (sin token CSRF); validamos con el token de la transaccion
def pago_retorno(request):
    datos = request.POST if request.method == "POST" else request.GET
    token_ws, tbk_token = datos.get("token_ws"), datos.get("TBK_TOKEN")
    if token_ws:
        pago = Pago.objects.filter(token=token_ws).first()
        if pago and pago.estado == Pago.Estado.PENDIENTE:
            try:
                r = webpay.confirmar_transaccion(token_ws)
            except http.RequestException as exc:
                pagos_log.error("Error confirmando %s: %s", pago.buy_order, exc)
                return redirect("/?pago=error")
            pago.codigo_respuesta = r.get("response_code")
            if r.get("status") == "AUTHORIZED" and r.get("response_code") == 0:
                pago.estado = Pago.Estado.APROBADO
                pago.tarjeta_ultimos4 = str((r.get("card_detail") or {}).get("card_number", ""))[-4:]
                pago.fecha_autorizacion = timezone.now()
            else:
                pago.estado = Pago.Estado.RECHAZADO
            pago.save()
            pagos_log.info("Pago %s -> %s", pago.buy_order, pago.estado)
        return redirect("/?pago=ok" if pago and pago.estado == Pago.Estado.APROBADO else "/?pago=error")
    if tbk_token:  # el usuario anulo o expiro el formulario de pago
        pago = Pago.objects.filter(token=tbk_token).first()
        if pago and pago.estado == Pago.Estado.PENDIENTE:
            pago.estado = Pago.Estado.ANULADO
            pago.save(update_fields=["estado"])
        return redirect("/?pago=anulado")
    return redirect("/?pago=error")


class EstadisticasView(APIView):
    """Funcion Pro: cumplimiento por habito (4 semanas), minutos por tipo e intensidad promedio."""

    def get(self, request):
        if not planes.es_pro(request.user):
            raise PermissionDenied("Las estadisticas avanzadas son parte de Ritmo Pro.")
        hoy = timezone.localdate()
        desde = hoy - timedelta(days=27)
        habitos = Habito.objects.filter(usuario=request.user).prefetch_related("registros")
        cumplimiento = []
        for h in habitos:
            hechos = sum(1 for f in h.fechas_cumplidas() if desde <= f <= hoy)
            cumplimiento.append({"habito": h.nombre, "cumplidos": hechos,
                                 "meta": h.meta_semanal * 4,
                                 "porcentaje": round(min(hechos / (h.meta_semanal * 4), 1) * 100)})
        ents = Entrenamiento.objects.filter(usuario=request.user, fecha__gte=desde, fecha__lte=hoy)
        por_tipo = ents.values("tipo").annotate(minutos=Sum("duracion_min"), sesiones=Count("id"))
        return Response({
            "cumplimiento_4_semanas": cumplimiento,
            "minutos_por_tipo": list(por_tipo),
            "intensidad_promedio": round(ents.aggregate(p=Avg("intensidad"))["p"] or 0, 1),
        })
