import { useState, type FormEvent } from 'react'
import { useParams } from 'react-router-dom'
import { answerFollowUp, getFollowUp } from '../../api/checkins'
import { DEMO, uuid } from '../../api/mode'
import { useApi } from '../../api/useApi'
import { Status } from '../../components/ui'

export default function FollowUp() {
  const { token = '' } = useParams()
  const { data, error } = useApi(() => getFollowUp(token), token)
  const [id, setId] = useState(uuid)
  const [option, setOption] = useState<number | null>(null)
  const [sent, setSent] = useState(false)
  const [failed, setFailed] = useState('')
  if (!data) return <main className="survey"><Status error={error} /></main>
  if (sent) {
    return (
      <main className="survey">
        <h1>Thank you</h1>
        <p>Your teacher will use the class’s answers to decide what to change.</p>
        {DEMO && <button onClick={() => { setId(uuid()); setOption(null); setSent(false) }}>Demo: answer as another student</button>}
      </main>
    )
  }
  if (!data.open) return <main className="survey"><h1>This question is closed</h1><p className="muted">Your teacher is no longer collecting answers.</p></main>
  async function submit(e: FormEvent) {
    e.preventDefault()
    if (option === null) return setFailed('Choose one of the answers')
    try {
      await answerFollowUp(token, id, option)
      setFailed('')
      setSent(true)
    } catch (err) {
      setFailed((err as Error).message)
    }
  }
  return (
    <main className="survey">
      <div><h1>One quick question</h1><p>We don’t ask for your name, and your teacher only sees totals for the class.</p></div>
      <form className="stack" onSubmit={submit}>
        <fieldset>
          <legend>{data.ask}</legend>
          {data.options.map((label, i) => (
            <label key={label} className="check"><input type="radio" name="option" checked={option === i} onChange={() => setOption(i)} />{label}</label>
          ))}
        </fieldset>
        {failed && <p role="alert" className="error">{failed}</p>}
        <button className="primary send">Send answer</button>
      </form>
    </main>
  )
}
