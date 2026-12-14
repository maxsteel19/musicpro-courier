import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../AuthContext.jsx'

export default function Layout() {
  const { usuario, salir } = useAuth()
  return (
    <div className="app">
      <header className="barra">
        <span className="marca">🎸 Music Pro <strong>Courier</strong></span>
        <nav>
          <NavLink to="/envios" end>Envíos</NavLink>
          <NavLink to="/envios/nuevo">Nuevo envío</NavLink>
        </nav>
        <div className="usuario">
          <span>{usuario?.nombre} <small className="rol">{usuario?.rol}</small></span>
          <button type="button" className="btn btn-sec" onClick={salir}>Cerrar sesión</button>
        </div>
      </header>
      <main className="contenido">
        <Outlet />
      </main>
    </div>
  )
}
