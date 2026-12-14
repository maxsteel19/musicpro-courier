import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './AuthContext.jsx'
import Layout from './components/Layout.jsx'
import Login from './pages/Login.jsx'
import Envios from './pages/Envios.jsx'
import EnvioDetalle from './pages/EnvioDetalle.jsx'
import EnvioFormulario from './pages/EnvioFormulario.jsx'

function Protegida({ children }) {
  const { usuario } = useAuth()
  return usuario ? children : <Navigate to="/login" replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Protegida><Layout /></Protegida>}>
        <Route path="/" element={<Navigate to="/envios" replace />} />
        <Route path="/envios" element={<Envios />} />
        <Route path="/envios/nuevo" element={<EnvioFormulario />} />
        <Route path="/envios/:id" element={<EnvioDetalle />} />
        <Route path="/envios/:id/editar" element={<EnvioFormulario />} />
      </Route>
      <Route path="*" element={<Navigate to="/envios" replace />} />
    </Routes>
  )
}
