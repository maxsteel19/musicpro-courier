"""Permisos de la API según el tipo de usuario.

- Usuarios internos (operadores y administradores): usan /api/v0/.
- Usuarios de servicio de otros sistemas (grupo ``sistemas_externos``):
  solo pueden usar /api/v1/. Así, la credencial entregada a otro sistema
  no sirve para modificar los envíos desde la API interna.
- Eliminar registros queda reservado a los administradores.
"""
from django.conf import settings
from rest_framework.permissions import SAFE_METHODS, BasePermission

from courier.decorators import es_administrador


def es_sistema_externo(usuario):
    return bool(
        usuario and usuario.is_authenticated
        and usuario.groups.filter(name=settings.GRUPO_SISTEMAS_EXTERNOS).exists()
    )


def rol_de(usuario):
    if es_sistema_externo(usuario):
        return 'sistema_externo'
    if es_administrador(usuario):
        return 'administrador'
    return 'operador'


class EsUsuarioInterno(BasePermission):
    message = 'Esta API es solo para usuarios de Music Pro Courier.'

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and not es_sistema_externo(request.user))


class SoloAdministradorElimina(BasePermission):
    message = 'Solo un administrador puede eliminar registros.'

    def has_permission(self, request, view):
        if request.method != 'DELETE':
            return True
        return es_administrador(request.user)


class EsSistemaExterno(BasePermission):
    """Para /api/v1/: sistemas externos autorizados o administradores (para pruebas)."""

    message = 'Su usuario no está autorizado para usar la API de integración.'

    def has_permission(self, request, view):
        usuario = request.user
        return bool(usuario and usuario.is_authenticated
                    and (es_sistema_externo(usuario) or es_administrador(usuario)))


class SoloLectura(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS
