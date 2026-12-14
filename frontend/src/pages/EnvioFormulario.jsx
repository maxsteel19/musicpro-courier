import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api.js'
import Alerta from '../components/Alerta.jsx'
import { aInputFecha, desdeInputFecha } from '../formato.js'

const VACIO = {
  numero_envio: '', sucursal_origen: '', sucursal_destino: '', paquete: '', viaje: '',
  estado: 'pendiente', prioridad: 'media', progreso: 0, fecha_despacho: '',
  fecha_entrega_estimada: '', fecha_entrega_real: '', observaciones: '', costo: '',
}
const FECHAS = ['fecha_despacho', 'fecha_entrega_estimada', 'fecha_entrega_real']

// Una instancia nueva del formulario por cada envío (o para "nuevo"): al pasar
// de editar a crear desde el menú, el formulario parte limpio.
export default function EnvioFormulario() {
  const { id } = useParams()
  return <Formulario key={id || 'nuevo'} />
}

function Formulario() {
  const { id } = useParams()
  const esEdicion = Boolean(id)
  const navigate = useNavigate()
  const [form, setForm] = useState(VACIO)
  const [catalogos, setCatalogos] = useState(null)
  // Al editar, el formulario se muestra solo cuando llegan los datos del envío;
  // así lo que el usuario escriba no se pisa con la carga.
  const [envioCargado, setEnvioCargado] = useState(!id)
  const [errores, setErrores] = useState({})
  const [error, setError] = useState('')
  const [guardando, setGuardando] = useState(false)

  useEffect(() => {
    // "activo" evita usar respuestas de un efecto ya terminado (por ejemplo, la
    // doble ejecución de StrictMode), que pisarían lo que el usuario escribió.
    let activo = true
    api('/catalogos/')
      .then((datos) => { if (activo) setCatalogos(datos) })
      .catch((err) => { if (activo) setError(err.message) })
    if (esEdicion) {
      api(`/envios/${id}/`).then((envio) => {
        if (!activo) return
        const datos = { ...VACIO }
        Object.keys(VACIO).forEach((campo) => { datos[campo] = envio[campo] ?? '' })
        FECHAS.forEach((campo) => { datos[campo] = aInputFecha(envio[campo]) })
        setForm(datos)
        setEnvioCargado(true)
      }).catch((err) => { if (activo) setError(err.message) })
    }
    return () => { activo = false }
  }, [id, esEdicion])

  const cambiar = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  async function guardar(e) {
    e.preventDefault()
    setGuardando(true)
    setErrores({})
    setError('')
    const datos = { ...form, viaje: form.viaje || null, progreso: Number(form.progreso || 0) }
    FECHAS.forEach((campo) => { datos[campo] = desdeInputFecha(form[campo]) })
    if (form.costo === '' || form.costo === null) delete datos.costo
    else datos.costo = Number(form.costo)
    try {
      // Crear = POST. Editar el formulario completo = PUT.
      const envio = await api(esEdicion ? `/envios/${id}/` : '/envios/', { method: esEdicion ? 'PUT' : 'POST', datos })
      navigate(`/envios/${envio.id}`)
    } catch (err) {
      setErrores(err.campos || {}) // 400: muestra el error bajo cada campo
      setError(err.message)
    } finally {
      setGuardando(false)
    }
  }

  // Solo se ofrecen viajes programados o en curso; el viaje actual se agrega aparte al editar.
  const viajes = catalogos?.viajes || []

  function campo(nombre, etiqueta, control) {
    return (
      <label className={errores[nombre] ? 'con-error' : ''}>
        {etiqueta}
        {control}
        {errores[nombre] && <span className="error-campo">{[errores[nombre]].flat().join(' ')}</span>}
      </label>
    )
  }

  let textoBoton = esEdicion ? 'Guardar cambios' : 'Crear envío'
  if (guardando) textoBoton = 'Guardando…'

  const opciones = (lista, texto) => lista.map((o) => <option key={o.id} value={o.id}>{texto(o)}</option>)

  return (
    <section>
      <div className="encabezado">
        <h2>{esEdicion ? 'Editar envío' : 'Nuevo envío'}</h2>
        <Link className="btn btn-sec" to={esEdicion ? `/envios/${id}` : '/envios'}>Cancelar</Link>
      </div>
      <Alerta alCerrar={() => setError('')}>{error}</Alerta>
      {!catalogos || !envioCargado ? <p className="tenue">Cargando…</p> : (
        <form className="tarjeta formulario" onSubmit={guardar} noValidate>
          {campo('numero_envio', 'Número de envío *', <input name="numero_envio" value={form.numero_envio} onChange={cambiar} />)}
          {campo('paquete', 'Paquete *', <select name="paquete" value={form.paquete} onChange={cambiar}>
            <option value="">Seleccione…</option>{opciones(catalogos.paquetes, (p) => `${p.codigo} · ${p.descripcion}`)}</select>)}
          {campo('sucursal_origen', 'Sucursal de origen *', <select name="sucursal_origen" value={form.sucursal_origen} onChange={cambiar}>
            <option value="">Seleccione…</option>{opciones(catalogos.sucursales, (s) => `${s.nombre}${s.activa ? '' : ' (inactiva)'}`)}</select>)}
          {campo('sucursal_destino', 'Sucursal de destino *', <select name="sucursal_destino" value={form.sucursal_destino} onChange={cambiar}>
            <option value="">Seleccione…</option>{opciones(catalogos.sucursales, (s) => `${s.nombre}${s.activa ? '' : ' (inactiva)'}`)}</select>)}
          {campo('viaje', 'Viaje', <select name="viaje" value={form.viaje ?? ''} onChange={cambiar}>
            <option value="">Sin viaje asignado</option>
            {form.viaje && !viajes.some((v) => String(v.id) === String(form.viaje)) && <option value={form.viaje}>Viaje actual</option>}
            {opciones(viajes, (v) => `${v.codigo} · ${v.origen} → ${v.destino}`)}</select>)}
          {campo('estado', 'Estado', <select name="estado" value={form.estado} onChange={cambiar}>
            {catalogos.estados.map((e) => <option key={e.valor} value={e.valor}>{e.texto}</option>)}</select>)}
          {campo('prioridad', 'Prioridad', <select name="prioridad" value={form.prioridad} onChange={cambiar}>
            {catalogos.prioridades.map((p) => <option key={p.valor} value={p.valor}>{p.texto}</option>)}</select>)}
          {campo('progreso', 'Progreso (%)', <input type="number" min="0" max="100" name="progreso" value={form.progreso} onChange={cambiar} />)}
          {campo('fecha_despacho', 'Fecha de despacho', <input type="datetime-local" name="fecha_despacho" value={form.fecha_despacho} onChange={cambiar} />)}
          {campo('fecha_entrega_estimada', 'Entrega estimada', <input type="datetime-local" name="fecha_entrega_estimada" value={form.fecha_entrega_estimada} onChange={cambiar} />)}
          {campo('fecha_entrega_real', 'Entrega real', <input type="datetime-local" name="fecha_entrega_real" value={form.fecha_entrega_real} onChange={cambiar} />)}
          {campo('costo', 'Costo (CLP)', <input type="number" min="0" name="costo" value={form.costo} onChange={cambiar}
                                                 placeholder="Vacío = tarifa automática" />)}
          <div className="ancho-completo">
            {campo('observaciones', 'Observaciones', <textarea name="observaciones" rows="3" value={form.observaciones} onChange={cambiar} />)}
          </div>
          <div className="ancho-completo derecha">
            <button type="submit" className="btn" disabled={guardando}>{textoBoton}</button>
          </div>
        </form>
      )}
    </section>
  )
}
