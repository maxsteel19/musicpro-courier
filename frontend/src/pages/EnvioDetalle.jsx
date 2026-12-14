import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../AuthContext.jsx'
import Alerta from '../components/Alerta.jsx'
import { clp, fecha } from '../formato.js'

export default function EnvioDetalle() {
  const { id } = useParams()
  const { usuario } = useAuth()
  const navigate = useNavigate()
  const [envio, setEnvio] = useState(null)
  const [error, setError] = useState('')
  const [exito, setExito] = useState('')

  useEffect(() => {
    let activo = true // ignora la respuesta si el usuario ya salió de esta pantalla
    api(`/envios/${id}/`)
      .then((datos) => { if (activo) setEnvio(datos) })
      .catch((err) => { if (activo) setError(err.message) }) // 404 si no existe
    return () => { activo = false }
  }, [id])

  // PATCH: actualiza solo el estado, sin enviar el resto de los campos.
  async function cambiarEstado(nuevo) {
    setError('')
    try {
      setEnvio(await api(`/envios/${id}/`, { method: 'PATCH', datos: { estado: nuevo } }))
      setExito('Estado actualizado.')
    } catch (err) {
      setError(err.campos?.estado?.[0] || err.message)
    }
  }

  async function eliminar() {
    if (!window.confirm(`¿Eliminar el envío ${envio.numero_envio}?`)) return
    try {
      await api(`/envios/${id}/`, { method: 'DELETE' })
      navigate('/envios', { state: { mensaje: `Envío ${envio.numero_envio} eliminado.` } })
    } catch (err) {
      setError(err.message)
    }
  }

  if (!envio) {
    return <section><Alerta>{error}</Alerta>{!error && <p className="tenue">Cargando…</p>}
      <Link to="/envios">← Volver a envíos</Link></section>
  }

  const fila = (etiqueta, valor) => <div className="fila"><span className="tenue">{etiqueta}</span><span>{valor || '—'}</span></div>

  return (
    <section>
      <div className="encabezado">
        <h2>Envío {envio.numero_envio} <span className={`badge estado-${envio.estado}`}>{envio.estado_display}</span></h2>
        <div className="acciones">
          <Link className="btn btn-sec" to="/envios">Volver</Link>
          <Link className="btn" to={`/envios/${id}/editar`}>Editar</Link>
          {usuario?.rol === 'administrador' && <button type="button" className="btn btn-peligro" onClick={eliminar}>Eliminar</button>}
        </div>
      </div>
      <Alerta tipo="exito" alCerrar={() => setExito('')}>{exito}</Alerta>
      <Alerta alCerrar={() => setError('')}>{error}</Alerta>

      <div className="grilla">
        <div className="tarjeta">
          <h3>Datos del envío</h3>
          {fila('Paquete', `${envio.paquete_codigo} · ${envio.paquete_descripcion}`)}
          {fila('Origen', envio.sucursal_origen_nombre)}
          {fila('Destino', envio.sucursal_destino_nombre)}
          {fila('Viaje', envio.viaje_codigo)}
          {fila('Prioridad', envio.prioridad_display)}
          {fila('Costo', clp(envio.costo))}
          {fila('Pago (Tarjeta)', envio.pagado ? '✅ Pagado' : 'Pendiente')}
          {fila('Creado por', envio.creado_por)}
        </div>
        <div className="tarjeta">
          <h3>Seguimiento</h3>
          <div className="progreso"><div style={{ width: `${envio.progreso}%` }} /></div>
          <p className="tenue">{envio.progreso}% completado</p>
          {fila('Despacho', fecha(envio.fecha_despacho))}
          {fila('Entrega estimada', fecha(envio.fecha_entrega_estimada))}
          {fila('Entrega real', fecha(envio.fecha_entrega_real))}
          {fila('Observaciones', envio.observaciones)}
          <div className="acciones">
            {envio.estado === 'pendiente' && <button type="button" className="btn btn-sec" onClick={() => cambiarEstado('en_ruta')}>Marcar en ruta</button>}
            {envio.estado !== 'entregado' && envio.estado !== 'cancelado' &&
              <button type="button" className="btn" onClick={() => cambiarEstado('entregado')}>Marcar entregado</button>}
          </div>
        </div>
      </div>
    </section>
  )
}
