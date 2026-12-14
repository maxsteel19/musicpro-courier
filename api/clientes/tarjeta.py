"""Cliente HTTP para consumir la API /api/v1/ de Tarjeta (BeatPay Virtual).

Music Pro Courier actúa aquí como **Cliente**. Consume tres servicios del
sistema del compañero:

1. ``GET  /api/v1/cuentas/propia/``        datos de la cuenta de Courier en BeatPay.
2. ``GET  /api/v1/cuentas/propia/saldo/``  saldo disponible.
3. ``POST /api/v1/transferencias/``        pagar a otra cuenta (por ejemplo, un transportista externo).

La URL (IP y puerto del compañero), el usuario y la clave de servicio se leen
del archivo ``.env``: el día de la prueba solo se cambia ``TARJETA_API_URL``.

Autenticación: se pide un JWT al login del compañero y se envía en cada
solicitud como ``Authorization: Bearer <token>``. El token se guarda en la
caché de Django; si Tarjeta responde 401 (token vencido) se pide uno nuevo y
se reintenta **una sola vez**.
"""
import logging

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger('api.tarjeta')

CLAVE_CACHE_TOKEN = 'tarjeta_api_access_token'
MINUTOS_CACHE_TOKEN = 10
JSON_HEADERS = {'Accept': 'application/json'}


