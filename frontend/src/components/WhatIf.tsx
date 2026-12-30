import { useEffect, useState } from 'react'
import { whatIf } from '../api/checkins'
import type { FocusKey, Report } from '../api/types'
import { FOCUS, META } from '../demo/pisa'
import { Card } from './ui'
import { useReadOnly } from '../auth/ViewContext'

export interface Goal { question: string; goal: number }

export default function WhatIf({ id, report, received, onGoal }: { id: number; report: Report; received: number; onGoal: (goal: Goal) => void }) {
  const readOnly = useReadOnly()
  const [chosen, setChosen] = useState<Partial<Record<FocusKey, number>>>({})
  const [result, setResult] = useState<{ now: number; then: number }>()
  const key = JSON.stringify(chosen)
  useEffect(() => {
    let current = true
    whatIf(id, JSON.parse(key)).then((r) => current && setResult(r), () => current && setResult(undefined))
    return () => { current = false }
  }, [id, key, received])

  const items = (Object.keys(FOCUS) as FocusKey[]).flatMap((focus) => {
    const r = report.results.find((x) => x.code === FOCUS[focus].main)
    return r && r.verdict !== 'few' ? [{ focus, r, down: META[r.code].bad === 'high' }] : []
  })
  if (!report.risk || !items.length) return null
  // How much of the way to the world average each habit that is behind it has gone.
  const gaps = items.flatMap(({ focus, r, down }) => {
    const now = Math.round(r.share)
    const world = Math.round(r.world)
    return (down ? now > world : now < world) ? [Math.min(1, (now - Math.round(chosen[focus] ?? now)) / (now - world))] : []
  })
  const gap = gaps.length ? Math.round((100 * gaps.reduce((a, b) => a + b, 0)) / gaps.length) : 0
  const before = result && Math.round(100 - result.now)
  const after = result && Math.round(100 - result.then)
  const students = result ? Math.round(((result.now - result.then) * received) / 100) : 0
  const changed = Object.entries(chosen).some(([focus, v]) => items.some((i) => i.focus === focus && v !== Math.round(i.r.share)))
  const times = before && after && students >= 1 ? Math.round((10 * after) / before) / 10 : 1
  return (
    <Card title="What if something changed?" source={Object.keys(chosen).length > 0 && <button onClick={() => setChosen({})}>Start over</button>}>
      <p className="muted">Drag a slider. <span className="world-key" /> marks the world average.</p>
      <div>
        {items.map(({ focus, r, down }) => {
          const now = Math.round(r.share)
          const value = Math.round(chosen[focus] ?? now)
          const world = Math.round(r.world)
          const set = (v: number) => setChosen({ ...chosen, [focus]: v })
          const behind = down ? now > world : now < world
          return (
            <div key={focus} className="what-if">
              <strong>{focus === 'phones' ? 'Phones off in class' : FOCUS[focus].title}</strong>
              <div>
                <div className="slider">
                  <input type="range" aria-label={`${r.measure}, target`} min={0} max={100} value={value} onChange={(e) => set((down ? Math.min : Math.max)(now, Number(e.target.value)))} />
                  <i aria-hidden="true" title="World average" style={{ left: `calc(8px + (100% - 16px) * ${world / 100})` }} />
                </div>
                <div><strong>{value === now ? `${now}%` : `${now}% → ${value}%`}</strong></div>
              </div>
              <div className="row">
                <button disabled={!behind} onClick={() => set(world)}>World average</button>
                {!readOnly && <button disabled={value === now} onClick={() => onGoal({ question: r.code, goal: value })}>Make it a goal</button>}
              </div>
            </div>
          )
        })}
      </div>
      {result && before !== undefined && after !== undefined && (
        <div className="outcome" aria-live="polite">
          <div className="row"><strong className="headline">Students likely on track</strong>{times > 1 && <span className="boost">{times}× more</span>}</div>
          <Meter label="Now" value={before} muted />
          {changed && <Meter label="With changes" value={after} />}
          {changed && gaps.length > 0 && <Meter label="World average reached" value={gap} />}
        </div>
      )}
      <details>
        <summary>How is this worked out?</summary>
        <p className="muted small">
          On track means at or above the basic level, estimated from PISA maths results. Your class is compared with PISA students who answered like the new numbers. It does not prove that changing a habit would change results.
        </p>
      </details>
    </Card>
  )
}

function Meter({ label, value, muted }: { label: string; value: number; muted?: boolean }) {
  return (
    <div className={muted ? 'meter before' : 'meter'}>
      <span>{label}</span>
      <div aria-hidden="true"><i style={{ width: `${value}%` }} /></div>
      <b>{value}%</b>
    </div>
  )
}
