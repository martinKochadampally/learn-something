import { useMemo, useRef, useState } from 'react';
import { BackButton } from '../../components/BackButton';
import { Completed } from './CompletionBadge';
import { QuizDialog } from './QuizDialog';
import { draftStorageKey, storeDraft } from './quizDraft';
import { TopicProgress } from './TopicProgress';
import { TopicLesson } from './TopicLesson';
import { BookOpen, Bot, ClipboardList, FileText } from 'lucide-react';
import { operation } from '../../api/client';
import { Button, Failure, Heading, Loading, Pending } from '../../components/Status';
import { Markdown } from '../../components/Markdown';
import { useAction, useOperation } from '../../hooks/operations';

function TopicFeedback({ feedback }) {
  if (!feedback?.length) return null;
  return <section className="surface space-y-2 p-4" aria-labelledby="quiz-feedback">
    <h2 id="quiz-feedback" className="font-semibold">Latest quiz feedback</h2>
    <ul className="divide-y divide-line">
      {feedback.map(item => <li key={item.question_id} className="space-y-1 py-2 text-sm">
        {item.recall_topic && <p className="text-xs font-semibold text-accent">Recall · {item.recall_topic}</p>}
        <p className="font-medium">{item.prompt}</p>
        <p className={item.correct ? 'text-emerald-800' : 'text-amber-800'}>{item.correct ? 'Correct' : 'Needs practice'}</p>
        <Markdown text={item.feedback} />
      </li>)}
    </ul>
  </section>;
}

export function TopicChat({ course, classId, topicId, back, openPage, model }) {
  const openParams = { course_id: course.id, class_id: classId, wiki_page_id: topicId };
  const state = useOperation('topic.open', openParams);
  const action = useAction();
  const [dialog, setDialog] = useState(null);
  const activity = useRef(null);
  const serverNow = state.data?.server_now;
  const clockOffset = useMemo(() => {
    const serverTime = Date.parse(serverNow);
    return Number.isFinite(serverTime) ? serverTime - Date.now() : 0;
  }, [serverNow]);

  function quizAction(op, data, answers) {
    const { chat_id, quiz } = data;
    const params = { course_id: course.id, class_id: classId, chat_id, quiz_id: quiz.id };
    const submitting = op === 'topic.quiz.submit';
    action.run(submitting ? 'Grading answers…' : 'Starting quiz…', async () => {
      let result;
      try {
        result = await operation(op, submitting ? { ...params, answers } : params);
      } catch (error) {
        // A failed grading request may have saved the answers before the failure.
        try {
          state.setData(await operation('topic.open', openParams));
        } catch {
          // Keep the current draft and display the original error.
        }
        throw error;
      }
      if (submitting) {
        storeDraft(draftStorageKey(course.id, chat_id, quiz.id), null);
        setDialog(null);
        requestAnimationFrame(() => activity.current?.scrollIntoView({ block: 'nearest' }));
      }
      state.setData(result);
    });
  }

  return <>
    <BackButton onClick={back}>Class topics</BackButton>
    {!state.data && !state.error && <Loading>Opening topic and preparing the study plan…</Loading>}
    {(state.data || state.error) && <Pending state={state}>{data => {
      const { quiz } = data;
      const complete = data.status === 'completed';
      return <>
        <Heading title={data.title || data.topic} description={course.name}>
          {data.wiki_path && <Button onClick={() => openPage(data.wiki_path)}><BookOpen className="size-4" /> Wiki page</Button>}
          <Button onClick={() => setDialog('progress')}><FileText className="size-4" /> Study plan and progress</Button>
        </Heading>
        <div className="space-y-4">
          {data.entries.map((entry, index) => entry.role === 'student'
            ? <p key={index} className="ml-auto w-fit max-w-[88%] whitespace-pre-wrap rounded-xl bg-tint px-4 py-3 text-sm [overflow-wrap:anywhere]">{entry.text}</p>
            : <div key={index} className="flex items-start gap-2 sm:gap-3">
              <span className="icon-tile mt-1 size-8 sm:size-9"><Bot className="size-4" aria-hidden="true" /></span>
              <article className="surface min-w-0 flex-1 space-y-2 p-3 sm:p-5">
                <p className="text-xs font-semibold text-accent">Tutor</p>
                <TopicLesson entry={entry} />
              </article>
            </div>)}
          <TopicFeedback feedback={data.feedback} />
          <section ref={activity} className="surface space-y-3 p-4" aria-label="Topic chat status">
            {complete ? <div role="status" className="flex flex-wrap items-center gap-3">
              <Completed /><p className="text-sm">You’ve demonstrated mastery of this topic.</p>
            </div> : quiz && <>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <label className="min-w-40 flex-1">
                  Message tutor
                  <textarea rows={2} disabled placeholder="The tutor continues after this quiz." />
                </label>
                <Button variant="primary" onClick={() => { action.setError(null); setDialog('quiz'); }}>
                  <ClipboardList className="size-4" /> {quiz.submitted ? 'Review submitted answers' : quiz.started_at ? 'Resume quiz' : 'Take quiz'}
                </Button>
              </div>
              {model?.hosted && <p className="text-xs text-muted">Quiz answers are sent to {model.provider} / {model.model}.</p>}
            </>}
            {dialog !== 'quiz' && <Failure error={action.error} />}
          </section>
        </div>
        {dialog === 'quiz' && quiz && <QuizDialog key={quiz.id} quiz={quiz} clockOffset={clockOffset}
          draftKey={draftStorageKey(course.id, data.chat_id, quiz.id)}
          close={() => setDialog(null)} busy={action.busy} error={action.error}
          start={() => quizAction('topic.quiz.start', data)} submit={answers => quizAction('topic.quiz.submit', data, answers)} />}
        {dialog === 'progress' && <TopicProgress courseId={course.id} classId={classId} chatId={data.chat_id} close={() => setDialog(null)} />}
      </>;
    }}</Pending>}
  </>;
}
