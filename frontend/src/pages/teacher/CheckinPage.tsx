import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { deleteCheckin, getCheckin, isReplaying, listPlans, listQuestions, pauseConsumer, sendBad, setCheckinStatus, startReplay, stopReplay } from '../../api/checkins'
import type { CheckinDetail, Report } from '../../api/types'
import { DEMO } from '../../api/mode'
import { useApi } from '../../api/useApi'
import { useShareOrigin } from '../../api/useShareOrigin'
import { CompareLegend, CompareList } from '../../components/CompareList'
import FollowUps from '../../components/FollowUps'
import QrCode from '../../components/QrCode'
import { PlanForm, PlanList, type PlanTopic } from '../../components/PlanList'
import { Card, ConfirmButton, Modal, PageHead, Source, Stat, Status, Tag } from '../../components/ui'
import WhatIf, { type Goal } from '../../components/WhatIf'
import { META, pisa } from '../../demo/pisa'
import { pct, plural } from '../../format'
import { useReadOnly } from '../../auth/ViewContext'
import { PENCIL, TRASH } from '../../components/icons'

type Run = (action: Promise<void>) => void

export default function CheckinPage() {
  const id = Number(useParams().id)
  const readOnly = useReadOnly()
  const navigate = useNavigate()
  const { data, error, reload } = useApi(() => getCheckin(id), `checkin:${id}`, DEMO ? 700 : 3000)
  const [failed, setFailed] = useState('')
  if (!data) return <Status error={error} />
  const { checkin, classroom } = data
  const run: Run = (action) => void action.then(() => { setFailed(''); reload() }, (e: Error) => setFailed(e.message))
  return (
    <>
      <PageHead title={`${classroom.name}, ${checkin.title}`} source={
        <>
          <Tag kind={checkin.status} />
          {!readOnly && <>
          {checkin.status === 'draft' && <Link className="button icon edit" to="edit" aria-label="Edit check-in" title="Edit check-in">{PENCIL}</Link>}
          {checkin.status === 'draft' && <button className="primary" onClick={() => run(setCheckinStatus(id, 'open'))}>Open for answers</button>}
          {checkin.status === 'open' && <button onClick={() => run(setCheckinStatus(id, 'closed'))}>Close</button>}
          <ConfirmButton className="icon delete" label="Delete check-in" question="Delete it with all its answers?" onConfirm={() => void deleteCheckin(id).then(() => navigate('/'), (e: Error) => setFailed(e.message))}>{TRASH}</ConfirmButton>
          </>}
        </>
      } />
      {failed && <p role="alert" className="error">{failed}</p>}
      {checkin.status === 'draft' ? <Draft codes={checkin.questions} /> : (
        <>
          {DEMO && checkin.status === 'open' && !readOnly && <DemoControls data={data} run={run} reload={reload} />}
          <Sections key={id} data={data} />
        </>
      )}
    </>
  )
}

type Section = 'answers' | 'results' | 'maths' | 'plan' | 'ask'

