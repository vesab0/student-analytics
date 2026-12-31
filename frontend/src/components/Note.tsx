import { useState } from 'react'
import { DeleteButton, EditButton, ErrorMessage, Form } from './ui'

export default function Note({ value, onSave, readOnly = false }: { value?: string; onSave: (note: string) => Promise<void>; readOnly?: boolean }) {
  const [draft, setDraft] = useState<string | null>(null)
  const [error, setError] = useState('')
  if (draft !== null) {
    return (
      <Form className="note stack" submitLabel="Save note" onCancel={() => setDraft(null)} onSubmit={() => onSave(draft).then(() => setDraft(null))}>
        <textarea aria-label="Note" autoFocus maxLength={2000} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Only for you. Students don’t see this." />
      </Form>
    )
  }
  if (value) {
    return (
      <div className="note saved">
        <p><span className="muted small">Note</span><br />{value}</p>
        {!readOnly && (
          <div className="actions">
            <EditButton label="Edit note" onClick={() => setDraft(value)} />
            <DeleteButton label="Delete note" question="Delete this note?" onConfirm={() => void onSave('').then(() => setError(''), (e: Error) => setError(e.message))} />
          </div>
        )}
        <ErrorMessage text={error} />
      </div>
    )
  }
  return readOnly ? null : <div className="note"><button type="button" className="quiet small" onClick={() => setDraft('')}>+ Add note</button></div>
}
