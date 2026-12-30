import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import { getSurvey, requestHelp, submitAnswers } from '../../api/checkins'
import type { Answers } from '../../api/types'
import { DEMO, uuid } from '../../api/mode'
import { useApi } from '../../api/useApi'
import { Status } from '../../components/ui'
import { HELP_TOPICS } from '../../demo/pisa'
import { pct } from '../../format'

export default function Survey() {
  const { token = '' } = useParams()
  const { data, error } = useApi(() => getSurvey(token), token)
  const [id, setId] = useState(uuid)
  const [answers, setAnswers] = useState<Answers>({})
  const [sent, setSent] = useState(false)
  const [failed, setFailed] = useState('')
  const [step, setStep] = useState(-1) // -1 is the intro, then one step per question
  if (!data) return <main className="survey"><Status error={error} /></main>

  function go(to: number) {
    setStep(to)
    setFailed('')
    scrollTo(0, 0)
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (step < data!.questions.length - 1) return go(step + 1)
    try {
      await submitAnswers(token, id, answers)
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
          <p>Your answers were sent.</p>
        </div>
        <AskForHelp key={id} token={token} />
        <details key={`world-${id}`} className="fold">
          <summary>Who answered like you?</summary>
          <ul className="same">
            {data.questions.filter((q) => answers[q.code] !== undefined).map((q) => {
              const share = data.world[q.code]?.[answers[q.code]]
              return (
                <li key={q.code}>
                  <p className="muted small">{q.text}</p>
                  <p><strong>{q.options.find((o) => o.code === answers[q.code])!.label}</strong></p>
                  {share !== undefined && (
                    <>
                      <div className="dots" aria-hidden="true">
                        {Array.from({ length: 10 }, (_, i) => <i key={i} className={i < Math.round(share / 10) ? 'on' : undefined} />)}
                      </div>
                      <p className="small"><b>{pct(share)}</b> of 15-year-olds in the world said this too</p>
                    </>
                  )}
                </li>
              )
            })}
          </ul>
        </details>
        {DEMO && <button onClick={() => { setId(uuid()); setAnswers({}); setSent(false); setStep(-1); setFailed('') }}>Demo: answer as another student</button>}
      </main>
    )
  }
  if (!data.open) return <main className="survey"><h1>This check-in is closed</h1><p className="muted">Your teacher is no longer collecting answers.</p></main>
  if (step < 0) {
    return (
      <main className="survey">
        <div className="intro">
          <h1>{data.title}</h1>
          <p>{data.questions.length} questions, about 2 minutes. We don’t ask for your name, and your teacher only sees totals for the class. Skip any question you don’t want to answer.</p>
        </div>
        <button className="primary send" onClick={() => go(0)}>Start</button>
      </main>
    )
  }
  const q = data.questions[step]
  const last = step === data.questions.length - 1
  return (
    <main className="survey">
      <form className="steps" onSubmit={submit}>
        <div className="progress">
          <p className="muted small" aria-live="polite">Question {step + 1} of {data.questions.length}</p>
          <progress aria-hidden="true" value={step + 1} max={data.questions.length} />
        </div>
        <fieldset key={q.code}>
          <legend>{q.text}</legend>
          {q.options.map((o) => (
            <label key={o.code} className="check">
              <input type="radio" name={q.code} checked={answers[q.code] === o.code} onChange={() => setAnswers({ ...answers, [q.code]: o.code })} />{o.label}
            </label>
          ))}
        </fieldset>
        {failed && <p role="alert" className="error">{failed}</p>}
        <div className="step-nav">
          <button type="button" onClick={() => go(step - 1)}>Previous</button>
          <button className="primary">{last ? `Send ${Object.keys(answers).length} of ${data.questions.length} answers` : 'Next'}</button>
        </div>
      </form>
    </main>
  )
}

function AskForHelp({ token }: { token: string }) {
  const [sent, setSent] = useState(false)
  const [name, setName] = useState('')
  const [topic, setTopic] = useState(HELP_TOPICS[0])
  const [message, setMessage] = useState('')
  const [failed, setFailed] = useState('')
  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await requestHelp(token, { name, topic, message })
      setSent(true)
    } catch (err) {
      setFailed((err as Error).message)
    }
  }
  return (
    <details className="fold" open>
      <summary>Want to talk to someone?</summary>
      {sent ? <p role="status">Sent. Your teacher will come to you.</p> : (
        <form className="stack" onSubmit={submit}>
          <p className="muted small">Your teacher sees your name and this message, not your answers.</p>
          <label>Your name<input value={name} onChange={(e) => setName(e.target.value)} autoComplete="off" /></label>
          <label>What is it about?<select value={topic} onChange={(e) => setTopic(e.target.value)}>{HELP_TOPICS.map((t) => <option key={t}>{t}</option>)}</select></label>
          <label>More (optional)<textarea maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)} /></label>
          {failed && <p role="alert" className="error">{failed}</p>}
          <button className="primary send">Send</button>
        </form>
      )}
    </details>
  )
}
