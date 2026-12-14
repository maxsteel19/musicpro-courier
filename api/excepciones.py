"""Manejo uniforme de errores de la API.

DRF ya convierte sus excepciones (validación, permisos, 404) en JSON. Este
manejador agrega dos cosas:

1. Un campo ``codigo`` corto y estable para que el frontend sepa qué pasó
   (por ejemplo ``token_invalido`` cuando la sesión expiró).
2. Cualquier error inesperado responde 500 con un mensaje genérico, sin
   mostrar el detalle técnico al cliente; el detalle queda en el log.
"""
import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger('api')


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
    if isinstance(datos, dict) and 'codigo' not in datos:
        codigo = getattr(exc, 'default_code', None)
        # simplejwt usa "token_not_valid" para tokens vencidos o alterados.
        if isinstance(datos.get('code'), str):
            codigo = datos.pop('code')
        if codigo == 'token_not_valid':
            codigo = 'token_invalido'
        if codigo:
            datos['codigo'] = codigo
    return respuesta
