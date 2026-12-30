import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import { answerFollowUp, getFollowUp } from '../../api/checkins'
import { DEMO, uuid } from '../../api/mode'
import { useApi } from '../../api/useApi'
import { Status } from '../../components/ui'
import { plural } from '../../format'

export default function FollowUp() {
  const { token = '' } = useParams()
  const { data, error } = useApi(() => getFollowUp(token), token)
  const [id, setId] = useState(uuid)
  const [answers, setAnswers] = useState<Record<number, string>>({})
  const [sent, setSent] = useState(false)
  const [failed, setFailed] = useState('')
  const [step, setStep] = useState(-1) // -1 is the intro, then one step per question
  if (!data) return <main className="survey"><Status error={error} /></main>

  function go(to: number) {
    setStep(to)
    setFailed('')
    scrollTo(0, 0)
  }
  const written = data.questions.filter((q) => answers[q.id]?.trim()).length

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (step < data!.questions.length - 1) return go(step + 1)
    if (!written) return setFailed('Write at least one answer first')
    try {
      await answerFollowUp(token, id, answers)
      setSent(true)
      scrollTo(0, 0)
    } catch (err) {
      setFailed((err as Error).message)
    }
  }

  if (sent) {
    return (
      <main className="survey">
        <div className="intro">
          <span className="done-mark" aria-hidden="true">✓</span>
          <h1>Thank you!</h1>
          <p>Your teacher will use the class’s answers to decide what to change.</p>
        </div>
        {DEMO && <button onClick={() => { setId(uuid()); setAnswers({}); setSent(false); setStep(-1); setFailed('') }}>Demo: answer as another student</button>}
      </main>
    )
  }
  if (!data.open) return <main className="survey"><h1>These questions are closed</h1><p className="muted">Your teacher is no longer collecting answers.</p></main>
  if (step < 0) {
    return (
      <main className="survey">
        <div className="intro">
          <h1>What would help?</h1>
          <p>{plural(data.questions.length, 'question')}. Anonymous: your teacher reads what you write, without your name. Say anything, even that the lesson is boring. Don’t write names, and skip any question you like.</p>
        </div>
        <button className="primary send" onClick={() => go(0)}>Start</button>
      </main>
    )
  }
  const last = step >= data.questions.length - 1
  const q = data.questions[Math.min(step, data.questions.length - 1)]
  const text = answers[q.id] ?? ''
  const lines = text.split('\n')
  const write = (value: string) => setAnswers({ ...answers, [q.id]: value.slice(0, 500) })
  // Tapping a suggestion adds it as a line, tapping it again takes it out.
  const toggle = (s: string) => write((lines.includes(s) ? lines.filter((line) => line !== s) : [...lines, s]).filter((line) => line.trim()).join('\n'))
  return (
    <main className="survey">
      <form className="steps" onSubmit={submit}>
        <div className="progress">
          <p className="muted small" aria-live="polite">Question {step + 1} of {data.questions.length}</p>
          <progress aria-hidden="true" value={step + 1} max={data.questions.length} />
        </div>
        <fieldset key={q.id}>
          <legend>{q.ask}</legend>
          <textarea aria-label="Your answer" maxLength={500} value={text} onChange={(e) => write(e.target.value)} placeholder="Write in your own words" />
          {q.suggestions.length > 0 && (
            <div className="ideas">
              <span className="muted small">Stuck? Ideas:</span>
              {q.suggestions.map((s) => <button key={s} type="button" aria-pressed={lines.includes(s)} onClick={() => toggle(s)}>{s}</button>)}
            </div>
          )}
        </fieldset>
        {failed && <p role="alert" className="error">{failed}</p>}
        <div className="step-nav">
          <button type="button" onClick={() => go(step - 1)}>Previous</button>
          <button className="primary">{last ? `Send ${written} of ${data.questions.length} answers` : 'Next'}</button>
        </div>
      </form>
    </main>
  )
}
