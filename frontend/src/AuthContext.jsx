/**
 * Estado de la sesión compartido por toda la app.
 * Escucha el evento "sesion-expirada" que emite api.js cuando el token
 * ya no se puede renovar, y lleva al usuario al login con un aviso.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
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

  const entrar = useCallback(async (username, password) => {
    await iniciarSesion(username, password)
    setAviso('')
    setUsuario(leerSesion()?.usuario || null)
  }, [])

  const salir = useCallback(async () => {
    await cerrarSesion()
    setUsuario(null)
    navigate('/login')
  }, [navigate])

  // useMemo: el valor del contexto solo cambia cuando cambia la sesión,
  // así los componentes no se vuelven a dibujar en cada render.
  const valor = useMemo(() => ({ usuario, entrar, salir, aviso, setAviso }), [usuario, entrar, salir, aviso])

  return (
    <AuthContext.Provider value={valor}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
