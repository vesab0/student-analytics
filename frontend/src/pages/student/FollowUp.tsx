import { useParams } from 'react-router-dom'
import { answerFollowUp, getFollowUp } from '../../api/checkins'
import { useApi } from '../../api/useApi'
import { plural } from '../../format'
import { Closed, Intro, Loading, Steps, Thanks } from './Screens'
import { useStudentFlow } from './useStudentFlow'

export default function FollowUp() {
  const { token = '' } = useParams()
  const { data, error } = useApi(() => getFollowUp(token), token)
  const flow = useStudentFlow<Record<number, string>>({})
  const { answers } = flow
  if (!data) return <Loading error={error} />

  if (flow.sent) return <Thanks text="Your teacher will use the class’s answers to decide what to change." onRestart={flow.restart} />
  if (!data.open) return <Closed title="These questions are closed" />
  if (flow.intro) {
    return (
      <Intro title="What would help?" onStart={() => flow.go(0)}>
        {plural(data.questions.length, 'question')}. Anonymous: your teacher reads what you write, without your name. Say anything, even that the lesson is boring. Don’t write names, and skip any question you like.
      </Intro>
    )
  }
  const written = data.questions.filter((q) => answers[q.id]?.trim()).length
  const q = data.questions[flow.step]
  const text = answers[q.id] ?? ''
  const lines = text.split('\n')
  const write = (value: string) => flow.setAnswers({ ...answers, [q.id]: value.slice(0, 500) })
  const toggleSuggestion = (s: string) => write((lines.includes(s) ? lines.filter((line) => line !== s) : [...lines, s]).filter((line) => line.trim()).join('\n'))
  return (
    <Steps step={flow.step} total={data.questions.length} failed={flow.failed} onGo={flow.go}
      sendLabel={`Send ${written} of ${data.questions.length} answers`}
      onSend={() => written ? flow.send(answerFollowUp(token, flow.id, answers)) : flow.fail('Write at least one answer first')}>
      <fieldset key={q.id}>
        <legend>{q.ask}</legend>
        <textarea aria-label="Your answer" maxLength={500} value={text} onChange={(e) => write(e.target.value)} placeholder="Write in your own words" />
        {q.suggestions.length > 0 && (
          <div className="ideas">
            <span className="muted small">Stuck? Ideas:</span>
            {q.suggestions.map((s) => <button key={s} type="button" aria-pressed={lines.includes(s)} onClick={() => toggleSuggestion(s)}>{s}</button>)}
          </div>
        )}
      </fieldset>
    </Steps>
  )
}
