import { useState } from 'react'
import { listImportRuns } from '../../api/admin'
import { DEMO } from '../../api/mode'
import { useApi } from '../../api/useApi'
import { Card, PageHead, Select, Source, Stat, Status } from '../../components/ui'
import { fmt } from '../../format'

export default function Imports() {
  const { data, error } = useApi(listImportRuns, 'runs')
  const [id, setId] = useState('')
  if (!data) return <Status error={error} />
  const run = data.find((r) => String(r.id) === id) ?? data[0]
  if (!run) return <PageHead title="PISA import">Nothing has been imported yet. Imports start from the command line.</PageHead>
  const source = <Source kind={run.is_test ? 'sample' : 'pisa'} />
  return (
    <>
      <PageHead title="PISA import" source={source}>The report of each import. Imports start from the command line or as a Kubernetes job, not from this page.</PageHead>
      <div className="filters"><Select label="Import" value={String(run.id)} options={data.map((r) => [String(r.id), r.label])} onChange={setId} /></div>
      {DEMO && (
        <p className="muted small">
          {run.is_test ? 'Invented rows that show how bad data will be rejected.' : 'The demo does not run the import. These counts come from the real PISA file and show what its report should say.'}
        </p>
      )}
      <div className="stats">
        {run.stats.map(([label, value]) => <Stat key={label} label={label} value={fmt(value)} />)}
        <Stat label="Time taken" value={run.seconds === undefined ? '–' : `${fmt(run.seconds)} s`} note={DEMO ? 'Measured by the real import' : undefined} />
      </div>
      {run.issues.length > 0 && (
        <Card title="Found and handled"><div className="scroll"><table>
          <thead><tr><th>Problem</th><th className="num">Amount</th><th>What happens</th></tr></thead>
          <tbody>{run.issues.map((i) => <tr key={i.problem}><td>{i.problem}</td><td className="num">{i.count}</td><td>{i.handling}</td></tr>)}</tbody>
        </table></div></Card>
      )}
      {run.rejected.length > 0 && (
        <Card title="Rejected rows"><div className="scroll"><table>
          <thead><tr><th className="num">Row</th><th>Reason</th></tr></thead>
          <tbody>{run.rejected.map((r) => <tr key={r.row}><td className="num">{r.row}</td><td>{r.reason}</td></tr>)}</tbody>
        </table></div></Card>
      )}
    </>
  )
}
