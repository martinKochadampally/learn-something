import { useEffect, useRef, useState } from 'react';
import { Citations, Warnings } from '../wiki/Citations';
import { ArrowLeft, ArrowUp, BookOpen, Bot } from 'lucide-react';
import { operation } from '../../api/client';
import { Button, Empty, Failure, Heading, Loading, Pending } from '../../components/Status';
import { Markdown } from '../../components/Markdown';
import { useAction, useOperation } from '../../hooks/operations';

function TutorTurn({ turn, courseId, openPage, onChoice }) {
  return <div className="flex items-start gap-2 sm:gap-3">
    <span className="icon-tile mt-1 size-8 shrink-0 sm:size-9"><Bot className="size-4" aria-hidden="true" /></span>
    <article className="min-w-0 flex-1 space-y-3 rounded-xl border border-line bg-white p-3 sm:p-5">
      <p className="text-xs font-semibold text-accent">Tutor</p>
      {turn.topic && <h2 className="font-semibold">{turn.topic}</h2>}
      {turn.blocks?.map((block, index) => <div key={index}>
        <Markdown text={block.text} />
        {!!block.ids?.length && <p className="text-xs font-medium text-accent">{block.ids.map(id => '[' + id + ']').join(' ')}</p>}
      </div>)}
      {turn.assessment === 'demonstrated' && <p className="font-medium text-emerald-800">Assessment · Demonstrated</p>}
      {turn.assessment === 'needs_practice' && <p className="font-medium text-amber-800">Assessment · Needs practice</p>}
      {turn.next_step && <p className="text-sm text-muted">Next step · {turn.next_step}</p>}
      <Markdown text={turn.question} />
      {!!turn.choices?.length && <ol className="space-y-2">
        {turn.choices.map((choice, index) => {
          const letter = String.fromCharCode(65 + index);
          return <li key={index}>
            {onChoice
              ? <Button onClick={() => onChoice(letter)} className="w-full justify-start text-left"><b>{letter}.</b> {choice}</Button>
              : <span className="text-sm"><b>{letter}.</b> {choice}</span>}
          </li>;
        })}
      </ol>}
      <Citations entries={turn.citations} courseId={courseId} openPage={openPage} />
      <Warnings result={turn} />
    </article>
  </div>;
}

export function Chat({ course, classId, back, openPage, model }) {
  const review = classId === 'review';
  const params = { course_id: course.id, class_id: classId };
  const state = useOperation('chat.open', params);
  const classes = useOperation('class.list', { course_id: course.id });
  const action = useAction();
  const [draft, setDraft] = useState('');
  const [needsReload, setNeedsReload] = useState(false);
  const composer = useRef(null);
  const bottom = useRef(null);
  const latest = state.data?.latest;
  const entries = state.data?.entries || [];
  const name = review ? 'Course review' : classes.data?.classes.find(item => item.id === classId)?.name || 'Class chat';

  useEffect(() => {
    if (state.data && !state.data.prepended) bottom.current?.scrollIntoView({ block: 'nearest' });
  }, [state.data]);

  function submit() {
    if (!draft.trim() || !state.data || needsReload) return;
    action.run('Waiting for tutor…', async () => {
      try {
        const result = await operation('chat.turn', {
          ...params, text: draft.trim(), expected_cursor: state.data.cursor,
        });
        setDraft('');
        state.setData(result);
      } catch (error) {
        if (!error.code || ['conflict', 'reload_required'].includes(error.code)) setNeedsReload(true);
        throw error;
      }
    });
  }

  function older() {
    action.run('Loading older messages…', async () => {
      const result = await operation('chat.open', { ...params, before: state.data.next_before });
      state.setData({ ...state.data, entries: [...result.entries, ...entries], next_before: result.next_before, prepended: true });
    });
  }

  return <>
    <button type="button" onClick={back} className="text-link mb-4 inline-flex items-center gap-2 text-sm"><ArrowLeft className="size-4" /> {review ? 'Review queue' : classId === 'legacy' ? 'Classes' : 'Class topics'}</button>
    <Heading title={name} description={review ? course.name : 'Conversation history'} />
    <Pending state={state}>{data => <div className="space-y-4">
      {data.next_before != null && <Button onClick={older} disabled={!!action.busy}>Load older messages</Button>}
      <div className="space-y-4">
        {entries.map((entry, index) => entry.role === 'student'
          ? <div className="ml-auto w-fit max-w-[88%] whitespace-pre-wrap rounded-xl bg-tint px-4 py-3 text-sm [overflow-wrap:anywhere]" key={index}>{entry.text}</div>
          : <TutorTurn key={index} turn={entry.turn} courseId={course.id} openPage={openPage}
              onChoice={review && index === entries.length - 1 && !action.busy && !needsReload ? letter => { setDraft(letter); composer.current?.focus(); } : undefined} />)}
        {!entries.length && <Empty icon={BookOpen} title={review ? 'No active review' : 'No conversation history'}>
          {review && 'Start a due review from the review queue.'}
        </Empty>}
        <div ref={bottom} />
      </div>
      <Failure error={action.error} retry={needsReload ? () => { state.reload(); setNeedsReload(false); action.setError(null); } : undefined} />
      {action.busy && <Loading>{action.busy}</Loading>}
      {review && latest?.status === 'lesson' && <form className="surface space-y-2 p-3" onSubmit={event => { event.preventDefault(); submit(); }}>
        <label>Message tutor
          <textarea ref={composer} rows={2} value={draft} onChange={event => setDraft(event.target.value)}
            placeholder="Write a reply or ask for a hint…"
            onKeyDown={event => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                if (!action.busy) submit();
              }
            }} />
        </label>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs text-muted">{model?.hosted ? `Sends chat context to ${model.provider} / ${model.model}` : 'Shift + Enter for a new line'}</span>
          <Button type="submit" variant="primary" disabled={!draft.trim() || !!action.busy || needsReload}><ArrowUp className="size-4" /> Send</Button>
        </div>
      </form>}
    </div>}</Pending>
  </>;
}
