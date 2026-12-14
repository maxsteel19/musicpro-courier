/**
 * Estado de la sesión compartido por toda la app.
 * Escucha el evento "sesion-expirada" que emite api.js cuando el token
 * ya no se puede renovar, y lleva al usuario al login con un aviso.
 */
import { createContext, useContext, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { cerrarSesion, iniciarSesion, leerSesion } from './api.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [usuario, setUsuario] = useState(() => leerSesion()?.usuario || null)
  const [aviso, setAviso] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    const alExpirar = () => {
      setUsuario(null)
      setAviso('Su sesión expiró. Inicie sesión nuevamente.')
      navigate('/login')
    }
    window.addEventListener('sesion-expirada', alExpirar)
    return () => window.removeEventListener('sesion-expirada', alExpirar)
  }, [navigate])

  async function entrar(username, password) {
    const datos = await iniciarSesion(username, password)
    setAviso('')
    setUsuario(datos.usuario)
  }

  async function salir() {
    await cerrarSesion()
    setUsuario(null)
    navigate('/login')
  }

  return (
    <AuthContext.Provider value={{ usuario, entrar, salir, aviso, setAviso }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
