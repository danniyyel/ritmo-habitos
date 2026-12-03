from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Habito, RegistroHabito


class ApiTests(TestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana", password="clave-segura-123")
        self.beto = User.objects.create_user("beto", password="clave-segura-123")
        self.c = APIClient()
        self.c.force_login(self.ana)

    def test_api_requiere_login(self):
        self.assertEqual(APIClient().get("/api/habitos/").status_code, 401)

    def test_dashboard_redirige_sin_login(self):
        r = self.client.get(reverse("dashboard"))
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login/", r["Location"])

    def test_registro_y_login(self):
        r = self.client.post(reverse("registro"), {"username": "nuevo", "password1": "Clave-Muy-Larga-9", "password2": "Clave-Muy-Larga-9"})
        self.assertRedirects(r, reverse("dashboard"))

    def test_crud_y_aislamiento(self):
        r = self.c.post("/api/habitos/", {"nombre": "Leer", "meta_semanal": 5}, format="json")
        self.assertEqual(r.status_code, 201)
        hid = r.json()["id"]
        otro = APIClient(); otro.force_login(self.beto)
        self.assertEqual(otro.get("/api/habitos/").json(), [])
        self.assertEqual(otro.get(f"/api/habitos/{hid}/").status_code, 404)
        self.assertEqual(otro.delete(f"/api/habitos/{hid}/").status_code, 404)

    def test_nombre_duplicado(self):
        self.c.post("/api/habitos/", {"nombre": "Leer"}, format="json")
        r = self.c.post("/api/habitos/", {"nombre": "leer"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_marcar_alterna_y_racha(self):
        h = Habito.objects.create(usuario=self.ana, nombre="Correr")
        hoy = timezone.localdate()
        for i in (1, 2):
            RegistroHabito.objects.create(habito=h, fecha=hoy - timedelta(days=i))
        r = self.c.post(f"/api/habitos/{h.id}/marcar/", {}, format="json").json()
        self.assertTrue(r["hecho_hoy"])
        self.assertEqual(r["racha"], 3)
        r = self.c.post(f"/api/habitos/{h.id}/marcar/", {}, format="json").json()
        self.assertFalse(r["hecho_hoy"])
        self.assertEqual(r["racha"], 2)  # sigue viva hasta ayer

    def test_no_marcar_futuro(self):
        h = Habito.objects.create(usuario=self.ana, nombre="Correr")
        manana = (timezone.localdate() + timedelta(days=1)).isoformat()
        r = self.c.post(f"/api/habitos/{h.id}/marcar/", {"fecha": manana}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_entrenamiento_validaciones_y_resumen(self):
        manana = (timezone.localdate() + timedelta(days=1)).isoformat()
        r = self.c.post("/api/entrenamientos/", {"titulo": "X", "duracion_min": 30, "fecha": manana}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.c.post("/api/entrenamientos/", {"titulo": "Pierna", "duracion_min": 45, "intensidad": 9}, format="json")
        self.assertEqual(r.status_code, 400)
        r = self.c.post("/api/entrenamientos/", {"titulo": "Pierna", "duracion_min": 45, "intensidad": 4}, format="json")
        self.assertEqual(r.status_code, 201)
        res = self.c.get("/api/resumen/").json()
        self.assertEqual(res["minutos_semana"], 45)
        self.assertEqual(res["sesiones_semana"], 1)
        self.assertEqual(len(res["minutos_por_dia"]), 7)


# ---------- JWT, Guardian, plan Pro y Webpay (API externa mockeada) ----------
from unittest.mock import patch  # noqa: E402

from core.models import Pago  # noqa: E402


class IntegracionTests(TestCase):
    def setUp(self):
        self.a = User.objects.create_user("ana", password="Clave-segura-123")
        self.b = User.objects.create_user("beto", password="Clave-segura-123")
        self.client.force_login(self.a)

    def _habitos(self, n, cli=None):
        cli = cli or self.client
        return [cli.post("/api/habitos/", {"nombre": f"H{i}", "meta_semanal": 3}, content_type="application/json")
                for i in range(n)]

    def test_jwt_obtener_y_usar_token(self):
        self.client.logout()
        r = self.client.post("/api/token/", {"username": "ana", "password": "Clave-segura-123"},
                             content_type="application/json")
        self.assertEqual(r.status_code, 200)
        r2 = self.client.get("/api/habitos/", HTTP_AUTHORIZATION="Bearer " + r.json()["access"])
        self.assertEqual(r2.status_code, 200)
        self.assertIn(self.client.get("/api/habitos/").status_code, (401, 403))

    def test_guardian_otro_usuario_no_accede(self):
        h = Habito.objects.create(usuario=self.a, nombre="Leer")
        self.assertTrue(self.a.has_perm("core.change_habito", h))
        self.assertFalse(self.b.has_perm("core.change_habito", h))
        self.client.force_login(self.b)
        self.assertEqual(self.client.delete(f"/api/habitos/{h.id}/").status_code, 404)

    def test_limite_free_y_pro(self):
        resp = self._habitos(4)
        self.assertEqual([r.status_code for r in resp], [201, 201, 201, 403])
        Pago.objects.create(usuario=self.a, buy_order="X1", monto=4990, estado="aprobado")
        self.assertEqual(self.client.post("/api/habitos/", {"nombre": "Extra"}, content_type="application/json").status_code, 201)
        self.assertEqual(self.client.get("/api/plan/").json()["plan"], "pro")

    @patch("core.webpay.requests.post")
    def test_iniciar_pago(self, post):
        post.return_value.json.return_value = {"token": "tok123", "url": "https://webpay3gint.transbank.cl/webpayserver/initTransaction"}
        post.return_value.raise_for_status.return_value = None
        r = self.client.post("/api/pagos/iniciar/")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json()["token"], "tok123")
        self.assertEqual(Pago.objects.get().estado, "pendiente")
        self.assertEqual(post.call_args.kwargs["json"]["amount"], 4990)

    @patch("core.webpay.requests.put")
    def test_retorno_aprobado(self, put):
        Pago.objects.create(usuario=self.a, buy_order="O1", monto=4990, token="tok1")
        put.return_value.json.return_value = {"status": "AUTHORIZED", "response_code": 0, "card_detail": {"card_number": "6623"}}
        put.return_value.raise_for_status.return_value = None
        r = self.client.post("/pagos/retorno/", {"token_ws": "tok1"})
        self.assertRedirects(r, "/?pago=ok", fetch_redirect_response=False)
        p = Pago.objects.get(token="tok1")
        self.assertEqual((p.estado, p.tarjeta_ultimos4), ("aprobado", "6623"))
        self.assertEqual(self.client.get("/api/estadisticas/").status_code, 200)

    @patch("core.webpay.requests.put")
    def test_retorno_rechazado_y_anulado(self, put):
        Pago.objects.create(usuario=self.a, buy_order="O2", monto=4990, token="tok2")
        Pago.objects.create(usuario=self.a, buy_order="O3", monto=4990, token="tok3")
        put.return_value.json.return_value = {"status": "FAILED", "response_code": -1}
        put.return_value.raise_for_status.return_value = None
        self.client.post("/pagos/retorno/", {"token_ws": "tok2"})
        self.assertEqual(Pago.objects.get(token="tok2").estado, "rechazado")
        self.client.get("/pagos/retorno/", {"TBK_TOKEN": "tok3"})
        self.assertEqual(Pago.objects.get(token="tok3").estado, "anulado")

    def test_estadisticas_solo_pro(self):
        self.assertEqual(self.client.get("/api/estadisticas/").status_code, 403)
