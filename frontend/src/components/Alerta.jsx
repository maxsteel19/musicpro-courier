export default function Alerta({ tipo = 'error', children, alCerrar }) {
  if (!children) return null
  return (
    <div className={`alerta alerta-${tipo}`} role="alert">
      <span>{children}</span>
      {alCerrar && <button type="button" className="cerrar" onClick={alCerrar} aria-label="Cerrar">×</button>}
    </div>
  )
}
