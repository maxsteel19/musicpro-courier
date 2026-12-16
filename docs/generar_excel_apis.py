"""Genera docs/E4_Documentacion_APIs_MusicPro_Courier.xlsx (Evaluación 4).

Uso:  python docs/generar_excel_apis.py
Los ejemplos JSON son respuestas reales obtenidas del proyecto con datos de prueba.
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

SALIDA = Path(__file__).with_name('E4_Documentacion_APIs_MusicPro_Courier.xlsx')
COURIER_BACK = 'Music Pro Courier (Transporte) — Backend Django'
COURIER_FRONT = 'Music Pro Courier — Frontend React'
TARJETA = 'BeatPay Virtual (Tarjeta) — Backend Django'

# Textos que se repiten en varias filas.
SIN_TOKEN = 'Sin token (credenciales)'
OK_200_401 = '200 OK / 401'
JWT = 'JWT Bearer'
OK_200 = '200 OK'
URL_ENVIO_301 = '/api/v0/envios/301/'
SIN_BODY = 'Sin body'
POST_LOGIN_V0 = 'POST /api/v0/auth/login/'
GET_ENVIOS_V0 = 'GET /api/v0/envios/'
GET_COBROS_V1 = 'GET /api/v1/cobros-pendientes/'
POST_PAGOS_V1 = 'POST /api/v1/pagos-servicio/'
HERRAMIENTA_IA = 'Claude Code'

# Integración con MICRO-STORE (servidor del profesor, API abierta sin JWT).
MICROSTORE = 'MICRO-STORE (profesor) — Backend Django'
URL_MICROSTORE = 'http://10.38.1.41:5001'
SIN_AUTH_MS = 'Sin autenticación (API abierta del profesor)'
CODIGO_MS = '2c032102-e232-4f97-887c-41b227d63ed2'
POST_PEDIDOS_MS = 'POST /api/v1/orders/'
# Respuesta real del pedido creado desde Courier el 14-12-2026 (POST y GET de seguimiento devuelven lo mismo).
JSON_PEDIDO_MS = ('{"tracking_code":"' + CODIGO_MS + '","tracking_url":"/api/v1/orders/' + CODIGO_MS + '/",'
                  '"status":"preparing","status_label":"Preparing","updated_at":"2026-12-14T18:06:02.435123+00:00",'
                  '"items":[{"product_id":6,"name":"Samsung Galaxy S24","quantity":3,"unit_price":"165000",'
                  '"subtotal":"495000"}],"currency":"CLP","total":"495000"}')

ROJO = PatternFill('solid', fgColor='C8102E')
GRIS = PatternFill('solid', fgColor='F2F2F2')
VERDE = PatternFill('solid', fgColor='E2F0D9')
AMARILLO = PatternFill('solid', fgColor='FFF2CC')
BORDE = Border(*(Side(style='thin', color='BFBFBF'),) * 4)

COLUMNAS_API = ['N.º', 'Sistema proveedor', 'Sistema cliente', 'Versión API', 'Método HTTP', 'Endpoint', 'Propósito',
                'Parámetros / JSON enviado', 'Autenticación', 'Respuesta JSON', 'Código HTTP',
                'Funcionalidad interna / UI', 'Estado']
ANCHOS_API = [5, 26, 26, 10, 9, 30, 32, 42, 18, 55, 14, 42, 16]


def hoja(libro, titulo, subtitulo, columnas, anchos, filas, primera=False):
    ws = libro.active if primera else libro.create_sheet()
    ws.title = titulo
    ws['A1'] = titulo.upper()
    ws['A1'].font = Font(bold=True, size=14, color='C8102E')
    ws['A2'] = subtitulo
    ws['A2'].font = Font(italic=True, color='595959')
    for i, (nombre, ancho) in enumerate(zip(columnas, anchos), start=1):
        celda = ws.cell(row=4, column=i, value=nombre)
        celda.font = Font(bold=True, color='FFFFFF')
        celda.fill = ROJO
        celda.alignment = Alignment(wrap_text=True, vertical='center')
        celda.border = BORDE
        ws.column_dimensions[get_column_letter(i)].width = ancho
    for f, fila in enumerate(filas, start=5):
        for c, valor in enumerate(fila, start=1):
            celda = ws.cell(row=f, column=c, value=valor)
            celda.alignment = Alignment(wrap_text=True, vertical='top')
            celda.border = BORDE
            if f % 2 == 0:
                celda.fill = GRIS
        estado = str(fila[-1])
        if estado.startswith(('Funcional', 'OK')):
            ws.cell(row=f, column=len(fila)).fill = VERDE
        elif estado.startswith(('Pendiente', 'En prueba')):
            ws.cell(row=f, column=len(fila)).fill = AMARILLO
    ws.freeze_panes = 'A5'
    return ws


def main():
    libro = Workbook()

    # ------------------------------------------------------------------ v0
    v0 = [
        (1, 'POST', '/api/v0/auth/login/', 'Iniciar sesión y recibir JWT',
         '{"username":"operador","password":"••••"}', SIN_TOKEN,
         '{"access":"<jwt>","refresh":"<refresh>","usuario":{"id":2,"username":"operador","nombre":"operador","email":"op@musicpro.cl","rol":"operador"}}',
         OK_200_401, 'Valida con el formulario de login de Django (bloqueo tras 5 intentos) y registra en auditoría. React guarda los tokens.'),
        (2, 'GET', '/api/v0/envios/?page=1&q=&estado=', 'Listar envíos (paginado y con filtros)', 'Sin body. Filtros: q, estado, prioridad, pagado',
         JWT, '{"count":300,"next":"…?page=2","previous":null,"results":[{"id":300,"numero_envio":"ENV-2026-0300","sucursal_origen_nombre":"Music Pro - Sede Principal","sucursal_destino_nombre":"Music Pro - Franquicia Temuco","estado":"entregado","estado_display":"Entregado","costo":15340,"pagado":false,…}]}',
         OK_200, 'Envio.objects.select_related(...).filter(...) con Django ORM; React muestra la tabla.'),
        (3, 'GET', '/api/v0/envios/300/', 'Consultar un envío por ID', 'ID de ruta: 300', JWT,
         '{"id":300,"numero_envio":"ENV-2026-0300","paquete":12,"paquete_descripcion":"Teclado Yamaha PSR-SX900","viaje_codigo":"VJ-0640","estado":"entregado","progreso":100,"costo":15340,"pagado":false,"creado_por":null}',
         '200 OK / 404', 'Detalle del envío en React.'),
        (4, 'POST', '/api/v0/envios/', 'Crear envío',
         '{"numero_envio":"ENV-REACT-001","sucursal_origen":1,"sucursal_destino":2,"paquete":5,"prioridad":"alta"}', JWT,
         '{"id":301,"numero_envio":"ENV-REACT-001","estado":"pendiente","prioridad":"alta","costo":10190,"pagado":false,"creado_por":"operador",…}',
         '201 Created / 400', 'Valida (origen ≠ destino, fechas, sucursal activa, número único) y calcula la tarifa si no se envía costo.'),
        (5, 'PUT', URL_ENVIO_301, 'Actualizar todos los campos editables',
         '{"numero_envio":"ENV-REACT-001","sucursal_origen":1,"sucursal_destino":2,"paquete":5,"prioridad":"alta","observaciones":"Instrumento frágil"}',
         JWT, '{"id":301,…,"observaciones":"Instrumento frágil"}', '200 OK / 400', 'Formulario de edición completo en React.'),
        (6, 'PATCH', URL_ENVIO_301, 'Modificar solo algunos campos', '{"estado":"entregado"}', JWT,
         '{"id":301,"estado":"entregado","estado_display":"Entregado","progreso":100,"fecha_entrega_real":"2026-12-14T00:40:12-03:00",…}',
         OK_200, 'Botón "Marcar entregado": fija progreso 100 % y fecha de entrega.'),
        (7, 'DELETE', URL_ENVIO_301, 'Eliminar envío', 'ID de ruta: 301', 'JWT Bearer (administrador)', 'Sin cuerpo',
         '204 No Content / 403 / 409', 'Solo administradores (403 para operadores). Un envío ya pagado por Tarjeta no se elimina (409).'),
        (8, 'GET', '/api/v0/auth/me/', 'Identificar usuario autenticado', SIN_BODY, JWT,
         '{"id":2,"username":"operador","nombre":"operador","email":"op@musicpro.cl","rol":"operador"}', OK_200, 'Muestra usuario y rol en la barra superior.'),
        (9, 'POST', '/api/v0/auth/refresh/', 'Renovar el access token', '{"refresh":"<refresh>"}', 'Refresh token',
         '{"access":"<jwt nuevo>","refresh":"<refresh nuevo>"}', OK_200_401, 'React lo usa automáticamente al recibir 401; el refresh anterior queda en lista negra.'),
        (10, 'POST', '/api/v0/auth/logout/', 'Cerrar sesión', '{"refresh":"<refresh>"}', JWT, 'Sin cuerpo', '204 No Content',
         'Invalida el refresh token en el servidor.'),
        (11, 'GET', '/api/v0/catalogos/', 'Opciones del formulario', SIN_BODY, JWT,
         '{"sucursales":[{"id":1,"nombre":"Music Pro - Sede Principal","ciudad":"Santiago","activa":true}],"paquetes":[…],"viajes":[…],"estados":[{"valor":"pendiente","texto":"Pendiente"}],"prioridades":[…]}',
         OK_200, 'Llena los selectores del formulario de envíos.'),
    ]
    hoja(libro, 'API v0 - CRUD', 'API interna: el frontend React consume el CRUD de envíos del backend Django.',
         COLUMNAS_API, ANCHOS_API,
         [(n, COURIER_BACK, COURIER_FRONT, 'v0 (interna)', m, e, p, j, a, r, c, f, 'Funcional') for n, m, e, p, j, a, r, c, f in v0],
         primera=True)

    pruebas_v0 = [
        ('P01', 'Inicio de sesión válido', POST_LOGIN_V0, 'Credenciales válidas', '200', 'Recibe access y refresh; entra al listado', 'OK', '02_listado_envios.png · test_login_valido_entrega_tokens_y_usuario'),
        ('P02', 'Credenciales incorrectas', POST_LOGIN_V0, 'Clave errónea', '401', 'Mensaje de credenciales incorrectas', 'OK', '01_login_401_credenciales.png · test_credenciales_incorrectas_responden_401'),
        ('P03', 'Token ausente', GET_ENVIOS_V0, 'Sin cabecera Authorization', '401', 'API deniega acceso', 'OK', 'test_sin_token_responde_401'),
        ('P04', 'Token expirado', GET_ENVIOS_V0, 'Access y refresh inválidos', '401', 'React informa "Su sesión expiró" y vuelve al login', 'OK', '07_sesion_expirada_401.png · test_token_expirado_responde_401_token_invalido'),
        ('P05', 'Listado de envíos', GET_ENVIOS_V0, 'JWT válido', '200', 'React muestra los 300 envíos paginados', 'OK', '02_listado_envios.png · test_listar_envios'),
        ('P06', 'Envío inexistente', 'GET /api/v0/envios/999999/', 'ID inexistente', '404', 'Mensaje "El envío solicitado no existe"', 'OK', '09_envio_inexistente_404.png · test_envio_inexistente_404'),
        ('P07', 'Creación correcta', 'POST /api/v0/envios/', 'Datos válidos', '201', 'Se abre el detalle del nuevo envío', 'OK', '05_envio_creado_201.png · test_crear_envio_calcula_costo_y_registra_creador'),
        ('P08', 'Validación de creación', 'POST /api/v0/envios/', 'Campos vacíos, número duplicado, progreso > 100', '400', 'Errores bajo cada campo', 'OK', '04_validacion_400.png · test_crear_con_datos_invalidos_400'),
        ('P09', 'Actualización completa', 'PUT /api/v0/envios/{id}/', 'Todos los campos válidos', '200', 'La interfaz muestra los cambios', 'OK', '06_envio_actualizado_put_patch.png · test_actualizar_completo_put'),
        ('P10', 'Actualización parcial', 'PATCH /api/v0/envios/{id}/', 'Solo estado', '200', 'Estado "Entregado" y progreso 100 %', 'OK', '06_envio_actualizado_put_patch.png · test_actualizar_parcial_patch'),
        ('P11', 'Eliminación', 'DELETE /api/v0/envios/{id}/', 'Administrador', '204', 'El envío desaparece del listado', 'OK', '08_envio_eliminado_204.png · test_administrador_elimina_204'),
        ('P12', 'Acceso no autorizado', 'DELETE /api/v0/envios/{id}/', 'JWT de operador', '403', 'Operación bloqueada (el botón no se muestra)', 'OK', 'test_operador_no_puede_eliminar_403'),
        ('P13', 'Bloqueo por intentos', POST_LOGIN_V0, '5 claves incorrectas', '401', 'Mensaje de cuenta bloqueada', 'OK', 'test_bloqueo_tras_intentos_fallidos'),
    ]
    hoja(libro, 'Pruebas v0', 'Resultados reales: pruebas automáticas (python manage.py test api) y capturas en docs/evidencias/.',
         ['ID', 'Caso de prueba', 'Método y endpoint', 'Entrada / condición', 'HTTP esperado', 'Resultado en interfaz', 'Estado real', 'Evidencia'],
         [6, 28, 30, 32, 10, 40, 10, 60], pruebas_v0)

    # ------------------------------------------------------------------ v1 proveedor
    prov = [
        (1, 'POST', '/api/v1/auth/token/', 'Obtener JWT del usuario de servicio', '{"username":"tarjeta_beatpay","password":"••••"}', SIN_TOKEN,
         '{"access":"<jwt>","refresh":"<refresh>","usuario":{"username":"tarjeta_beatpay","rol":"sistema_externo"}}', OK_200_401,
         'Usuario creado con: python manage.py crear_usuario_integracion tarjeta_beatpay (grupo sistemas_externos).'),
        (2, 'GET', '/api/v1/cobros-pendientes/', 'Entregar los envíos entregados que Tarjeta debe pagar', 'Opcional: ?desde=AAAA-MM-DD', JWT,
         '{"cantidad":170,"total":4810100,"moneda":"CLP","cobros":[{"envio_id":99,"numero_envio":"ENV-2026-0099","descripcion":"Violín Stentor Student II","origen":"Music Pro - Sede Principal","destino":"Music Pro - Sucursal La Serena","prioridad":"baja","fecha_entrega_real":"2025-10-20T15:17:36-03:00","monto":44200,"moneda":"CLP"}]}',
         OK_200, 'Consulta ORM: Envio entregado, sin PagoServicio y con costo > 0.'),
        (3, 'POST', '/api/v1/pagos-servicio/', 'Registrar el pago de un envío hecho en Tarjeta',
         '{"envio_id":99,"monto":44200,"id_transferencia":"45","cuenta_origen":"8"}', JWT,
         '{"pago_id":1,"envio_id":99,"numero_envio":"ENV-2026-0099","monto":44200,"id_transferencia":"45","cuenta_origen":"8","estado_pago":"pagado","fecha":"2026-12-14T00:42:36-03:00"}',
         '201 Created / 400 / 404 / 409', 'Crea PagoServicio. Valida monto = costo, envío entregado, sin pago previo e ID de transferencia único. Se ve en la pantalla "Integración Tarjeta".'),
        (4, 'GET', '/api/v1/envios/99/seguimiento/', 'Entregar el seguimiento de un envío', 'ID de ruta: 99', JWT,
         '{"envio_id":99,"numero_envio":"ENV-2026-0099","estado":"entregado","progreso":100,"origen":"Music Pro - Sede Principal","destino":"Music Pro - Sucursal La Serena","viaje":{"codigo":"VJ-0152","estado":"finalizado","vehiculo":"PWRF-77","conductor":"Celeste Gómez Olivares"},"incidencias":[],"costo":44200,"pagado":true,"id_transferencia":"45"}',
         '200 OK / 404', 'Une envío, viaje, vehículo, conductor, incidencias y pago con el ORM.'),
        (5, 'GET', '/api/v1/tarifas/?peso=5&prioridad=alta', 'Consultar el costo estimado de un envío', 'peso (kg) y prioridad (baja|media|alta|urgente)', JWT,
         '{"peso_kg":5.0,"prioridad":"alta","tarifa_base":4990,"valor_por_kg":700,"recargo_porcentaje":20,"total":10190,"moneda":"CLP"}',
         '200 OK / 400', 'Misma fórmula con la que se calcula Envio.costo (courier/tarifas.py).'),
    ]
    hoja(libro, 'API v1 - Proveedor', 'Servicios que Music Pro Courier PUBLICA para Tarjeta (mínimo 3: se publican 4 más el login).',
         COLUMNAS_API, ANCHOS_API,
         [(n, COURIER_BACK, TARJETA, 'v1 (externa)', m, e, p, j, a, r, c, f, 'Funcional (pendiente prueba en red con el compañero)')
          for n, m, e, p, j, a, r, c, f in prov])

    # ------------------------------------------------------------------ v1 cliente
    cli = [
        (1, 'POST', '/api/v0/auth/login/ (de Tarjeta)', 'Obtener JWT en BeatPay con el usuario de servicio de Courier',
         '{"username":"<TARJETA_API_USUARIO>","password":"<TARJETA_API_CLAVE>"}', SIN_TOKEN, '{"access":"<jwt>","refresh":"<refresh>","usuario":{…}}', OK_200,
         'ClienteTarjeta guarda el token en caché 10 min y lo renueva si Tarjeta responde 401.'),
        (2, 'GET', '/api/v1/cuentas/propia/', 'Consultar la cuenta de Music Pro Courier en BeatPay', SIN_BODY, JWT,
         '{"id":3,"titular":"Music Pro Courier","estado":"Activa","tipo":"Cuenta de ahorro","numero_cuenta":3}', OK_200,
         'Pantalla "Integración Tarjeta": muestra la cuenta y usa su id como cuenta_origen al pagar.'),
        (3, 'GET', '/api/v1/cuentas/propia/saldo/', 'Consultar el saldo disponible', SIN_BODY, JWT,
         '{"id":3,"saldo_disponible":250000,"moneda":"CLP","estado":"Activa"}', OK_200,
         'Muestra el saldo y, antes de pagar, bloquea la transferencia si el saldo no alcanza.'),
        (4, 'POST', '/api/v1/transferencias/', 'Pagar a otra cuenta (p. ej. transportista externo por un viaje)',
         '{"cuenta_origen":3,"cuenta_destino":7,"monto":35000,"descripcion":"Pago a transportista externo por viaje Santiago - Temuco","identificador_externo":"MPC-20261214004413-B7EA1B"}',
         JWT, '{"id":101,"estado":"Completado","monto":35000,"identificador_externo":"MPC-20261214004413-B7EA1B"}', '201 Created',
         'Guarda TransferenciaTarjeta (completada / rechazada / error) asociada al viaje y la muestra en la pantalla.'),
    ]
    hoja(libro, 'API v1 - Cliente', 'Servicios de Tarjeta que Music Pro Courier CONSUME desde su Django con requests (mínimo 3).',
         COLUMNAS_API, ANCHOS_API,
         [(n, TARJETA, COURIER_BACK, 'v1 (externa)', m, e, p, j, a, r, c, f, 'En prueba (probado con simulador; pendiente con el servidor del compañero)')
          for n, m, e, p, j, a, r, c, f in cli])

    # ------------------------------------------------------------------ v1 cliente MICRO-STORE
    microstore = [
        (1, 'GET', '/api/v1/products/', 'Consultar el catálogo de productos de MICRO-STORE', SIN_BODY, SIN_AUTH_MS,
         '[{"id":30,"sku":"MS-030","name":"Amazfit Reloj Bip 5","price":"40000","stock":71,"category":5,'
         '"category_name":"Relojes y pulseras","supplier":14,"supplier_name":"Amazfit",…}]',
         OK_200, 'ClienteMicroStore.productos(): la pantalla "MICRO-STORE (profesor)" muestra los 30 productos con '
                 'categoría, proveedor, precio y stock, y una columna Cantidad para armar el pedido.',
         f'Funcional (probado contra {URL_MICROSTORE})'),
        (2, 'POST', '/api/v1/orders/', 'Crear un pedido con los productos y cantidades elegidas',
         '{"items":[{"product_id":6,"quantity":3}]}', SIN_AUTH_MS, JSON_PEDIDO_MS, '201 Created / 400 / 404 / 409',
         'ClienteMicroStore.crear_pedido(): valida 1–100 productos y cantidades de 1 a 1000 antes de enviar; muestra el '
         'código de seguimiento, lo registra en la bitácora de auditoría y abre su seguimiento.',
         'Funcional (pedido real creado el 14-12-2026)'),
        (3, 'GET', f'/api/v1/orders/{CODIGO_MS}/', 'Consultar el estado de un pedido por su código de seguimiento',
         f'Código de ruta: {CODIGO_MS}', SIN_AUTH_MS, JSON_PEDIDO_MS, '200 OK / 404',
         'ClienteMicroStore.seguimiento(): la tarjeta "Seguimiento de pedido" muestra estado, productos y total.',
         'Funcional (pedido real → 200; código inexistente → 404)'),
    ]
    hoja(libro, 'API v1 - MICRO-STORE',
         f'Servicios de MICRO-STORE (servidor del profesor, {URL_MICROSTORE}) que Music Pro Courier CONSUME desde su '
         'Django con requests. Su API es abierta: no usa JWT.',
         COLUMNAS_API, ANCHOS_API,
         [(n, MICROSTORE, COURIER_BACK, 'v1 (externa)', m, e, p, j, a, r, c, f, estado)
          for n, m, e, p, j, a, r, c, f, estado in microstore])

    pruebas_v1 = [
        ('I01', 'Proveedor', 'Sin token', GET_COBROS_V1, '401', 'Rechaza la solicitud', 'OK', 'test_sin_token_401'),
        ('I02', 'Proveedor', 'Usuario interno usa v1', GET_COBROS_V1, '403', 'Solo sistemas externos', 'OK', 'test_operador_interno_no_usa_api_de_integracion_403'),
        ('I03', 'Proveedor', 'Cobros pendientes', GET_COBROS_V1, '200', 'Lista con monto y total', 'OK', 'test_cobros_pendientes_lista_entregados_sin_pago'),
        ('I04', 'Proveedor', 'Pago válido', POST_PAGOS_V1, '201', 'Envío queda pagado y sale de cobros', 'OK', 'test_registrar_pago · 10_integracion_tarjeta_v1.png'),
        ('I05', 'Proveedor', 'Pago duplicado', POST_PAGOS_V1, '409 / 400', 'No se paga dos veces', 'OK', 'test_pago_duplicado_409'),
        ('I06', 'Proveedor', 'Monto incorrecto', POST_PAGOS_V1, '400', 'Indica el monto exacto', 'OK', 'test_pago_con_monto_distinto_400'),
        ('I07', 'Proveedor', 'Seguimiento', 'GET /api/v1/envios/{id}/seguimiento/', '200 / 404', 'Estado, viaje e incidencias', 'OK', 'test_seguimiento'),
        ('I08', 'Proveedor', 'Tarifa', 'GET /api/v1/tarifas/', '200 / 400', 'Costo estimado', 'OK', 'test_tarifas'),
        ('I09', 'Cliente', 'Pago desde BeatPay', 'GET cuenta + GET saldo + POST transferencias', '201', 'Transferencia completada con ID de Tarjeta', 'OK (simulador)', 'test_pago_exitoso_usa_los_tres_servicios · 10_integracion_tarjeta_v1.png'),
        ('I10', 'Cliente', 'Saldo insuficiente', 'GET saldo', '200', 'No se envía la transferencia', 'OK (simulador)', 'test_saldo_insuficiente_no_transfiere'),
        ('I11', 'Cliente', 'Token vencido en Tarjeta', 'GET saldo', '401 → 200', 'Renueva el token y reintenta una vez', 'OK', 'test_token_vencido_se_renueva_y_reintenta'),
        ('I12', 'Cliente', 'Tarjeta niega permiso', 'GET cuenta', '403', 'Mensaje de permiso denegado', 'OK', 'test_403_y_404'),
        ('I13', 'Cliente', 'Servidor del compañero apagado', 'cualquiera', '— (502/504)', 'Mensaje con la IP configurada, sin caerse', 'OK', 'test_servidor_apagado_o_lento'),
        ('I14', 'Ambos', 'Prueba en red con el compañero', 'Todos los servicios v1', '—', 'Flujo completo entre ambos equipos', 'Pendiente', 'Completar el día de la prueba'),
        ('M01', 'Cliente MICRO-STORE', 'Catálogo', 'GET /api/v1/products/', '200', 'La pantalla muestra los 30 productos', 'OK (en vivo)',
         f'Servidor del profesor {URL_MICROSTORE} · test_productos_sin_credenciales_y_precio_entero'),
        ('M02', 'Cliente MICRO-STORE', 'Crear pedido', POST_PEDIDOS_MS, '201', 'Mensaje con el código de seguimiento', 'OK (en vivo)',
         f'Pedido {CODIGO_MS} (3 × Samsung Galaxy S24, total 495000 CLP) · test_crear_pedido_redirige_al_seguimiento'),
        ('M03', 'Cliente MICRO-STORE', 'Pedido sin cantidades', POST_PEDIDOS_MS, '— (no se envía)',
         'Mensaje "Indique la cantidad de al menos un producto"', 'OK',
         'test_pedido_sin_cantidades_no_llama_al_servidor · test_crear_pedido_valida_antes_de_llamar'),
        ('M04', 'Cliente MICRO-STORE', 'Producto inexistente', POST_PEDIDOS_MS, '404',
         'Mensaje de MICRO-STORE: "Product 999999 was not found."', 'OK (en vivo)',
         'Respuesta verificada contra el servidor del profesor · test_rechazo_muestra_detail'),
        ('M05', 'Cliente MICRO-STORE', 'Seguimiento de pedido real', 'GET /api/v1/orders/{código}/', '200',
         'Estado "Preparing", productos y total', 'OK (en vivo)', f'Pedido {CODIGO_MS} · test_seguimiento'),
        ('M06', 'Cliente MICRO-STORE', 'Código inexistente', 'GET /api/v1/orders/{código}/', '404',
         'Mensaje "Tracking code not found."', 'OK (en vivo)', 'test_seguimiento_no_encontrado'),
        ('M07', 'Cliente MICRO-STORE', 'Servidor del profesor apagado', 'cualquiera', '— (502/504)',
         'Mensaje con la IP configurada, sin caerse', 'OK', 'test_servidor_apagado · test_servidor_del_profesor_apagado'),
    ]
    hoja(libro, 'Pruebas v1', 'Integración entre sistemas. Los casos de cliente Tarjeta se probaron con un simulador de su API; '
                              'los de MICRO-STORE (M01–M07), contra el servidor del profesor.',
         ['ID', 'Rol', 'Caso', 'Endpoint', 'HTTP esperado', 'Resultado esperado', 'Estado real', 'Evidencia'],
         [6, 11, 30, 42, 12, 40, 16, 60], pruebas_v1)

    hoja(libro, 'Configuración red', 'Pasos para conectar ambos proyectos el día de la prueba.',
         ['Paso', 'Qué hacer', 'Dónde / comando'], [6, 60, 70], [
             (1, 'Conectarse a la misma red que el compañero.', 'Wi-Fi o red del laboratorio'),
             (2, 'Ver la IP propia para entregarla al compañero.', 'ipconfig (Windows) o pantalla "Integración Tarjeta" del panel'),
             (3, 'Permitir conexiones de otros equipos.', '.env → DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,<mi IP>'),
             (4, 'Levantar Django escuchando en la red (no solo localhost).', 'python manage.py runserver 0.0.0.0:8000'),
             (5, 'Permitir el puerto en el firewall de Windows.',
              'Permitir "Python" en redes privadas o abrir el puerto 8000 (en el laboratorio: regla '
              '"MusicPro Courier Django 8000", TCP 8000 desde 10.38.0.0/16)'),
             (6, 'Crear el usuario de servicio para el compañero y entregarle la clave en privado.', 'python manage.py crear_usuario_integracion tarjeta_beatpay'),
             (7, 'Configurar la URL y credenciales de Tarjeta que entrega el compañero.', '.env → TARJETA_API_URL=http://<IP compañero>:8000, TARJETA_API_USUARIO, TARJETA_API_CLAVE'),
             (8, 'Reiniciar Django y abrir "Integración Tarjeta": debe mostrar cuenta y saldo.', 'http://127.0.0.1:8000/integracion/tarjeta/'),
             (9, 'Probar los servicios publicados con EchoAPI / REST Client.', 'docs/pruebas_api.http'),
             (10, 'Configurar la URL del servidor del profesor (MICRO-STORE, sin credenciales).',
              f'.env → MICROSTORE_API_URL={URL_MICROSTORE}'),
             (11, 'Reiniciar Django y abrir "MICRO-STORE (profesor)": muestra los productos, crea pedidos y consulta su seguimiento.',
              'http://127.0.0.1:8000/integracion/microstore/'),
         ])

    hoja(libro, 'Uso de IA', 'Registro del uso de inteligencia artificial como apoyo al desarrollo.',
         ['N.º', 'Tarea', 'Herramienta', 'Recomendación obtenida', 'Decisión / cómo se verificó'], [5, 34, 16, 60, 60], [
             (1, 'Análisis de la pauta y del repositorio del compañero', HERRAMIENTA_IA,
              'Resumen de requisitos (v0, v1, React, Excel) y revisión de los servicios v1 publicados por BeatPay.',
              'Se definió el contrato: Courier consume cuenta, saldo y transferencias; publica cobros, pagos, seguimiento y tarifas.'),
             (2, 'Configuración de DRF + JWT', HERRAMIENTA_IA,
              'Usar simplejwt con access corto (15 min), refresh con rotación y lista negra, JSON por defecto y manejador de errores sin detalles técnicos.',
              'Aceptada. Verificado con pruebas de token expirado, refresh rotado y logout.'),
             (3, 'Seguridad del login de la API', HERRAMIENTA_IA,
              'Reutilizar el formulario de login web para heredar el bloqueo por intentos fallidos y la auditoría; responder 401 en credenciales malas; limitar intentos por IP.',
              'Aceptada. Prueba test_bloqueo_tras_intentos_fallidos.'),
             (4, 'Permisos entre sistemas', HERRAMIENTA_IA,
              'Separar usuarios de servicio (grupo sistemas_externos): solo usan /api/v1/, no /api/v0/ ni el panel web; eliminar solo administradores.',
              'Aceptada. Pruebas 403 en v0 y v1 y bloqueo del panel web.'),
             (5, 'Cliente requests hacia Tarjeta', HERRAMIENTA_IA,
              'Timeout, URL en .env, caché del token, reintento único ante 401 y mensajes claros ante caídas.',
              'Aceptada. Pruebas con sesión simulada y con un simulador HTTP de la API de BeatPay.'),
             (6, 'Frontend React', HERRAMIENTA_IA,
              'Renovar el token automáticamente y manejar 400/401/403/404/500 según la tabla de la pauta.',
              'Aceptada. Recorrido en navegador con capturas en docs/evidencias/.'),
             (7, 'Revisión del código del compañero', HERRAMIENTA_IA,
              'Detectó que su auditoría usa campos inexistentes (endpoint, metodo_http) en core.Auditoria, lo que provocaría error 500 en el login y en varios servicios v1.',
              'Informado al compañero para que lo corrija antes de la prueba.'),
             (8, 'Instalación en el PC del laboratorio', HERRAMIENTA_IA,
              'Revisar Python 3.12, Node y Git; crear el entorno virtual, el .env con SQLite y ambas IP, y una regla de '
              'firewall para el puerto 8000.',
              'Aceptada. Verificado: /api/v1/cobros-pendientes/ responde 401 por localhost y por la IP del equipo.'),
             (9, 'Análisis de la API MICRO-STORE del profesor', HERRAMIENTA_IA,
              'Identificar sus servicios (/api/v1/products/, /api/v1/orders/, /api/v1/orders/<código>/) con solicitudes '
              'GET/OPTIONS y pedidos vacíos que la API rechaza (400), sin crear datos, y contrastarlos con la guía de '
              'clases micro-store.',
              'Se confirmó que la API no usa JWT y que el código de seguimiento llega en tracking_code.'),
             (10, 'Cliente y pantalla MICRO-STORE', HERRAMIENTA_IA,
              'Cliente separado (api/clientes/microstore.py) con la URL en .env, timeout, validación previa de productos '
              'y cantidades y mensajes de error de la API ("detail"); pantalla solo para administradores con registro '
              'en la bitácora de auditoría.',
              f'Aceptada. 18 pruebas automáticas y pedido real {CODIGO_MS} creado y consultado en el servidor del profesor.'),
             (11, 'Revisión contra la pauta y la escala de apreciación', HERRAMIENTA_IA,
              'La API de MICRO-STORE es abierta (sin JWT), por lo que no reemplaza la integración con JWT Bearer que la '
              'pauta pide con el compañero.',
              'Se documentan ambas integraciones: BeatPay (con JWT) y MICRO-STORE (abierta).'),
         ])

    libro.save(SALIDA)
    print(f'Excel generado: {SALIDA}')


if __name__ == '__main__':
    main()
