/**
 * Cliente de la API interna /api/v0/ de Music Pro Courier.
 *
 * - Guarda los tokens JWT en sessionStorage (se borran al cerrar la pestaña).
 * - Envía "Authorization: Bearer <access>" en cada solicitud protegida.
 * - Si el access token venció (401), pide uno nuevo con el refresh token y
 *   repite la solicitud UNA vez. Si tampoco se puede, avisa "sesión expirada".
 * - Convierte cada error HTTP en un ApiError con un mensaje para el usuario.
 */
const API_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api/v0').replace(/\/$/, '')

const CLAVE_SESION = 'musicpro_sesion'

const FORMATO_JWT = /^[\w-]+\.[\w-]+\.[\w-]+$/
const ROLES = ['administrador', 'operador', 'sistema_externo']
const texto = (valor) => (typeof valor === 'string' ? valor.slice(0, 150) : '')

/**
 * Deja solo los campos esperados de la sesión y comprueba su formato.
 * Así nunca se guarda (ni se vuelve a leer) en sessionStorage un dato
 * arbitrario: si algo no calza, la sesión se descarta.
 */
function sesionValida(datos) {
  if (!datos || typeof datos !== 'object') return null
  const { access, refresh, usuario } = datos
  if (!FORMATO_JWT.test(access ?? '') || !FORMATO_JWT.test(refresh ?? '')) return null
  if (!usuario || !Number.isInteger(usuario.id) || !ROLES.includes(usuario.rol)) return null
  return {
    access,
    refresh,
    usuario: { id: usuario.id, username: texto(usuario.username), nombre: texto(usuario.nombre), rol: usuario.rol },
  }
}

export function leerSesion() {
  try {
    return sesionValida(JSON.parse(sessionStorage.getItem(CLAVE_SESION)))
  } catch {
    return null
  }
}

function guardarSesion(sesion) {
  const limpia = sesionValida(sesion)
  if (limpia) sessionStorage.setItem(CLAVE_SESION, JSON.stringify(limpia))
  else sessionStorage.removeItem(CLAVE_SESION)
}

export class ApiError extends Error {
  constructor(estado, mensaje, campos = {}, codigo = '') {
    super(mensaje)
    this.estado = estado
    this.campos = campos // errores por campo (400)
    this.codigo = codigo
  }
}

// Mensajes según la tabla de errores de la evaluación.
function mensajePorEstado(estado, datos) {
  switch (estado) {
    case 400: return 'Revise los datos ingresados: hay campos con errores.'
    case 401: return datos?.detail || 'Su sesión expiró. Inicie sesión nuevamente.'
    case 403: return 'Acceso denegado: su usuario no tiene permiso para esta operación.'
    case 404: return 'El envío solicitado no existe.'
    case 409: return datos?.detail || 'La operación no se puede realizar en el estado actual.'
    case 429: return 'Demasiados intentos. Espere un momento e intente de nuevo.'
    default: return 'Ocurrió un error en el servidor. Intente nuevamente más tarde.'
  }
}

async function leerJson(respuesta) {
  if (respuesta.status === 204) return null
  try {
    return await respuesta.json()
  } catch {
    return null
  }
}

async function enviar(ruta, opciones, token) {
  const cabeceras = { Accept: 'application/json', ...(opciones.body ? { 'Content-Type': 'application/json' } : {}) }
  if (token) cabeceras.Authorization = `Bearer ${token}`
  try {
    return await fetch(`${API_URL}${ruta}`, { ...opciones, headers: cabeceras })
  } catch {
    throw new ApiError(0, 'No se pudo conectar con el servidor de Music Pro Courier.')
  }
}

async function renovarToken() {
  const sesion = leerSesion()
  if (!sesion?.refresh) return false
  const respuesta = await enviar('/auth/refresh/', { method: 'POST', body: JSON.stringify({ refresh: sesion.refresh }) })
  if (!respuesta.ok) return false
  const datos = await respuesta.json()
  guardarSesion({ ...sesion, access: datos.access, refresh: datos.refresh || sesion.refresh })
  return true
}

/** Solicitud autenticada a /api/v0/. Devuelve el JSON o lanza ApiError. */
export async function api(ruta, { method = 'GET', datos } = {}) {
  const opciones = { method, body: datos !== undefined ? JSON.stringify(datos) : undefined }
  let respuesta = await enviar(ruta, opciones, leerSesion()?.access)

  if (respuesta.status === 401 && (await renovarToken())) {
    respuesta = await enviar(ruta, opciones, leerSesion()?.access)
  }

  const cuerpo = await leerJson(respuesta)
  if (respuesta.ok) return cuerpo

  if (respuesta.status === 401) {
    guardarSesion(null)
    window.dispatchEvent(new Event('sesion-expirada'))
  }
  const campos = respuesta.status === 400 && cuerpo && !cuerpo.detail ? cuerpo : {}
  throw new ApiError(respuesta.status, mensajePorEstado(respuesta.status, cuerpo), campos, cuerpo?.codigo)
}

export async function iniciarSesion(username, password) {
  const respuesta = await enviar('/auth/login/', { method: 'POST', body: JSON.stringify({ username, password }) })
  const cuerpo = await leerJson(respuesta)
  if (!respuesta.ok) {
    const mensaje = respuesta.status === 401
      ? (cuerpo?.detail || 'Usuario o contraseña incorrectos.')
      : mensajePorEstado(respuesta.status, cuerpo)
    throw new ApiError(respuesta.status, mensaje, cuerpo?.errores || {}, cuerpo?.codigo)
  }
  guardarSesion(cuerpo)
  const sesion = leerSesion()
  if (!sesion) throw new ApiError(500, 'El servidor entregó una sesión con un formato inesperado.')
  return sesion
}

export async function cerrarSesion() {
  const sesion = leerSesion()
  if (sesion?.refresh) {
    try {
      await api('/auth/logout/', { method: 'POST', datos: { refresh: sesion.refresh } })
    } catch {
      // Aunque falle en el servidor, la sesión local se cierra igual.
    }
  }
  guardarSesion(null)
}
