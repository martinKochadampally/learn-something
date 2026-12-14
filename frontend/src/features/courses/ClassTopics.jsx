import { BackButton } from '../../components/BackButton';
import { Completed } from '../study/CompletionBadge';
import { BookOpen, History } from 'lucide-react';
import { Button, Empty, Heading, Pending } from '../../components/Status';
import { useOperation } from '../../hooks/operations';

export function ClassTopics({ course, classId, back, openTopic, openHistory }) {
  const state = useOperation('topic.list', { course_id: course.id, class_id: classId });
  return <>
    <BackButton onClick={back}>Classes</BackButton>
    <Pending state={state}>{data => {
      const completed = data.topics.filter(topic => topic.status === 'completed').length;
      return <>
        <Heading title={data.class_name} description={course.name}>
          {data.has_history && <Button onClick={openHistory}><History className="size-4" /> Conversation history</Button>}
        </Heading>
        {data.topics.length ? <section className="space-y-3" aria-labelledby="class-topics">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="class-topics" className="text-lg font-semibold">Topics</h2>
            <p className="text-sm text-muted">{completed} of {data.topics.length} completed</p>
          </div>
          <div className="surface divide-y divide-line">
            {data.topics.map(topic => <button key={topic.wiki_page_id} type="button" className="list-row"
              onClick={() => openTopic(topic.wiki_page_id)}>
              <span className="icon-tile"><BookOpen className="size-4" aria-hidden="true" /></span>
              <span className="min-w-0 flex-1 break-words font-semibold">{topic.title}</span>
              {topic.status === 'completed'
                ? <Completed />
                : <span className="shrink-0 text-xs font-semibold text-accent">{topic.status === 'not_started' ? 'Start' : 'Resume'}</span>}
            </button>)}
          </div>
        </section> : <Empty title="No topics yet">Upload material to add topics to the course wiki.</Empty>}
      </>;
    }}</Pending>
  </>;
}
