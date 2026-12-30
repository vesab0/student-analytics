import { Link, useSearchParams } from 'react-router-dom'
import { listCheckins, listClasses } from '../../api/checkins'
import { useApi } from '../../api/useApi'
import { Card, PageHead, Select, Status, Tag } from '../../components/ui'
import { date, month } from '../../format'
import { useReadOnly } from '../../auth/ViewContext'

export default function Checkins() {
  const readOnly = useReadOnly()
  const { data, error } = useApi(listCheckins, 'checkins', 2000)
  const { data: classes } = useApi(listClasses, 'classes')
  const [params, setParams] = useSearchParams()
  const classId = params.get('class') ?? ''
  const when = params.get('month') ?? ''
  const months = [...new Set(data?.map(({ checkin }) => month(checkin.created_at)))]
  if (when && !months.includes(when)) months.push(when)
  const shown = data?.filter(({ checkin, classroom }) =>
    (!classId || String(classroom.id) === classId) && (!when || month(checkin.created_at) === when))
  const filter = (key: string) => (value: string) => setParams((p) => {
    if (value) p.set(key, value)
    else p.delete(key)
    return p
  }, { replace: true })
  return (
    <>
      <PageHead title="Check-ins" source={!readOnly && <Link className="button primary" to="/checkins/new">New check-in</Link>}>
        Ask your class 12 questions and see how the answers compare with students around the world.
      </PageHead>
      {!data || !shown ? <Status error={error} /> : !data.length ? (
        <Card title="No check-ins yet"><p className="muted">{readOnly ? 'This teacher hasn’t created one.' : 'Create one, share the link with your class, and the results appear here as students answer.'}</p></Card>
      ) : (
        <Card title={classId || when ? `${shown.length} of ${data.length}` : `${data.length} in total`}>
          <div className="filters">
            <Select label="Month" value={when} onChange={filter('month')}
              options={[['', 'All months'], ...months.map((m): [string, string] => [m, m])]} />
            <Select label="Class" value={classId} onChange={filter('class')}
              options={[['', 'All classes'], ...(classes ?? []).map((c): [string, string] => [String(c.id), c.name])]} />
          </div>
          {!shown.length ? <p className="muted">No check-ins match these filters.</p> : <div className="scroll"><table>
          <thead><tr><th>Check-in</th><th>Class</th><th>Status</th><th className="num">Answers</th><th className="num">Created</th></tr></thead>
          <tbody>{shown.map(({ checkin, classroom, received }) => (
            <tr key={checkin.id}>
              <td><Link to={`/checkins/${checkin.id}`}>{checkin.title}</Link></td>
              <td>{classroom.name}</td>
              <td><Tag kind={checkin.status} /></td>
              <td className="num">{received} of {classroom.size}</td>
              <td className="num">{date(checkin.created_at)}</td>
            </tr>
          ))}</tbody>
          </table></div>}
        </Card>
      )}
    </>
  )
}
