import { useState } from 'react'
import { listImportRuns, startTestImport, uploadImport } from '../../api/admin'
import { DEMO } from '../../api/mode'
import { useApi } from '../../api/useApi'
import { Card, PageHead, Select, Source, Stat, Status } from '../../components/ui'
import { fmt } from '../../format'

function NewImport({ busy, onBusy, onStarted }: { busy: boolean; onBusy: (b: boolean) => void; onStarted: () => void }) {
  const [file, setFile] = useState<File>()
  const [percent, setPercent] = useState<number>()
  const [error, setError] = useState<string>()

  async function start(send: () => Promise<void>) {
    setError(undefined)
    onBusy(true)
    try {
      await send()
      onStarted()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setPercent(undefined)
      onBusy(false)
    }
  }

  return (
    <Card title="New import">
      <p className="muted small">
        Choose the PISA student questionnaire file (.sav). Download the zip from the OECD and unzip it first.
        It replaces the stored PISA students, and only if its maths results match the published ones.
      </p>
      <div className="filters">
        <label>PISA file<input type="file" accept=".sav" disabled={busy} onChange={(e) => setFile(e.target.files?.[0])} /></label>
        <button className="primary" disabled={busy || !file} onClick={() => start(() => uploadImport(file!, setPercent))}>Upload and import</button>
        <button disabled={busy} onClick={() => start(startTestImport)}>Run the error test</button>
      </div>
      {percent !== undefined && (
        <p role="status">
          <progress max={100} value={percent} /> {percent}% uploaded. Keep this tab open until the upload finishes.
        </p>
      )}
      {error && <p role="alert" className="error">{error}</p>}
    </Card>
  )
}

export default function Imports() {
  const [uploading, setUploading] = useState(false)
  // No polling during an upload: an expired login would redirect away and cut it off.
  const { data, error, reload } = useApi(listImportRuns, 'runs', DEMO || uploading ? undefined : 3000)
  const [id, setId] = useState('')
  const run = data?.find((r) => String(r.id) === id) ?? data?.[0]
  const active = data?.some((r) => r.status === 'queued' || r.status === 'running') ?? false
  return (
    <>
      <PageHead title="PISA import" source={run && <Source kind={run.is_test ? 'sample' : 'pisa'} />}>
        Import the PISA file and read the report of each import.
      </PageHead>
      {!DEMO && <NewImport busy={uploading || active} onBusy={setUploading} onStarted={() => { setId(''); reload() }} />}
      {!data ? <Status error={error} /> : !run ? <p className="muted">Nothing has been imported yet.</p> : (
        <>
          <div className="filters"><Select label="Import" value={String(run.id)} options={data.map((r) => [String(r.id), r.label])} onChange={setId} /></div>
          {run.status === 'queued' && <p role="status">Waiting for the importer to start.</p>}
          {run.status === 'running' && <p role="status">Importing. The full file takes a few minutes; you can leave this page.</p>}
          {run.status === 'failed' && <p role="alert" className="error">The import failed. {run.error}</p>}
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
      )}
    </>
  )
}
