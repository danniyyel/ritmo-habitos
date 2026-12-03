"""Cliente minimo de la API REST de Webpay Plus (Transbank), consumida desde el servidor con requests."""
import requests
from django.conf import settings

RUTA = "/rswebpaytransaction/api/webpay/v1.2/transactions"
TIMEOUT = 15


def _headers():
    return {
        "Tbk-Api-Key-Id": settings.WEBPAY_COMMERCE_CODE,
        "Tbk-Api-Key-Secret": settings.WEBPAY_API_KEY,
        "Content-Type": "application/json",
    }


def crear_transaccion(buy_order, session_id, amount, return_url):
    """Devuelve {'token': ..., 'url': ...}. El navegador debe hacer POST de token_ws a esa url."""
    r = requests.post(
        settings.WEBPAY_BASE_URL + RUTA,
        json={"buy_order": buy_order, "session_id": session_id, "amount": amount, "return_url": return_url},
        headers=_headers(), timeout=TIMEOUT,
    )
    r.raise_for_status()
    return r.json()


def confirmar_transaccion(token):
    """Confirma el pago. Aprobado si status == 'AUTHORIZED' y response_code == 0."""
    r = requests.put(f"{settings.WEBPAY_BASE_URL}{RUTA}/{token}", headers=_headers(), timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()
