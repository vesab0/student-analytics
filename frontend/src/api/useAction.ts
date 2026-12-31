import { useState } from 'react'

export function useAction(onSettled: () => void) {
  const [error, setError] = useState('')
  const run = (action: Promise<unknown>) =>
    void action.then(() => setError(''), (e: Error) => setError(e.message)).finally(onSettled)
  return { error, run }
}
