import { useState, type FormEvent } from 'react'
import { TRASH } from './icons'
import { ConfirmButton, EditButton } from './ui'

// The teacher's own note on a plan or a help request. Students never see it.
export default function Note({ value, onSave, readOnly = false }: { value?: string; onSave: (note: string) => Promise<void>; readOnly?: boolean }) {
  const [draft, setDraft] = useState<string | null>(null)
  const [error, setError] = useState('')
  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await onSave(draft!)
      setDraft(null)
      setError('')
    } catch (err) {
      setError((err as Error).message)
    }
  }
  if (draft !== null) {
    return (
      <form className="note stack" onSubmit={submit}>
        <textarea aria-label="Note" autoFocus maxLength={2000} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Only for you. Students don’t see this." />
        {error && <p role="alert" className="error">{error}</p>}
        <div className="row">
          <button className="primary">Save note</button>
          <button type="button" onClick={() => { setDraft(null); setError('') }}>Cancel</button>
        </div>
      </form>
    )
  }
  if (value) {
    return (
      <div className="note saved">
        <p><span className="muted small">Note</span><br />{value}</p>
        {!readOnly && (
          <div className="actions">
            <EditButton label="Edit note" onClick={() => setDraft(value)} />
            <ConfirmButton className="icon delete" label="Delete note" question="Delete this note?" onConfirm={() => void onSave('').then(() => setError(''), (e: Error) => setError(e.message))}>{TRASH}</ConfirmButton>
          </div>
        )}
        {error && <p role="alert" className="error">{error}</p>}
      </div>
    )
  }
  return readOnly ? null : <div className="note"><button type="button" className="quiet small" onClick={() => setDraft('')}>+ Add note</button></div>
}
