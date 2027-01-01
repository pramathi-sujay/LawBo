import '@fontsource/literata/400.css'
import '@fontsource/literata/600.css'
import '@fontsource/mukta/400.css'
import '@fontsource/mukta/600.css'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.tsx'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
