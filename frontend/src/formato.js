export const clp = (valor) => '$' + Number(valor || 0).toLocaleString('es-CL')

export const fecha = (iso) => (iso ? new Date(iso).toLocaleString('es-CL', { dateStyle: 'short', timeStyle: 'short' }) : '—')

// Convierte un ISO de Django a lo que usa <input type="datetime-local"> (hora local).
export function aInputFecha(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

// Y de vuelta: hora local → ISO con zona horaria para Django.
export const desdeInputFecha = (valor) => (valor ? new Date(valor).toISOString() : null)
