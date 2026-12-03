# Ritmo — hábitos y entrenamientos (Django + DRF + JWT + Guardian + Webpay Plus)

API REST para registrar hábitos diarios y entrenamientos, con dashboard web. Incluye el plan **Ritmo Pro**, que se paga con **Webpay Plus (Transbank)**, la integración externa de la pauta de la Evaluación N°4.

**Stack:** Python, Django 5, Django REST Framework, Simple JWT, Django Guardian, WhiteNoise, PostgreSQL (Render) / SQLite (local).

## Ejecutar en local (Windows PowerShell)
```
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```
Abrir http://127.0.0.1:8000 → Registro → crear hábitos. Tests: `python manage.py test`.

## Autenticación y autorización
- **JWT** (clientes de la API): `POST /api/token/` con `{"username","password"}` → `access` (30 min) y `refresh` (1 día). Renovar en `POST /api/token/refresh/`. Usar `Authorization: Bearer <access>`.
- **Sesión + CSRF** (dashboard web).
- **Django Guardian**: al crear un hábito o entrenamiento se asignan permisos *view/change/delete* solo a su dueño (señal `post_save`); la clase `PropietarioConGuardian` los verifica por objeto.
- **Throttling**: anónimos 10/min, usuarios 1000/hora.

```
curl -X POST http://127.0.0.1:8000/api/token/ -H "Content-Type: application/json" -d "{\"username\":\"ana\",\"password\":\"...\"}"
curl http://127.0.0.1:8000/api/habitos/ -H "Authorization: Bearer <access>"
```

## Endpoints (todos requieren autenticación salvo `token`)
| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/token/` · `/api/token/refresh/` | Obtener / renovar JWT |
| GET, POST | `/api/habitos/` | Listar / crear hábito (plan gratis: máx. 3; el 4.º devuelve 403) |
| GET, PUT, PATCH, DELETE | `/api/habitos/{id}/` | Detalle, editar, borrar |
| POST | `/api/habitos/{id}/marcar/` | Alterna cumplido hoy o `{"fecha":"YYYY-MM-DD"}` (no futuro) |
| GET, POST | `/api/entrenamientos/` | Listar (`?tipo=cardio`) / crear |
| GET, PUT, PATCH, DELETE | `/api/entrenamientos/{id}/` | Detalle, editar, borrar |
| GET | `/api/resumen/` | Minutos y sesiones de la semana, mejor racha, cumplimiento |
| GET | `/api/plan/` | Plan actual (`free`/`pro`), hábitos usados, límite, precio |
| POST | `/api/pagos/iniciar/` | Crea la transacción en Webpay → `{url, token}` |
| GET | `/api/pagos/` | Historial de pagos del usuario |
| GET | `/api/estadisticas/` | **Solo Pro**: cumplimiento por hábito (4 semanas), minutos por tipo, intensidad promedio |
| GET/POST | `/pagos/retorno/` | Retorno de Transbank (confirma o anula el pago) |

Ejemplo crear hábito: `POST /api/habitos/` `{"nombre":"Leer 20 min","meta_semanal":5,"color":"#e4572e"}` → `201`.

## Integración externa: Webpay Plus (Transbank)
Django consume la API REST de Transbank **desde el servidor** (`core/webpay.py`, librería `requests`):
1. `POST /api/pagos/iniciar/` → el servidor llama `POST …/rswebpaytransaction/api/webpay/v1.2/transactions` y recibe `token` y `url`.
2. El navegador envía `token_ws` por POST a esa `url` (formulario de Webpay).
3. El usuario paga; Transbank redirige a `/pagos/retorno/`.
4. El servidor llama `PUT …/transactions/{token}` para **confirmar**: aprobado si `status == "AUTHORIZED"` y `response_code == 0`.
5. Se guarda el `Pago` (modelo con estado, últimos 4 dígitos) y el usuario pasa a **Pro**.

Por defecto usa el **ambiente de integración** (pruebas, sin dinero real). Tarjeta de prueba (verificar en transbankdevelopers.cl): VISA `4051 8856 0044 6623`, CVV `123`, cualquier fecha futura; RUT `11.111.111-1`, clave `123`. Para producción: `WEBPAY_BASE_URL=https://webpay3g.transbank.cl` y credenciales propias.

## Deploy en Render
1. Subir esta carpeta a GitHub (`git update-index --chmod=+x build.sh` para conservar el permiso).
2. Render → **New → Blueprint** → elegir el repositorio (usa `render.yaml`: web service + base `ritmo-db`).
3. Build: `./build.sh` · Start: `gunicorn config.wsgi:application`.
4. Variables: `DATABASE_URL` (automática), `SECRET_KEY` (autogenerada), `DEBUG=0`, `PYTHON_VERSION`, `WEBPAY_*` (opcionales, hay valores de prueba).
5. Admin: `python manage.py createsuperuser` en la Shell de Render.

Nota: el plan gratis de Render "duerme" el servicio (primera carga 30–50 s) y su PostgreSQL gratis caduca a los 30 días.

## Variables de entorno
`SECRET_KEY`, `DEBUG`, `DATABASE_URL`, `RENDER_EXTERNAL_HOSTNAME`, `WEBPAY_BASE_URL`, `WEBPAY_COMMERCE_CODE`, `WEBPAY_API_KEY`, `PLAN_PRO_MONTO` (4990), `LIMITE_HABITOS_FREE` (3).

## Estructura
`config/` (settings, urls) · `core/` (`models.py`, `serializers.py`, `views.py` con ViewSets y vistas de pago, `api_urls.py`, `permissions.py`, `signals.py`, `planes.py`, `webpay.py`, `tests.py`).
