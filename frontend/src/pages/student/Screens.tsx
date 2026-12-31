import type { ReactNode } from 'react'
import { DEMO } from '../../api/mode'
import { ErrorMessage, Status } from '../../components/ui'

export function Loading({ error }: { error?: string }) {
  return <main className="survey"><Status error={error} /></main>
}

export function Closed({ title }: { title: string }) {
  return <main className="survey"><h1>{title}</h1><p className="muted">Your teacher is no longer collecting answers.</p></main>
}

export function Intro({ title, children, onStart }: { title: string; children: ReactNode; onStart: () => void }) {
  return (
    <main className="survey">
      <div className="intro">
        <h1>{title}</h1>
        <p>{children}</p>
      </div>
      <button className="primary send" onClick={onStart}>Start</button>
    </main>
  )
}

export function Thanks({ text, onRestart, children }: { text: string; onRestart: () => void; children?: ReactNode }) {
  return (
    <main className="survey">
      <div className="intro">
        <span className="done-mark" aria-hidden="true">✓</span>
        <h1>Thank you!</h1>
        <p>{text}</p>
      </div>
      {children}
      {DEMO && <button onClick={onRestart}>Demo: answer as another student</button>}
    </main>
  )
}

export function Steps({ step, total, failed, sendLabel, onGo, onSend, children }: {
  step: number; total: number; failed: string; sendLabel: string; onGo: (step: number) => void; onSend: () => void; children: ReactNode
}) {
  const last = step === total - 1
  return (
    <main className="survey">
      <form className="steps" onSubmit={(e) => { e.preventDefault(); if (last) onSend(); else onGo(step + 1) }}>
        <div className="progress">
          <p className="muted small" aria-live="polite">Question {step + 1} of {total}</p>
          <progress aria-hidden="true" value={step + 1} max={total} />
        </div>
        {children}
        <ErrorMessage text={failed} />
        <div className="step-nav">
          <button type="button" onClick={() => onGo(step - 1)}>Previous</button>
          <button className="primary">{last ? sendLabel : 'Next'}</button>
        </div>
      </form>
    </main>
  )
}
