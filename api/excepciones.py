"""Manejo uniforme de errores de la API.

DRF ya convierte sus excepciones (validación, permisos, 404) en JSON. Este
manejador agrega dos cosas:

1. Un campo ``codigo`` corto y estable para que el frontend sepa qué pasó
   (por ejemplo ``token_invalido`` cuando la sesión expiró).
2. Cualquier error inesperado responde 500 con un mensaje genérico, sin
   mostrar el detalle técnico al cliente; el detalle queda en el log.
"""
import logging

from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger('api')

CODIGOS = {
    'not_authenticated': 'no_autenticado',
    'authentication_failed': 'no_autenticado',
    'token_not_valid': 'token_invalido',
    'permission_denied': 'sin_permiso',
    'not_found': 'no_encontrado',
    'method_not_allowed': 'metodo_no_permitido',
    'throttled': 'demasiados_intentos',
    'parse_error': 'json_invalido',
    'unsupported_media_type': 'formato_no_soportado',
}


def manejador_excepciones(exc, context):
    respuesta = exception_handler(exc, context)

    if respuesta is None:
        vista = context.get('view')
        logger.exception('Error no controlado en %s', vista.__class__.__name__ if vista else 'API')
        return Response(
            {'detail': 'Ocurrió un error interno. Intente nuevamente más tarde.', 'codigo': 'error_interno'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    datos = respuesta.data
    # Los errores de validación (400) quedan como {campo: [mensajes]} para que
    # el frontend marque cada campo; los demás reciben un "codigo".
    if isinstance(exc, exceptions.ValidationError) or not isinstance(datos, dict) or 'codigo' in datos:
        return respuesta
    if isinstance(exc, Http404):
        codigo = 'not_found'
    else:
        codigo = getattr(exc, 'default_code', None)
    if isinstance(datos.get('code'), str):
        codigo = datos.pop('code')  # simplejwt informa "token_not_valid"
        datos.pop('messages', None)
    datos['codigo'] = CODIGOS.get(codigo, codigo or 'error')
    return respuesta
