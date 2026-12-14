export default function Alerta({ tipo = 'error', children, alCerrar }) {
  if (!children) return null
  return (
    <div className={`alerta alerta-${tipo}`} role="alert">
      <span>{children}</span>
      {alCerrar && <button className="cerrar" onClick={alCerrar} aria-label="Cerrar">×</button>}
    </div>
  )
}
