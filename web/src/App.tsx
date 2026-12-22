import { useEffect, useState } from 'react'

type ApiState = 'checking' | 'connected' | 'unavailable'

export function App() {
  const [api, setApi] = useState<ApiState>('checking')

  useEffect(() => {
    fetch('/api/health')
      .then((response) => setApi(response.ok ? 'connected' : 'unavailable'))
      .catch(() => setApi('unavailable'))
  }, [])

  return (
    <main>
      <h1>Padel Form Analysis</h1>
      <p>API: {api}</p>
    </main>
  )
}
