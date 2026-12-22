import '@fontsource-variable/mona-sans/wdth.css'
import './styles/theme.css'
import './styles/base.css'
import './styles/controls.css'
import './styles/player.css'
import './styles/pages.css'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, createMemoryRouter } from 'react-router'
import { RouterProvider } from 'react-router/dom'
import { IS_PREVIEW } from './api'
import { routes } from './App'
import { ApiError } from './core/api'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // Asking again does not help when something does not exist
      retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status === 404),
    },
  },
})
// The preview is a single page inside a frame, where addresses can't change
const router = IS_PREVIEW ? createMemoryRouter(routes) : createBrowserRouter(routes)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
