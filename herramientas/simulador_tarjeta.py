"""Simulador mínimo de la API /api/v1/ de Tarjeta (BeatPay Virtual).

Sirve para ensayar la integración cuando el servidor del compañero no está
disponible. Responde con el mismo formato documentado por BeatPay Virtual
(docs/API_INTEGRACION_V1.md de su repositorio). NO se usa el día de la prueba.

Uso (en otra terminal):
    python herramientas/simulador_tarjeta.py            # escucha en el puerto 8001
Y en el .env de Courier:
    TARJETA_API_URL=http://127.0.0.1:8001
    TARJETA_API_USUARIO=musicpro_courier
    TARJETA_API_CLAVE=clave-demo
"""
import json
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

USUARIO, CLAVE = 'musicpro_courier', 'clave-demo'
TOKENS = set()
ESTADO = {'saldo': 250000, 'siguiente_id': 100}


class Manejador(BaseHTTPRequestHandler):
    def _responder(self, codigo, datos):
        cuerpo = json.dumps(datos).encode()
        self.send_response(codigo)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self):
        largo = int(self.headers.get('Content-Length') or 0)
        try:
            return json.loads(self.rfile.read(largo) or b'{}')
        except ValueError:
            return None

    def _autorizado(self):
        cabecera = self.headers.get('Authorization', '')
        if cabecera.startswith('Bearer ') and cabecera[7:] in TOKENS:
            return True
        self._responder(401, {'detail': 'Token inválido o ausente.'})
        return False

    def do_GET(self):
        if not self._autorizado():
            return
        if self.path == '/api/v1/cuentas/propia/':
            return self._responder(200, {'id': 3, 'titular': 'Music Pro Courier', 'estado': 'Activa',
                                         'tipo': 'Cuenta de ahorro', 'numero_cuenta': 3})
        if self.path == '/api/v1/cuentas/propia/saldo/':
            return self._responder(200, {'id': 3, 'saldo_disponible': ESTADO['saldo'], 'moneda': 'CLP',
                                         'estado': 'Activa'})
        self._responder(404, {'detail': 'No encontrado.'})

    def do_POST(self):
        datos = self._json()
        if datos is None:
            return self._responder(400, {'detail': 'JSON inválido.'})
        if self.path == '/api/v0/auth/login/':
            if datos.get('username') == USUARIO and datos.get('password') == CLAVE:
                token = secrets.token_hex(16)
                TOKENS.add(token)
                return self._responder(200, {'access': token, 'refresh': secrets.token_hex(16)})
            return self._responder(400, {'non_field_errors': ['Credenciales inválidas.']})
        if not self._autorizado():
            return
        if self.path == '/api/v1/transferencias/':
            monto = int(datos.get('monto') or 0)
            if datos.get('cuenta_origen') != 3:
                return self._responder(404, {'detail': 'Cuenta de origen no encontrada o no pertenece a este sistema.'})
            if monto <= 0 or monto > ESTADO['saldo']:
                return self._responder(400, {'detail': 'Saldo insuficiente.'})
            ESTADO['saldo'] -= monto
            ESTADO['siguiente_id'] += 1
            return self._responder(201, {'id': ESTADO['siguiente_id'], 'estado': 'Completado', 'monto': monto,
                                         'identificador_externo': datos.get('identificador_externo', '')})
        self._responder(404, {'detail': 'No encontrado.'})


if __name__ == '__main__':
    puerto = int(sys.argv[1]) if len(sys.argv) > 1 else 8001
    print(f'Simulador de Tarjeta escuchando en el puerto {puerto} de este equipo (usuario {USUARIO} / clave {CLAVE})')
    ThreadingHTTPServer(('0.0.0.0', puerto), Manejador).serve_forever()