class ErrorTarjeta(Exception):
    """Error al comunicarse con Tarjeta, con un mensaje apto para mostrar al usuario."""

    def __init__(self, mensaje, estado_http=502, detalle=None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.estado_http = estado_http
        self.detalle = detalle or {}

    @property
    def es_rechazo(self):
        """True si Tarjeta respondió y rechazó la operación (4xx), no un fallo de red o del servidor."""
        return 400 <= self.estado_http < 500


def _texto_error(datos):
    """Extrae un mensaje legible del JSON de error que devuelve DRF."""
    if isinstance(datos, dict):
        if datos.get('detail'):
            return str(datos['detail'])
        partes = []
        for campo, errores in datos.items():
            if isinstance(errores, list):
                errores = ' '.join(str(e) for e in errores)
            partes.append(f'{campo}: {errores}')
        return '; '.join(partes)
    if isinstance(datos, list):
        return ' '.join(str(e) for e in datos)
    return str(datos)


class ClienteTarjeta:
    def __init__(self, base_url=None, usuario=None, clave=None, timeout=None, sesion=None):
        self.base_url = (base_url if base_url is not None else settings.TARJETA_API_URL).rstrip('/')
        self.usuario = usuario if usuario is not None else settings.TARJETA_API_USUARIO
        self.clave = clave if clave is not None else settings.TARJETA_API_CLAVE
        self.timeout = timeout or settings.TARJETA_API_TIMEOUT
        self.ruta_login = settings.TARJETA_API_LOGIN_PATH
        self.sesion = sesion or requests.Session()

    # ------------------------------------------------------------------
    # Configuración y token
    # ------------------------------------------------------------------
    @property
    def configurado(self):
        return bool(self.base_url and self.usuario and self.clave)

    def _enviar(self, metodo, ruta, **kwargs):
        """Hace la solicitud HTTP y traduce los fallos de red a ErrorTarjeta."""
        url = f'{self.base_url}{ruta}'
        try:
            return self.sesion.request(metodo, url, timeout=self.timeout, **kwargs)
        except requests.Timeout:
            logger.warning('Tarjeta no respondió a tiempo: %s %s', metodo, url)
            raise ErrorTarjeta(f'Tarjeta no respondió en {self.timeout} segundos.', 504)
        except requests.ConnectionError:
            logger.warning('No se pudo conectar con Tarjeta: %s %s', metodo, url)
            raise ErrorTarjeta(f'No se pudo conectar con Tarjeta en {self.base_url}. '
                               'Revise la IP, el puerto y que el servidor del compañero esté encendido.', 502)
        except requests.RequestException:
            logger.exception('Error HTTP inesperado con Tarjeta')
            raise ErrorTarjeta('Error inesperado al comunicarse con Tarjeta.', 502)

    def _obtener_token(self, renovar=False):
        if not self.configurado:
            raise ErrorTarjeta('La integración con Tarjeta no está configurada (revise TARJETA_API_URL, '
                               'TARJETA_API_USUARIO y TARJETA_API_CLAVE en el archivo .env).', 503)
        if not renovar:
            token = cache.get(CLAVE_CACHE_TOKEN)
            if token:
                return token
        respuesta = self._enviar('POST', self.ruta_login, headers=JSON_HEADERS,
                                 json={'username': self.usuario, 'password': self.clave})
        if respuesta.status_code in (400, 401, 403):
            raise ErrorTarjeta('Tarjeta rechazó las credenciales de integración de Music Pro Courier.', 401)
        datos = self._json(respuesta)
        token = datos.get('access') if isinstance(datos, dict) else None
        if not token:
            raise ErrorTarjeta('Tarjeta no entregó un token de acceso válido.', 502)
        cache.set(CLAVE_CACHE_TOKEN, token, MINUTOS_CACHE_TOKEN * 60)
        return token

    @staticmethod
    def _json(respuesta):
        if respuesta.status_code >= 500:
            raise ErrorTarjeta(f'Tarjeta tuvo un error interno (HTTP {respuesta.status_code}).', 502)
        try:
            return respuesta.json()
        except ValueError:
            raise ErrorTarjeta('Tarjeta respondió algo que no es JSON.', 502)

    # ------------------------------------------------------------------
    # Solicitud autenticada con reintento ante token vencido
    # ------------------------------------------------------------------
    def _solicitar(self, metodo, ruta, **kwargs):
        token = self._obtener_token()
        respuesta = self._enviar(metodo, ruta, headers={**JSON_HEADERS, 'Authorization': f'Bearer {token}'},
                                 **kwargs)
        if respuesta.status_code == 401:
            # Token vencido o revocado: se pide uno nuevo y se reintenta una vez.
            token = self._obtener_token(renovar=True)
            respuesta = self._enviar(metodo, ruta, headers={**JSON_HEADERS, 'Authorization': f'Bearer {token}'},
                                     **kwargs)

        datos = self._json(respuesta)
        if respuesta.status_code == 401:
            raise ErrorTarjeta('Tarjeta no aceptó el token de Music Pro Courier (401).', 401, datos)
        if respuesta.status_code == 403:
            raise ErrorTarjeta('Tarjeta negó el permiso para esta operación (403).', 403, datos)
        if respuesta.status_code == 404:
            raise ErrorTarjeta(f'Tarjeta: {_texto_error(datos)}', 404, datos)
        if respuesta.status_code >= 400:
            raise ErrorTarjeta(f'Tarjeta rechazó la solicitud: {_texto_error(datos)}', respuesta.status_code, datos)
        return datos

    # ------------------------------------------------------------------
    # Servicios consumidos
    # ------------------------------------------------------------------
    def cuenta_propia(self):
        """Servicio 1: ``GET /api/v1/cuentas/propia/``."""
        datos = self._solicitar('GET', '/api/v1/cuentas/propia/')
        if not isinstance(datos, dict) or 'id' not in datos:
            raise ErrorTarjeta('La respuesta de cuenta propia no tiene el formato esperado.', 502)
        return datos

    def saldo(self):
        """Servicio 2: ``GET /api/v1/cuentas/propia/saldo/``."""
        datos = self._solicitar('GET', '/api/v1/cuentas/propia/saldo/')
        try:
            datos['saldo_disponible'] = int(datos['saldo_disponible'])
        except (KeyError, TypeError, ValueError):
            raise ErrorTarjeta('La respuesta de saldo no tiene el formato esperado.', 502)
        return datos

    def transferir(self, *, cuenta_origen, cuenta_destino, monto, descripcion, identificador_externo):
        """Servicio 3: ``POST /api/v1/transferencias/``."""
        datos = self._solicitar('POST', '/api/v1/transferencias/', json={
            'cuenta_origen': int(cuenta_origen),
            'cuenta_destino': int(cuenta_destino),
            'monto': int(monto),
            'descripcion': descripcion,
            'identificador_externo': identificador_externo,
        })
        if not isinstance(datos, dict) or 'id' not in datos:
            raise ErrorTarjeta('La respuesta de la transferencia no tiene el formato esperado.', 502)
        return datos
