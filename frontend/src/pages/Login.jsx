import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../AuthContext.jsx'
import Alerta from '../components/Alerta.jsx'

export default function Login() {
  const { usuario, entrar, aviso, setAviso } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState(false)
  const navigate = useNavigate()

  if (usuario) return <Navigate to="/envios" replace />

  async function alEnviar(e) {
    e.preventDefault()
    setError('')
    setEnviando(true)
    try {
      await entrar(username.trim(), password)
      navigate('/envios')
    } catch (err) {
      setError(err.message) // 401: credenciales incorrectas o cuenta bloqueada
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="login">
      <form className="tarjeta login-caja" onSubmit={alEnviar}>
        <h1>🎸 Music Pro <strong>Courier</strong></h1>
        <p className="tenue">Inicie sesión para gestionar los envíos.</p>
        <Alerta tipo="aviso" alCerrar={() => setAviso('')}>{aviso}</Alerta>
        <Alerta>{error}</Alerta>
        <label><span>Usuario</span>
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required />
        </label>
        <label><span>Contraseña</span>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                 autoComplete="current-password" required />
        </label>
        <button type="submit" className="btn" disabled={enviando}>{enviando ? 'Ingresando…' : 'Ingresar'}</button>
      </form>
    </div>
  )
}
