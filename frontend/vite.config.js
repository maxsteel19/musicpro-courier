import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// La app corre en http://localhost:5173 y llama directo al backend Django
// (VITE_API_URL). Django permite ese origen con django-cors-headers.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173 },
})
