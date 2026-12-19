import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { AuthProvider } from './auth/AuthContext'
import './index.css'

const root = createRoot(document.getElementById('root')!)

if (import.meta.env.MODE === 'demo') {
  const { default: DemoApp } = await import('./demo/DemoApp')
  root.render(
    <StrictMode>
      <BrowserRouter>
        <DemoApp />
      </BrowserRouter>
    </StrictMode>,
  )
} else {
  root.render(
    <StrictMode>
      <BrowserRouter>
        <AuthProvider>
          <App />
        </AuthProvider>
      </BrowserRouter>
    </StrictMode>,
  )
}
