"""Inicio de sesión con JWT para la API.

Reutiliza el formulario de login de la web (``FormularioLogin``), así la API
tiene las mismas protecciones: bloqueo temporal tras varios intentos
fallidos, mensajes que no revelan si el usuario existe y registro en la
bitácora de auditoría.
"""
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from courier.auditoria import registrar
from courier.models import BloqueoAcceso
from courier.views.cuentas import FormularioLogin

from .permisos import rol_de


class UsuarioSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    nombre = serializers.SerializerMethodField()
    email = serializers.EmailField()
    rol = serializers.SerializerMethodField()

    def get_nombre(self, usuario):
        return usuario.get_full_name() or usuario.username

    def get_rol(self, usuario):
        return rol_de(usuario)


class LoginView(APIView):
    """``POST {"username": "...", "password": "..."}`` → tokens ``access`` y ``refresh``."""

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request):
        datos = request.data if isinstance(request.data, dict) else {}
        formulario = FormularioLogin(request=request._request, data={
            'username': datos.get('username', ''),
            'password': datos.get('password', ''),
        })
        if not formulario.is_valid():
            errores_generales = formulario.errors.as_data().get('__all__')
            if not errores_generales:
                # Faltan campos: se indica cuáles.
                return Response({'detail': 'Debe ingresar usuario y contraseña.', 'codigo': 'datos_invalidos',
                                 'errores': formulario.errors}, status=status.HTTP_400_BAD_REQUEST)
            error = errores_generales[0]
            codigo = 'cuenta_bloqueada' if error.code == 'bloqueada' else 'credenciales_invalidas'
            mensaje = error.message % error.params if error.params else error.message
            return Response({'detail': mensaje, 'codigo': codigo}, status=status.HTTP_401_UNAUTHORIZED)

        usuario = formulario.get_user()
        BloqueoAcceso.objects.filter(username=usuario.username.lower()).delete()
        registrar(request, 'login', usuario=usuario, descripcion='Inicio de sesión en la API (JWT).')
        refresh = RefreshToken.for_user(usuario)
        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'usuario': UsuarioSerializer(usuario).data,
        })


class LogoutView(APIView):
    """``POST {"refresh": "..."}``: invalida el refresh token (lista negra)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh = request.data.get('refresh') if isinstance(request.data, dict) else None
        if not refresh:
            return Response({'detail': 'Debe enviar el refresh token.', 'codigo': 'datos_invalidos'},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            RefreshToken(refresh).blacklist()
        except TokenError:
            return Response({'detail': 'El refresh token no es válido o ya fue usado.', 'codigo': 'token_invalido'},
                            status=status.HTTP_400_BAD_REQUEST)
        registrar(request, 'logout', descripcion='Cierre de sesión en la API (JWT).')
        return Response(status=status.HTTP_204_NO_CONTENT)


class UsuarioActualView(APIView):
    """``GET``: datos del usuario dueño del token."""

    def get(self, request):
        return Response(UsuarioSerializer(request.user).data)
