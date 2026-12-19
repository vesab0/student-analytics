import { useCallback, useEffect, useState } from 'react'

export function useApi<T>(load: () => Promise<T>, key: string, pollMs?: number) {
  const [state, setState] = useState<{ key: string; data?: T; error?: string }>({ key })
  const [version, setVersion] = useState(0)
  const reload = useCallback(() => setVersion((v) => v + 1), [])

  useEffect(() => {
    let current = true
    const run = () =>
      load().then(
        (data) => current && setState({ key, data }),
        (e: Error) => current && setState({ key, error: e.message }),
      )
    run()
    const timer = pollMs ? setInterval(run, pollMs) : undefined
    return () => {
      current = false
      clearInterval(timer)
    }
  }, [key, pollMs, version])

  const fresh = state.key === key
  return { data: fresh ? state.data : undefined, error: fresh ? state.error : undefined, reload }
}
