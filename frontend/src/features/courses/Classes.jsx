import { GraduationCap, MessageSquare, Plus, RefreshCw } from 'lucide-react';
import { operation } from '../../api/client';
import { Button, Empty, Failure, Heading, Loading, Pending } from '../../components/Status';
import { useAction, useOperation } from '../../hooks/operations';

export function Classes({ course, openClass, openReviews }) {
  const state = useOperation('class.list', { course_id: course.id });
  const action = useAction();
  const create = () => action.run('Creating class…', async () => {
    const result = await operation('class.create', { course_id: course.id });
    openClass(result.class.id);
  });

  return <>
    <Heading title={course.name} description="Choose a class to study its wiki topics.">
      <Button onClick={openReviews}><RefreshCw className="size-4" /> Reviews {state.data?.due > 0 && <span className="badge">{state.data.due} due</span>}</Button>
      <Button onClick={create} variant="primary" disabled={!!action.busy}><Plus className="size-4" /> New class</Button>
    </Heading>
    <div className="space-y-4">
      <Failure error={action.error} />
      {action.busy && <Loading>{action.busy}</Loading>}
      <Pending state={state}>{data => <>
        <h2 className="text-lg font-semibold">Classes</h2>
        {data.classes.length ? <div className="surface divide-y divide-line">
          {data.classes.map(item => <button key={item.id} type="button" className="list-row" onClick={() => openClass(item.id)}>
            <span className="icon-tile"><MessageSquare className="size-4" /></span>
            <span className="min-w-0 flex-1 break-words font-semibold">{item.name}</span>
            <span className="text-xs font-medium text-accent">{item.id === 'legacy' ? 'Open history' : 'Open class'}</span>
          </button>)}
        </div> : <Empty icon={GraduationCap} title="No classes yet">Start a class to study a topic with your tutor.</Empty>}
      </>}</Pending>
    </div>
  </>;
}
