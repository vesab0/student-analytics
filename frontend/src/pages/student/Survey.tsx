import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import { getSurvey, requestHelp, submitAnswers } from '../../api/checkins'
import type { Answers } from '../../api/types'
import { useApi } from '../../api/useApi'
import { ErrorMessage } from '../../components/ui'
import { HELP_TOPICS } from '../../demo/pisa'
import { pct } from '../../format'
import { Closed, Intro, Loading, Steps, Thanks } from './Screens'
import { useStudentFlow } from './useStudentFlow'

export default function Survey() {
  const { token = '' } = useParams()
  const { data, error } = useApi(() => getSurvey(token), token)
  const flow = useStudentFlow<Answers>({})
  const { id, answers } = flow
  if (!data) return <Loading error={error} />

  if (flow.sent) {
    return (
      <Thanks text="Your answers were sent." onRestart={flow.restart}>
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
      </Thanks>
    )
  }
  if (!data.open) return <Closed title="This check-in is closed" />
  if (flow.intro) {
    return (
      <Intro title={data.title} onStart={() => flow.go(0)}>
        {data.questions.length} questions, about 2 minutes. We don’t ask for your name, and your teacher only sees totals for the class. Skip any question you don’t want to answer.
      </Intro>
    )
  }
  const q = data.questions[flow.step]
  return (
    <Steps step={flow.step} total={data.questions.length} failed={flow.failed} onGo={flow.go}
      sendLabel={`Send ${Object.keys(answers).length} of ${data.questions.length} answers`}
      onSend={() => flow.send(submitAnswers(token, id, answers))}>
      <fieldset key={q.code}>
        <legend>{q.text}</legend>
        {q.options.map((o) => (
          <label key={o.code} className="check">
            <input type="radio" name={q.code} checked={answers[q.code] === o.code} onChange={() => flow.setAnswers({ ...answers, [q.code]: o.code })} />{o.label}
          </label>
        ))}
      </fieldset>
    </Steps>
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
          <ErrorMessage text={failed} />
          <button className="primary send">Send</button>
        </form>
      )}
    </details>
  )
}