function Sections({ data }: { data: CheckinDetail }) {
  const { checkin, classroom, report } = data
  const readOnly = useReadOnly()
  const [chosen, setChosen] = useState<Section>(report ? 'results' : 'answers')
  const [goal, setGoal] = useState<Goal>()
  const tabs: [Section, string][] = [
    ['answers', `Answers (${data.received} of ${classroom.size})`],
    ['results', 'Results'],
    ...(report ? [['maths', 'Maths and profiles'], ['plan', 'Action plan'], ['ask', 'Ask the class']] as [Section, string][] : []),
  ]
  const tab = tabs.some(([key]) => key === chosen) ? chosen : 'results'
  return (
    <>
      <nav className="tabs" aria-label="Check-in sections">
        {tabs.map(([key, label]) => <button key={key} aria-current={tab === key ? 'page' : undefined} onClick={() => setChosen(key)}>{label}</button>)}
      </nav>
      {/* Panels are hidden, not removed, so sliders and an open QR code survive a tab change. */}
      <div className="panel" hidden={tab !== 'answers'}>
        {checkin.status === 'open' && !readOnly && <Share token={checkin.token} />}
        <div className="stats">
          <Stat label="Answers" value={`${data.received} of ${classroom.size}`} />
          <Stat label="Waiting to be processed" value={data.waiting} note={data.consumerPaused ? 'The consumer is stopped' : undefined} />
          <Stat label="Rejected" value={data.rejected.length} />
        </div>
        {data.rejected.length > 0 && (
          <details>
            <summary>Why answers were rejected</summary>
            <ul>{data.rejected.slice(-8).map((r, i) => <li key={i} className="small">{r.reason}</li>)}</ul>
          </details>
        )}
      </div>
      <div className="panel" hidden={tab !== 'results'}>
        {report ? <ReportView data={data} report={report} /> : data.unavailable ? (
          <Card title="No results to show"><p>{data.unavailable}</p></Card>
        ) : (
          <Card title="Waiting for 5 answers">
            <p>{data.received === 0 ? 'Nobody has answered yet.' : `${plural(data.received, 'student has', 'students have')} answered.`} Results stay hidden until 5 have, so nobody can be recognised.</p>
          </Card>
        )}
      </div>
      {report && (
        <>
          <div className="panel" hidden={tab !== 'maths'}><MathsView data={data} report={report} /></div>
          <div className="panel" hidden={tab !== 'plan'}>
            <WhatIf id={checkin.id} report={report} received={data.received} onGoal={setGoal} />
            <Plans id={checkin.id} codes={report.results.map((r) => r.code)} goal={goal} onClose={() => setGoal(undefined)} />
          </div>
          <div className="panel" hidden={tab !== 'ask'}><FollowUps id={checkin.id} report={report} /></div>
        </>
      )}
    </>
  )
}

function Draft({ codes }: { codes: string[] }) {
  const { data } = useApi(listQuestions, 'bank')
  return (
    <Card title={`${codes.length} questions`}>
      <p className="muted">Not open yet. Questions can’t change after it opens.</p>
      <ol style={{ margin: 0, paddingLeft: 22 }}>{codes.map((c) => <li key={c}>{data?.find((q) => q.code === c)?.text}</li>)}</ol>
    </Card>
  )
}

function Share({ token }: { token: string }) {
  const [copied, setCopied] = useState(false)
  const url = `${useShareOrigin()}/s/${token}`
  return (
    <Card title="Share this link with your class">
      <div className="row">
        <input className="link-box" aria-label="Student link" readOnly value={url} onFocus={(e) => e.target.select()} />
        <button onClick={() => void navigator.clipboard?.writeText(url).then(() => setCopied(true), () => setCopied(false))}>{copied ? 'Copied' : 'Copy link'}</button>
        <a className="button" href={url} target="_blank" rel="noreferrer">Answer as a student</a>
      </div>
      <QrCode url={url} title="QR code of the student link" />
      <p className="muted small">Students don’t log in or give a name.</p>
    </Card>
  )
}

function DemoControls({ data, run, reload }: { data: CheckinDetail; run: Run; reload: () => void }) {
  const { id } = data.checkin
  const { sent, total, matches } = data.replay
  const running = isReplaying(id)
  return (
    <div className="demo-controls">
      <strong>Demo controls</strong>
      {running ? <button onClick={() => { stopReplay(); reload() }}>Stop replay</button>
        : <button className="primary" disabled={sent === total} onClick={() => { startReplay(id); reload() }}>{sent ? 'Continue replay' : 'Replay a real PISA school'}</button>}
      <button onClick={() => run(pauseConsumer(!data.consumerPaused))}>{data.consumerPaused ? 'Start the consumer' : 'Stop the consumer'}</button>
      <button disabled={!data.received} onClick={() => run(sendBad(id, 'repeat'))}>Send a repeated answer</button>
      <button onClick={() => run(sendBad(id, 'invalid'))}>Send an invalid answer</button>
      <span className="muted small" style={{ flexBasis: '100%' }}>
        {sent} of {total} replayed answers saved. {matches === true && 'Check passed: the saved totals match the PISA file. '}{matches === false && 'Check failed: the saved totals do not match the PISA file. '}
        Kafka and the consumer are simulated in the browser.
      </span>
    </div>
  )
}

