import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { api } from '../api.js'
import { useAuth } from '../AuthContext.jsx'
import Alerta from '../components/Alerta.jsx'
import { clp } from '../formato.js'

export default function Envios() {
  const { usuario } = useAuth()
  const location = useLocation()
  const [datos, setDatos] = useState({ count: 0, results: [], next: null, previous: null })
  const [pagina, setPagina] = useState(1)
  const [q, setQ] = useState('')
  const [estado, setEstado] = useState('')
  const [filtro, setFiltro] = useState({ q: '', estado: '' })
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState('')
  const [exito, setExito] = useState(location.state?.mensaje || '')
  const esAdmin = usuario?.rol === 'administrador'

  async function cargar() {
    setCargando(true)
    setError('')
    const parametros = new URLSearchParams({ page: pagina })
    if (filtro.q) parametros.set('q', filtro.q)
    if (filtro.estado) parametros.set('estado', filtro.estado)
    try {
      setDatos(await api(`/envios/?${parametros}`))
    } catch (err) {
      setError(err.message)
    } finally {
      setCargando(false)
    }
  }

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { void cargar() }, [pagina, filtro])

  function buscar(e) {
    e.preventDefault()
    setPagina(1)
    setFiltro({ q, estado })
  }

  async function eliminar(envio) {
    if (!window.confirm(`¿Eliminar el envío ${envio.numero_envio}? Esta acción no se puede deshacer.`)) return
    setError('')
    try {
      await api(`/envios/${envio.id}/`, { method: 'DELETE' })
      setExito(`Envío ${envio.numero_envio} eliminado.`)
      await cargar()
    } catch (err) {
      setError(err.message) // 403 si no es administrador, 409 si ya fue pagado
    }
  }

  return (
    <section>
      <div className="encabezado">
        <h2>Envíos <small className="tenue">({datos.count})</small></h2>
        <Link className="btn" to="/envios/nuevo">+ Nuevo envío</Link>
      </div>
      <Alerta tipo="exito" alCerrar={() => setExito('')}>{exito}</Alerta>
      <Alerta alCerrar={() => setError('')}>{error}</Alerta>

      <form className="filtros tarjeta" onSubmit={buscar}>
        <input placeholder="Buscar por número, paquete o destino" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={estado} onChange={(e) => setEstado(e.target.value)}>
          <option value="">Todos los estados</option>
          <option value="pendiente">Pendiente</option>
          <option value="en_ruta">En ruta</option>
          <option value="entregado">Entregado</option>
          <option value="cancelado">Cancelado</option>
        </select>
        <button type="submit" className="btn btn-sec">Filtrar</button>
      </form>

      <div className="tarjeta tabla-contenedor">
        <table>
          <thead>
            <tr><th>N.º envío</th><th>Paquete</th><th>Origen → Destino</th><th>Estado</th><th>Prioridad</th>
              <th className="der">Costo</th><th>Pago</th><th></th></tr>
          </thead>
          <tbody>
            {cargando && <tr><td colSpan="8" className="centro tenue">Cargando…</td></tr>}
            {!cargando && datos.results.length === 0 && <tr><td colSpan="8" className="centro tenue">No hay envíos.</td></tr>}
            {!cargando && datos.results.map((envio) => (
              <tr key={envio.id}>
                <td className="nw"><Link to={`/envios/${envio.id}`}>{envio.numero_envio}</Link></td>
                <td>{envio.paquete_descripcion}</td>
                <td>{envio.sucursal_origen_nombre} → {envio.sucursal_destino_nombre}</td>
                <td className="nw"><span className={`badge estado-${envio.estado}`}>{envio.estado_display}</span></td>
                <td>{envio.prioridad_display}</td>
                <td className="der nw">{clp(envio.costo)}</td>
                <td>{envio.pagado ? '✅ Pagado' : '—'}</td>
                <td className="nw"><div className="acciones">
                  <Link to={`/envios/${envio.id}/editar`}>Editar</Link>
                  {esAdmin && <button type="button" className="enlace peligro" onClick={() => eliminar(envio)}>Eliminar</button>}
                </div></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="paginacion">
        <button type="button" className="btn btn-sec" disabled={!datos.previous} onClick={() => setPagina(pagina - 1)}>← Anterior</button>
        <span>Página {pagina} de {Math.max(1, Math.ceil(datos.count / 10))}</span>
        <button type="button" className="btn btn-sec" disabled={!datos.next} onClick={() => setPagina(pagina + 1)}>Siguiente →</button>
      </div>
    </section>
  )
}
