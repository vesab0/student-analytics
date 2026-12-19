import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { getCheckin, listClasses, listQuestions, saveCheckin, templateQuestions } from '../../api/checkins'
import type { Checkin, ClassRoom, Question } from '../../api/types'
import { useApi } from '../../api/useApi'
import { Card, PageHead, Select, Status } from '../../components/ui'

export default function CheckinForm() {
  const { id } = useParams()
  const { data, error } = useApi(
    async () => ({ classes: await listClasses(), questions: await listQuestions(), checkin: id ? (await getCheckin(Number(id))).checkin : undefined }),
    `form:${id}`,
  )
  if (!data) return <Status error={error} />
  if (!data.classes.length) return <PageHead title="New check-in">You need a class first. <Link to="/classes">Add a class</Link></PageHead>
  return <Form {...data} />
}

function Form({ classes, questions, checkin }: { classes: ClassRoom[]; questions: Question[]; checkin?: Checkin }) {
  const navigate = useNavigate()
  const active = questions.filter((q) => q.active)
  const available = (codes: string[]) => codes.filter((c) => active.some((q) => q.code === c))
  const [title, setTitle] = useState(checkin?.title ?? '')
  const [classId, setClassId] = useState(String(checkin?.class_id ?? classes[0].id))
  const [chosen, setChosen] = useState(() => available(checkin?.questions ?? templateQuestions))
  const [error, setError] = useState('')
  const toggle = (code: string) => setChosen(chosen.includes(code) ? chosen.filter((c) => c !== code) : [...chosen, code])
  const known = templateQuestions.filter((q) => chosen.includes(q)).length

  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      navigate(`/checkins/${await saveCheckin({ title, class_id: Number(classId), questions: chosen }, checkin?.id)}`)
    } catch (err) {
      setError((err as Error).message)
    }
  }
  return (
    <>
      <PageHead title={checkin ? 'Edit check-in' : 'New check-in'}>
        Every question comes from PISA, so each one has a world average. The ready-made set is already chosen.
      </PageHead>
      <form className="stack" onSubmit={submit}>
        <Card title="Details">
          <div className="filters">
            <label>Title<input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="January check-in" /></label>
            <Select label="Class" value={classId} options={classes.map((c) => [String(c.id), `${c.name} (${c.size} students)`])} onChange={setClassId} />
          </div>
        </Card>
        <Card title={`Questions: ${chosen.length} chosen, 10 to 12 needed`} source={<button type="button" onClick={() => setChosen(available(templateQuestions))}>Use the ready-made set</button>}>
          {known < 10 && <p className="small">The maths estimate and student profiles need at least 10 questions from the ready-made set. You have {known}.</p>}
          {[...new Set(active.map((q) => q.topic))].map((topic) => (
            <fieldset key={topic} className="questions">
              <legend>{topic}{topic === 'Bullying' && <span className="muted small"> Sensitive. Think about how you will follow up before asking.</span>}</legend>
              {active.filter((q) => q.topic === topic).map((q) => (
                <label key={q.code} className="check"><input type="checkbox" checked={chosen.includes(q.code)} onChange={() => toggle(q.code)} />{q.text}</label>
              ))}
            </fieldset>
          ))}
        </Card>
        {error && <p role="alert" className="error">{error}</p>}
        <div className="row"><button className="primary">{checkin ? 'Save changes' : 'Save as draft'}</button></div>
      </form>
    </>
  )
}
