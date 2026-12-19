import { useEffect, useState } from 'react'
import { whatIf } from '../api/checkins'
import type { FocusKey, Report } from '../api/types'
import { FOCUS, META } from '../demo/pisa'
import { pct } from '../format'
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
  const students = result && Math.round(((result.now - result.then) * received) / 100)
  return (
    <Card title="What if something changed?" source={Object.keys(chosen).length > 0 && <button onClick={() => setChosen({})}>Start over</button>}>
      <p className="muted">Move a slider to compare where to start{!readOnly && ', then turn one into a goal'}.</p>
      <div>
        {items.map(({ focus, r, down }) => {
          const now = Math.round(r.share)
          const value = Math.round(chosen[focus] ?? now)
          const world = Math.round(r.world)
          const set = (v: number) => setChosen({ ...chosen, [focus]: v })
          const behind = down ? now > world : now < world
          return (
            <div key={focus} className="what-if">
              <div><strong>{FOCUS[focus].title}</strong><div className="muted small">{r.measure}</div></div>
              <div>
                <input type="range" aria-label={`${r.measure}, target`} min={down ? 0 : now} max={down ? now : 100} value={value} onChange={(e) => set(Number(e.target.value))} />
                <div className="small"><strong>{value}%</strong> <span className="muted">Now {now}%, world {world}%</span></div>
              </div>
              <div className="row">
                <button disabled={!behind} onClick={() => set(world)}>World average</button>
                {!readOnly && <button disabled={value === now} onClick={() => onGoal({ question: r.code, goal: value })}>Make it a goal</button>}
              </div>
            </div>
          )
        })}
      </div>
      {result && (
        <div aria-live="polite">
          <p className="headline">{pct(result.now)}{Math.round(result.then) !== Math.round(result.now) && ` → ${pct(result.then)}`} likely below the basic maths level</p>
          {Object.keys(chosen).length > 0 && (
            <p>{students ? `About ${students} fewer ${students === 1 ? 'student' : 'students'} out of ${received}.` : 'That is less than one student in this class.'} Fewer absences or distractions can be a good goal even when this number hardly moves.</p>
          )}
        </div>
      )}
      <p className="muted small">
        This compares your class with PISA students who answered like the new numbers. It does not prove that changing one thing would change maths results.
      </p>
    </Card>
  )
}