function ReportView({ data, report }: { data: CheckinDetail; report: Report }) {
  const gap = (r: Report['results'][number]) => Math.abs(r.share - r.world)
  const by = (...kinds: string[]) => report.results.filter((r) => kinds.includes(r.verdict)).sort((a, b) => gap(b) - gap(a))
  const worse = by('worse')
  const better = by('better')
  const rest = by('different', 'same', 'few')
  return (
    <>
      <div className="row">{data.sources.map((s) => <Source key={s} kind={s} />)}<span className="muted small">compared with</span><Source kind="pisa" /></div>
      <Card title={worse.length ? `${plural(worse.length, 'thing')} to look at` : 'Nothing is clearly worse than the world average'}>
        {worse.length > 0 && <><CompareLegend /><CompareList results={worse} previousTitle={report.previousTitle} /></>}
      </Card>
      {better.length > 0 && (
        <Card title="Better than the world"><CompareLegend /><CompareList results={better} previousTitle={report.previousTitle} /></Card>
      )}
      <Card title="Everything else"><CompareLegend /><CompareList results={rest} previousTitle={report.previousTitle} /></Card>
      <p className="muted small">
        World means the average of the {pisa.countries} countries and economies in PISA 2025, whose students are 15 years old. A difference is flagged only when it is larger than the
        margin of error for this many answers. With 12 questions, a flag can still appear by chance.
      </p>
    </>
  )
}

function MathsView({ data, report }: { data: CheckinDetail; report: Report }) {
  const replayed = data.sources.includes('replay')
  return (
    <div className="grid-2">
      <Card title="Estimated maths level">
        {!report.risk ? <p className="muted">Needs at least 10 questions from the ready-made set.</p> : (
          <>
            <p className="headline">About {Math.round(report.risk.share / 10)} in 10 are likely below the basic level</p>
            <p>The world average is {Math.round(pisa.maths.world.below / 10)} in 10. In Kosovo it is {pct(pisa.maths.kosovo.below)} of students.</p>
            {report.risk.drivers.length > 0 && <p>Topics whose answers raise the estimate most: {report.risk.drivers.join(', ')}.</p>}
            {replayed && <p>The replayed students also took the PISA maths test: {pct(pisa.maths.replay)} were really below the basic level.</p>}
            <p className="muted small">
              A rough estimate for the whole class, never for one student. Much of it comes from Kosovo’s overall level, not from this class. These are links, not proven causes.
            </p>
          </>
        )}
      </Card>
      <Card title="Student profiles">
        {!report.profiles ? <p className="muted">Needs at least 10 questions from the ready-made set.</p> : (
          <>
            <div className="scroll"><table>
              <thead><tr><th>Profile</th><th className="num">Class</th><th className="num">World</th></tr></thead>
              <tbody>{report.profiles.map((p) => (
                <tr key={p.name}><td>{p.name}<div className="muted small">{p.text}</div></td><td className="num">{pct(p.share)}</td><td className="num">{pct(p.world)}</td></tr>
              ))}</tbody>
            </table></div>
            <p className="muted small">Groups found in the PISA answers. We chose the names.</p>
          </>
        )}
      </Card>
    </div>
  )
}

function Plans({ id, codes, goal, onClose }: { id: number; codes: string[]; goal?: Goal; onClose: () => void }) {
  const readOnly = useReadOnly()
  const [adding, setAdding] = useState(false)
  const { data, reload } = useApi(() => listPlans(id), `plans:${id}`)
  const topics: PlanTopic[] = codes.map((code) => [code, META[code].measure])
  const close = () => { setAdding(false); onClose() }
  return (
    <section className="plain">
      <div className="card-head">
        <h2>Action plans</h2>
        {!readOnly && <button onClick={() => setAdding(true)}>Add an action plan</button>}
      </div>
      {data && <PlanList rows={data} topicsOf={() => topics} onChange={reload} />}
      {!readOnly && (adding || goal) && (
        <Modal title="Add an action plan" onClose={close}>
          <PlanForm checkinId={id} topics={topics} start={goal} onCancel={close} onDone={() => { close(); reload() }} />
        </Modal>
      )}
    </section>
  )
}
