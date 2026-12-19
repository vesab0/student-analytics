import { Link } from 'react-router-dom'
import { listCheckins } from '../../api/checkins'
import { useApi } from '../../api/useApi'
import { Card, PageHead, Status, Tag } from '../../components/ui'
import { date } from '../../format'
import { useReadOnly } from '../../auth/ViewContext'

export default function Checkins() {
  const readOnly = useReadOnly()
  const { data, error } = useApi(listCheckins, 'checkins', 2000)
  return (
    <>
      <PageHead title="Check-ins" source={!readOnly && <Link className="button primary" to="/checkins/new">New check-in</Link>}>
        Ask your class 12 questions and see how the answers compare with students around the world.
      </PageHead>
      {!data ? <Status error={error} /> : !data.length ? (
        <Card title="No check-ins yet"><p className="muted">{readOnly ? 'This teacher hasn’t created one.' : 'Create one, share the link with your class, and the results appear here as students answer.'}</p></Card>
      ) : (
        <Card title={`${data.length} in total`}><div className="scroll"><table>
          <thead><tr><th>Check-in</th><th>Class</th><th>Status</th><th className="num">Answers</th><th className="num">Created</th></tr></thead>
          <tbody>{data.map(({ checkin, classroom, received }) => (
            <tr key={checkin.id}>
              <td><Link to={`/checkins/${checkin.id}`}>{checkin.title}</Link></td>
              <td>{classroom.name}</td>
              <td><Tag kind={checkin.status} /></td>
              <td className="num">{received} of {classroom.size}</td>
              <td className="num">{date(checkin.created_at)}</td>
            </tr>
          ))}</tbody>
        </table></div></Card>
      )}
    </>
  )
}
