# Contrato de integración `/api/v1/`: Music Pro Courier (Transporte) ⇄ BeatPay Virtual (Tarjeta)

Este documento es para el compañero de Tarjeta. Resume lo que cada sistema publica, lo que consume y cómo autenticarse.

## Flujo acordado

1. Music Pro Courier entrega un envío. El envío queda como **cobro pendiente**.
2. **Tarjeta consulta los cobros** (`GET /api/v1/cobros-pendientes/` de Courier), cobra al cliente en BeatPay y **registra el pago** en Courier (`POST /api/v1/pagos-servicio/`). Courier marca el envío como pagado.
3. Tarjeta puede consultar el **seguimiento** del envío (`GET /api/v1/envios/<id>/seguimiento/`) y una **tarifa** estimada (`GET /api/v1/tarifas/`).
4. **Courier consulta su cuenta y su saldo** en BeatPay y **paga a transportistas externos** con `POST /api/v1/transferencias/` de Tarjeta.

## Autenticación (ambos sentidos)

Cada sistema crea un **usuario de servicio** para el otro y le entrega la clave en privado (nunca en GitHub).

| | Courier → Tarjeta | Tarjeta → Courier |
|---|---|---|
| Quién crea el usuario | Tarjeta crea `musicpro_courier` en BeatPay, **con su `Cuenta`, `Cliente` y una `Tarjeta` activa con saldo**, porque su API busca la cuenta del usuario del token | Courier ejecuta `python manage.py crear_usuario_integracion tarjeta_beatpay` |
| Login | `POST http://<IP Tarjeta>:8000/api/v0/auth/login/` | `POST http://<IP Courier>:8000/api/v1/auth/token/` |
| Cuerpo | `{"username": "...", "password": "..."}` | `{"username": "...", "password": "..."}` |
| Uso | `Authorization: Bearer <access>` | `Authorization: Bearer <access>` |

## Servicios que publica Courier (Tarjeta los consume)

| N.º | Método | Endpoint | Envía | Respuesta |
|---|---|---|---|---|
| 1 | GET | `/api/v1/cobros-pendientes/` (opcional `?desde=AAAA-MM-DD`) | — | `200` `{"cantidad":170,"total":4810100,"moneda":"CLP","cobros":[{"envio_id":99,"numero_envio":"ENV-2026-0099","monto":44200,...}]}` |
| 2 | POST | `/api/v1/pagos-servicio/` | `{"envio_id":99,"monto":44200,"id_transferencia":"45","cuenta_origen":"8"}` | `201` `{"pago_id":1,"numero_envio":"ENV-2026-0099","estado_pago":"pagado",...}`. Errores: `400` (monto distinto del costo, campos faltantes), `404` (envío no existe), `409` (ya pagado o aún no entregado) |
| 3 | GET | `/api/v1/envios/<id>/seguimiento/` | — | `200` estado, progreso, viaje (vehículo y conductor), incidencias y pago |
| 4 | GET | `/api/v1/tarifas/?peso=5&prioridad=alta` | — | `200` `{"total":10190,"moneda":"CLP",...}` |

Sin token: `401`. Con un usuario que no es de servicio: `403`.

## Servicios de Tarjeta que consume Courier

| N.º | Método | Endpoint | Uso en Courier |
|---|---|---|---|
| 1 | GET | `/api/v1/cuentas/propia/` | Muestra la cuenta y usa su `id` como `cuenta_origen` |
| 2 | GET | `/api/v1/cuentas/propia/saldo/` | Muestra el saldo y bloquea el pago si no alcanza |
| 3 | POST | `/api/v1/transferencias/` | Paga a otra cuenta: `{"cuenta_origen":3,"cuenta_destino":7,"monto":35000,"descripcion":"...","identificador_externo":"MPC-..."}` |

## Ejemplo para Tarjeta usando su `ClienteTransporte`

En el `.env` de BeatPay:

```
TRANSPORTE_API_BASE_URL=http://<IP Courier>:8000
TRANSPORTE_API_TOKEN=<access obtenido en /api/v1/auth/token/>
```

```python
cliente = ClienteTransporte()
cobros = cliente.get('/api/v1/cobros-pendientes/')
cobro = cobros['cobros'][0]
# ... registrar la transferencia en BeatPay y obtener su id ...
cliente.post('/api/v1/pagos-servicio/', {
    'envio_id': cobro['envio_id'], 'monto': cobro['monto'], 'id_transferencia': str(movimiento.id),
})
seguimiento = cliente.get(f"/api/v1/envios/{cobro['envio_id']}/seguimiento/")
```

> El access token de Courier dura 15 minutos. Conviene pedirlo con usuario y clave antes de cada uso, o renovarlo con `POST /api/v1/auth/refresh/`, en vez de fijarlo en el `.env`.

## Observación sobre el código de BeatPay (revisión del 14/12)

`_log_auditoria` (en `api/views_v0.py`) y `_log_auditoria_v1` (en `api/views_v1.py`) llaman a `Auditoria.objects.create(..., endpoint=..., metodo_http=...)`. Pero el modelo `core.Auditoria` solo tiene `usuario`, `accion`, `detalle` y `fecha`. Django lanza `TypeError`, así que el login y varios servicios v1 responderían **500**. Hay dos soluciones: quitar esos dos argumentos, o usar `api.AuditoriaAPI` (que necesita su migración).
