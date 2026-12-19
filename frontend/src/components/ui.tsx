import { useState, type ReactNode } from 'react'

const SOURCES = { pisa: 'Real PISA 2025 data', replay: 'Replay of real PISA answers', live: 'Live answers', sample: 'Made-up demo data' }

export function Source({ kind }: { kind: keyof typeof SOURCES }) {
  return <span className={`source ${kind}`}>{SOURCES[kind]}</span>
}

export function PageHead({ title, children, source }: { title: string; children?: ReactNode; source?: ReactNode }) {
  return (
    <header className="head">
      <div>
        <h1>{title}</h1>
        {children && <p className="muted">{children}</p>}
      </div>
      <div className="row">{source}</div>
    </header>
  )
}

export function Card({ title, source, children }: { title: string; source?: ReactNode; children: ReactNode }) {
  return (
    <section className="card">
      <div className="card-head">
        <h2>{title}</h2>
        {source}
      </div>
      {children}
    </section>
  )
}

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: string }) {
  return (
    <div className="stat">
      <span className="muted small">{label}</span>
      <b>{value}</b>
      {note && <span className="muted small">{note}</span>}
    </div>
  )
}

export function Status({ error }: { error?: string }) {
  return error ? <p role="alert" className="error">{error}</p> : <p className="muted">Loading…</p>
}

const TAGS: Record<string, string> = {
  worse: 'Worse than the world', better: 'Better than the world', different: 'Different from the world', same: 'About the same', few: 'Too few answers',
  draft: 'Draft', open: 'Open', closed: 'Closed', done: 'Done', new: 'New', talked: 'Talked to',
}
export function Tag({ kind }: { kind: string }) {
  return <span className={`tag ${kind}`}>{TAGS[kind] ?? kind}</span>
}

export function ConfirmButton({ children, question, onConfirm }: { children: ReactNode; question: string; onConfirm: () => void }) {
  const [asking, setAsking] = useState(false)
  if (!asking) return <button onClick={() => setAsking(true)}>{children}</button>
  return (
    <span className="row">
      <span className="small">{question}</span>
      <button className="danger" onClick={onConfirm}>Yes, delete</button>
      <button onClick={() => setAsking(false)}>Keep</button>
    </span>
  )
}

export function Select({ label, value, options, onChange }: {
  label: string; value: string; options: [string, string][]; onChange: (v: string) => void
}) {
  return (
    <label>
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map(([v, text]) => <option key={v} value={v}>{text}</option>)}
      </select>
    </label>
  )
}
