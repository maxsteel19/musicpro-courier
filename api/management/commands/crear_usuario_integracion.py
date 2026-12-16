"""Crea (o reinicia) el usuario de servicio que usa otro sistema para llamar a /api/v1/.

Uso:
    python manage.py crear_usuario_integracion sistema_externo

Imprime una contraseña aleatoria que se entrega al otro sistema por un canal
privado (nunca se sube a GitHub). El usuario queda en el grupo
``sistemas_externos``: puede usar /api/v1/ pero no /api/v0/ ni el panel web.
"""
import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Crea o reinicia el usuario de servicio de un sistema externo (grupo sistemas_externos).'

    def add_arguments(self, parser):
        parser.add_argument('usuario', help='Nombre del usuario de servicio, por ejemplo sistema_externo.')
        parser.add_argument('--password', help='Contraseña a usar. Si se omite se genera una aleatoria.')

    def handle(self, *args, **opciones):
        grupo, _ = Group.objects.get_or_create(name=settings.GRUPO_SISTEMAS_EXTERNOS)
        clave = opciones.get('password') or secrets.token_urlsafe(18)
        usuario, creado = get_user_model().objects.get_or_create(username=opciones['usuario'])
        usuario.is_active = True
        usuario.is_staff = False
        usuario.is_superuser = False
        usuario.set_password(clave)
        usuario.save()
        usuario.groups.add(grupo)

        self.stdout.write(self.style.SUCCESS(
            f'Usuario de servicio {"creado" if creado else "actualizado"}: {usuario.username}'))
        self.stdout.write(f'Contraseña: {clave}')
        self.stdout.write('Entréguela por un canal privado a quien usará la API. Con ella obtiene su JWT en '
                          'POST /api/v1/auth/token/ y llama a los servicios con "Authorization: Bearer <access>".')
