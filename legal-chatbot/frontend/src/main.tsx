import '@fontsource-variable/anek-devanagari'
import '@fontsource-variable/anek-kannada'
import '@fontsource-variable/anek-latin'
import '@fontsource/literata/400.css'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.tsx'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
