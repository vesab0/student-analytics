import { listCheckins, listPlans } from '../../api/checkins'
import { useApi } from '../../api/useApi'
import { PlanList } from '../../components/PlanList'
import { Card, PageHead, Status } from '../../components/ui'
import { META } from '../../demo/pisa'

export default function Plans() {
  const { data, error, reload } = useApi(async () => ({ plans: await listPlans(), checkins: await listCheckins() }), 'all-plans')
  return (
    <>
      <PageHead title="Action plans">What you decided to do after a check-in. Add new ones from the check-in’s page.</PageHead>
      {!data ? <Status error={error} /> : (
        <Card title={`${data.plans.filter((p) => p.plan.status === 'open').length} open`}>
          <PlanList rows={data.plans} showCheckin onChange={reload}
            topicsOf={(id) => data.checkins.find((c) => c.checkin.id === id)!.checkin.questions.map((q) => [q, META[q].measure])} />
        </Card>
      )}
    </>
  )
}
