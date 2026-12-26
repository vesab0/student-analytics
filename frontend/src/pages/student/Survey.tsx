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
  if (!data) return <main className="survey"><Status error={error} /></main>

  async function submit(e: FormEvent) {
    e.preventDefault()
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
        <div><h1>Thank you, your answers were sent</h1><p className="muted">Here is how many 15-year-olds around the world gave the same answer as you.</p></div>
        <section className="card">
          {data.questions.filter((q) => answers[q.code] !== undefined).map((q) => (
            <div key={q.code}>
              <p className="muted small">{q.text}</p>
              <p>{q.options.find((o) => o.code === answers[q.code])!.label}: {data.world[q.code]?.[answers[q.code]] !== undefined && <strong>, {pct(data.world[q.code][answers[q.code]])}</strong>}</p>
            </div>
          ))}
        </section>
        <AskForHelp key={id} token={token} />
        {DEMO && <button onClick={() => { setId(uuid()); setAnswers({}); setSent(false); setFailed('') }}>Demo: answer as another student</button>}
      </main>
    )
  }
  if (!data.open) return <main className="survey"><h1>This check-in is closed</h1><p className="muted">Your teacher is no longer collecting answers.</p></main>
  return (
    <main className="survey">
      <div>
        <h1>{data.title}</h1>
        <p>{data.questions.length} questions, about 2 minutes. We don’t ask for your name, and your teacher only sees totals for the class. Skip any question you don’t want to answer.</p>
      </div>
      <form className="stack" onSubmit={submit}>
        {data.questions.map((q, i) => (
          <fieldset key={q.code}>
            <legend>{i + 1}. {q.text}</legend>
            {q.options.map((o) => (
              <label key={o.code} className="check">
                <input type="radio" name={q.code} checked={answers[q.code] === o.code} onChange={() => setAnswers({ ...answers, [q.code]: o.code })} />{o.label}
              </label>
            ))}
          </fieldset>
        ))}
        {failed && <p role="alert" className="error">{failed}</p>}
        <button className="primary send">Send {Object.keys(answers).length} of {data.questions.length} answers</button>
      </form>
    </main>
  )
}

function AskForHelp({ token }: { token: string }) {
  const [open, setOpen] = useState(false)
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
    <section className="card">
      <h2>Would you like to talk to someone?</h2>
      {sent ? <p role="status">Your request was sent. Your teacher will come to you.</p> : (
        <>
          <p>You can ask your teacher for a private talk. They see your name and what you write here, but not your survey answers.</p>
          {!open ? <div><button onClick={() => setOpen(true)}>Ask for a talk</button></div> : (
            <form className="stack" onSubmit={submit}>
              <label>Your name<input value={name} onChange={(e) => setName(e.target.value)} autoComplete="off" /></label>
              <label>What is it about?<select value={topic} onChange={(e) => setTopic(e.target.value)}>{HELP_TOPICS.map((t) => <option key={t}>{t}</option>)}</select></label>
              <label>Anything you want to add (optional)<textarea maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)} /></label>
              {failed && <p role="alert" className="error">{failed}</p>}
              <div className="row"><button className="primary">Send request</button><button type="button" onClick={() => setOpen(false)}>Cancel</button></div>
            </form>
          )}
        </>
      )}
      <p className="muted small">If you are in danger now, don’t wait for a reply. Tell an adult near you or call the police on 192.</p>
    </section>
  )
}
