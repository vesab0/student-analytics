import { useState } from 'react'
import type { Report } from '../api/types'
import { pct, plural } from '../format'

export default function TypesChart({ profiles, answered }: { profiles: NonNullable<Report['profiles']>; answered: number }) {
  const [active, setActive] = useState<string>()
  // The colour follows the profile's place in the report, so a type looks the same in every class.
  const types = profiles
    .map((p, i) => ({ ...p, color: `var(--series-${i + 1})` }))
    .sort((a, b) => b.share - a.share)
  const here = types.filter((p) => Math.round(p.share) > 0)
  const picked = types.find((p) => p.name === active)
  const gap = here.length > 1 ? 0.7 : 0
  return (
    <div className="types">
      <div className="donut" onPointerLeave={() => setActive(undefined)}>
        <svg viewBox="0 0 100 100" aria-hidden="true">
          {here.map((p, i) => {
            const start = here.slice(0, i).reduce((sum, q) => sum + q.share, 0)
            return (
              <circle key={p.name} cx="50" cy="50" r="40" pathLength="100" stroke={p.color}
                strokeDasharray={`${p.share - gap} ${100 - p.share + gap}`} strokeDashoffset={-start - gap / 2}
                className={picked && picked !== p ? 'dim' : undefined} onPointerEnter={() => setActive(p.name)} />
            )
          })}
        </svg>
        <div aria-live="polite">
          <b>{picked ? pct(picked.share) : answered}</b>
          <span>{picked ? picked.name : `${answered === 1 ? 'student' : 'students'} answered`}</span>
        </div>
      </div>
      <ul aria-label={`Types among ${plural(answered, 'student', 'students')}`}>{types.map((p) => (
        <li key={p.name} className={picked && picked !== p ? 'dim' : undefined} onPointerEnter={() => setActive(p.name)} onPointerLeave={() => setActive(undefined)}>
          <i aria-hidden="true" style={{ background: p.color }} />
          <b>{pct(p.share)}</b>
          <div>
            <strong>{p.name}</strong>
            <div className="muted small">{p.text}</div>
          </div>
        </li>
      ))}</ul>
    </div>
  )
}
