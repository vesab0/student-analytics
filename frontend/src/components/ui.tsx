import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { PENCIL, TRASH } from './icons'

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

export function ErrorMessage({ text }: { text?: string }) {
  return text ? <p role="alert" className="error">{text}</p> : null
}

export function Status({ error }: { error?: string }) {
  return error ? <ErrorMessage text={error} /> : <p className="muted">Loading…</p>
}

const TAGS: Record<string, string> = {
  worse: 'Worse than the world', better: 'Better than the world', different: 'Different from the world', same: 'About the same', few: 'Too few answers',
  draft: 'Draft', open: 'Open', closed: 'Closed', done: 'Done', new: 'New', talked: 'Talked to',
}
export function Tag({ kind }: { kind: string }) {
  return <span className={`tag ${kind}`}>{TAGS[kind] ?? kind}</span>
}

export function EditButton({ onClick, label = 'Edit' }: { onClick: () => void; label?: string }) {
  return <button type="button" className="icon edit" aria-label={label} title={label} onClick={onClick}>{PENCIL}</button>
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  const heading = useId()
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog ref={ref} className="modal stack" aria-labelledby={heading} onClose={() => { if (!ref.current?.open) onClose() }}>
      <h2 id={heading}>{title}</h2>
      {children}
    </dialog>
  )
}

export function DeleteButton({ label, question, onConfirm, className = 'icon delete' }: {
  label: string; question: string; onConfirm: () => void; className?: string
}) {
  const [asking, setAsking] = useState(false)
  return (
    <>
      <button type="button" className={className} aria-label={label} title={label} onClick={() => setAsking(true)}>{TRASH}</button>
      {asking && (
        <Modal title={question} onClose={() => setAsking(false)}>
          <div className="row">
            <button onClick={() => setAsking(false)}>Keep</button>
            <button className="danger" onClick={() => { setAsking(false); onConfirm() }}>Yes, delete</button>
          </div>
        </Modal>
      )}
    </>
  )
}

export function Form({ onSubmit, submitLabel, onCancel, disabled = false, className = 'stack', children }: {
  onSubmit: () => Promise<unknown>; submitLabel: string; onCancel?: () => void; disabled?: boolean; className?: string; children: ReactNode
}) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      await onSubmit()
      setError('')
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <form className={className} onSubmit={submit}>
      {children}
      <ErrorMessage text={error} />
      <div className="row">
        <button className="primary" disabled={disabled || busy}>{submitLabel}</button>
        {onCancel && <button type="button" onClick={onCancel}>Cancel</button>}
      </div>
    </form>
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

export function Meter({ label, value, muted }: { label: string; value: number; muted?: boolean }) {
  return (
    <div className={muted ? 'meter before' : 'meter'}>
      <span>{label}</span>
      <div aria-hidden="true"><i style={{ width: `${value}%` }} /></div>
      <b>{value}%</b>
    </div>
  )
}
