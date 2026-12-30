import { DEMO } from './mode'
import { useApi } from './useApi'

async function shareOrigin() {
  if (DEMO) return location.origin
  try {
    const { tunnels } = (await (await fetch('/tunnel')).json()) as { tunnels?: { public_url: string }[] }
    return tunnels?.find((t) => t.public_url.startsWith('https://'))?.public_url ?? location.origin
  } catch {
    return location.origin
  }
}

export function useShareOrigin() {
  return useApi(shareOrigin, 'share-origin').data ?? location.origin
}
