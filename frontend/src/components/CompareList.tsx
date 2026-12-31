import type { QuestionResult } from '../api/types'
import { pct } from '../format'
import { Tag } from './ui'

export default function CompareList({ results, previousTitle }: { results: QuestionResult[]; previousTitle: string | null }) {
  return (
    <>
      <div className="legend">
        <span><i className="bar" />Your class</span>
        <span><i className="world" />World average</span>
        <span><i className="range" />Margin of error</span>
      </div>
      <ul className="compare">
        {results.map((r) => (
          <li key={r.code}>
            <div>
              <strong>{r.measure}</strong>
              <div className="muted small">
                Kosovo {pct(r.kosovo)}{r.previous !== null && `, ${previousTitle} ${pct(r.previous)}`}
              </div>
            </div>
            {r.verdict === 'few' ? <p className="muted small">Shown after 5 students answer this question</p> : (
              <div>
                <div className="track" role="img" aria-label={`Class ${pct(r.share)}, world ${pct(r.world)}`}
                  title={`Class ${pct(r.share)} (likely between ${pct(r.low)} and ${pct(r.high)}), world ${pct(r.world)}`}>
                  <span className="bar" style={{ width: `${r.share}%` }} />
                  <span className="range" style={{ left: `${r.low}%`, width: `${r.high - r.low}%` }} />
                  <span className="world" style={{ left: `${r.world}%` }} />
                </div>
                <div className="small"><strong>Class {pct(r.share)}</strong> <span className="muted">World {pct(r.world)}</span></div>
              </div>
            )}
            <Tag kind={r.verdict} />
            {r.verdict !== 'few' && (
              <details>
                <summary>All answers</summary>
                <div className="scroll"><table>
                  <thead><tr><th>Answer</th><th className="num">Students</th><th className="num">Class</th><th className="num">World</th></tr></thead>
                  <tbody>{r.options.map((o) => (
                    <tr key={o.label}><td>{o.label}</td><td className="num">{o.count}</td><td className="num">{pct((100 * o.count) / r.answered)}</td><td className="num">{pct(o.world)}</td></tr>
                  ))}</tbody>
                </table></div>
              </details>
            )}
          </li>
        ))}
      </ul>
    </>
  )
}
