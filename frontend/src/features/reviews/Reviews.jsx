import { dateLabel } from '../../utils/dateLabel';
import { RefreshCw } from 'lucide-react';
import { operation } from '../../api/client';
import { Button, Empty, Failure, Heading, Loading, Pending } from '../../components/Status';
import { useAction, useOperation } from '../../hooks/operations';

export function Reviews({ course, openChat }) {
  const state = useOperation('review.list', { course_id: course.id });
  const action = useAction();
  const due = state.data?.reviews.filter(item => item.ready).length || 0;
  return <>
    <Heading title="Reviews" description={due ? `${due} concept${due === 1 ? ' is' : 's are'} due for practice.` : 'Revisit concepts on your course’s study schedule.'}>
      <Button onClick={() => openChat('review')}>Open review chat</Button>
      <Button variant="primary" disabled={!due || !!action.busy} onClick={() => action.run('Preparing review…', async () => {
        const result = await operation('review.start', { course_id: course.id });
        if (result.latest?.status === 'no_review') {
          state.reload();
          throw new Error('No concepts are due for review.');
        }
        openChat('review');
      })}><RefreshCw className="size-4" /> Start next review</Button>
    </Heading>
    <div className="space-y-4">
      <Failure error={action.error} />
      {action.busy && <Loading>{action.busy}</Loading>}
      <Pending state={state}>{data => data.reviews.length ? <ul className="surface divide-y divide-line">
        {data.reviews.map((item, index) => <li className="flex items-center gap-3 px-4 py-3" key={index}>
          <span className="flex-1 font-medium">{item.concept}</span>
          <span className={item.ready ? 'badge' : 'text-sm text-muted'}>{item.ready ? 'Due' : dateLabel(item.due)}</span>
        </li>)}
      </ul> : <Empty icon={RefreshCw} title="Your review queue is empty">Concepts appear here as you practice in class.</Empty>}</Pending>
    </div>
  </>;
}
