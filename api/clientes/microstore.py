"""Cliente HTTP para consumir la API /api/v1/ de MICRO-STORE (sistema del profesor).

Music Pro Courier actúa aquí como **Cliente**. La API del profesor no pide
credenciales: basta con la IP y el puerto, que se leen de ``MICROSTORE_API_URL``
en el archivo ``.env``.

Servicios consumidos:

1. ``GET  /api/v1/products/``          catálogo de productos.
2. ``GET  /api/v1/categories/``        categorías.
3. ``POST /api/v1/orders/``            crear un pedido: ``{"items": [{"product_id": 1, "quantity": 2}]}``
                                       (entre 1 y 100 ítems; cantidad de 1 a 1000).
4. ``GET  /api/v1/orders/<código>/``   seguimiento de un pedido por su código.

Los errores de MICRO-STORE llegan como ``{"detail": "..."}``.
"""
import logging
from urllib.parse import quote

import requests
from django.conf import settings

logger = logging.getLogger('api.microstore')

JSON_HEADERS = {'Accept': 'application/json'}
MAX_ITEMS = 100
MAX_CANTIDAD = 1000
# Nombres posibles del código de seguimiento en la respuesta al crear un pedido.
CLAVES_CODIGO = ('tracking_code', 'code', 'tracking', 'codigo', 'codigo_seguimiento', 'uuid')


class ErrorMicroStore(Exception):
    """Error al comunicarse con MICRO-STORE, con un mensaje apto para mostrar al usuario."""

    def __init__(self, mensaje, estado_http=502, detalle=None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.estado_http = estado_http
        self.detalle = detalle or {}


def _texto_error(datos):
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


def codigo_de_pedido(datos):
    """Busca el código de seguimiento en la respuesta de ``POST /api/v1/orders/``."""
    if not isinstance(datos, dict):
        return ''
    for clave in CLAVES_CODIGO:
        if datos.get(clave):
            return str(datos[clave])
    pedido = datos.get('order')
    if isinstance(pedido, dict):
        return codigo_de_pedido(pedido)
    if isinstance(datos.get('id'), str) and datos['id']:
        return datos['id']  # id de texto (por ejemplo un UUID): sirve como código de seguimiento
    return ''


class ClienteMicroStore:
    def __init__(self, base_url=None, timeout=None, sesion=None):
        self.base_url = (base_url if base_url is not None else settings.MICROSTORE_API_URL).rstrip('/')
        self.timeout = timeout or settings.MICROSTORE_API_TIMEOUT
        self.sesion = sesion or requests.Session()

    @property
    def configurado(self):
        return bool(self.base_url)

    def _solicitar(self, metodo, ruta, **kwargs):
        if not self.configurado:
            raise ErrorMicroStore('La integración con MICRO-STORE no está configurada '
                                  '(revise MICROSTORE_API_URL en el archivo .env).', 503)
        url = f'{self.base_url}{ruta}'
        try:
            respuesta = self.sesion.request(metodo, url, headers=JSON_HEADERS, timeout=self.timeout, **kwargs)
        except requests.Timeout:
            logger.warning('MICRO-STORE no respondió a tiempo: %s %s', metodo, url)
            raise ErrorMicroStore(f'MICRO-STORE no respondió en {self.timeout} segundos.', 504)
        except requests.ConnectionError:
            logger.warning('No se pudo conectar con MICRO-STORE: %s %s', metodo, url)
            raise ErrorMicroStore(f'No se pudo conectar con MICRO-STORE en {self.base_url}. '
                                  'Revise la IP, el puerto y que el servidor del profesor esté encendido.', 502)
        except requests.RequestException:
            logger.exception('Error HTTP inesperado con MICRO-STORE')
            raise ErrorMicroStore('Error inesperado al comunicarse con MICRO-STORE.', 502)

        if respuesta.status_code >= 500:
            raise ErrorMicroStore(f'MICRO-STORE tuvo un error interno (HTTP {respuesta.status_code}).', 502)
        try:
            datos = respuesta.json()
        except ValueError:
            raise ErrorMicroStore(f'MICRO-STORE respondió algo que no es JSON (HTTP {respuesta.status_code}).', 502)
        if respuesta.status_code >= 400:
            raise ErrorMicroStore(f'MICRO-STORE: {_texto_error(datos)}', respuesta.status_code, datos)
        return datos

    # ------------------------------------------------------------------
    # Servicios consumidos
    # ------------------------------------------------------------------
    def productos(self):
        """Servicio 1: ``GET /api/v1/products/``."""
        datos = self._solicitar('GET', '/api/v1/products/')
        if isinstance(datos, dict) and isinstance(datos.get('results'), list):
            datos = datos['results']  # por si la lista viene paginada
        if not isinstance(datos, list):
            raise ErrorMicroStore('La lista de productos no tiene el formato esperado.', 502)
        for producto in datos:
            try:
                producto['price'] = int(float(producto.get('price') or 0))
            except (TypeError, ValueError):
                pass
            # Nombres listos para mostrar (si no vienen, se usa el id).
            producto['category_name'] = producto.get('category_name') or producto.get('category') or ''
            producto['supplier_name'] = producto.get('supplier_name') or producto.get('supplier') or ''
        return datos

    def categorias(self):
        """Servicio 2: ``GET /api/v1/categories/``."""
        datos = self._solicitar('GET', '/api/v1/categories/')
        if isinstance(datos, dict) and isinstance(datos.get('results'), list):
            datos = datos['results']
        if not isinstance(datos, list):
            raise ErrorMicroStore('La lista de categorías no tiene el formato esperado.', 502)
        return datos

    def crear_pedido(self, items):
        """Servicio 3: ``POST /api/v1/orders/``.

        ``items`` es una lista de pares ``(product_id, quantity)``.
        """
        items = [(int(pid), int(cant)) for pid, cant in items]
        if not 1 <= len(items) <= MAX_ITEMS:
            raise ErrorMicroStore(f'El pedido debe tener entre 1 y {MAX_ITEMS} productos.', 400)
        if any(pid < 1 or not 1 <= cant <= MAX_CANTIDAD for pid, cant in items):
            raise ErrorMicroStore(f'Cada cantidad debe estar entre 1 y {MAX_CANTIDAD}.', 400)
        datos = self._solicitar('POST', '/api/v1/orders/', json={
            'items': [{'product_id': pid, 'quantity': cant} for pid, cant in items],
        })
        if not isinstance(datos, dict):
            raise ErrorMicroStore('La respuesta del pedido no tiene el formato esperado.', 502)
        return datos

    def seguimiento(self, codigo):
        """Servicio 4: ``GET /api/v1/orders/<código>/``."""
        codigo = (codigo or '').strip()
        if not codigo:
            raise ErrorMicroStore('Ingrese un código de seguimiento.', 400)
        datos = self._solicitar('GET', f'/api/v1/orders/{quote(codigo, safe="")}/')
        if not isinstance(datos, dict):
            raise ErrorMicroStore('La respuesta del seguimiento no tiene el formato esperado.', 502)
        return datos
