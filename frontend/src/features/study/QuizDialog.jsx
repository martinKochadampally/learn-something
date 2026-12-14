import { useEffect, useState } from 'react';
import { loadDraft, storeDraft } from './quizDraft';
import { Clock3 } from 'lucide-react';
import { Button, Failure, Loading } from '../../components/Status';
import { Markdown } from '../../components/Markdown';
import { Modal } from '../../components/Modal';

function timerText(seconds) {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, '0')}`;
}

function QuizTimer({ seconds, deadline, clockOffset }) {
  const [remaining, setRemaining] = useState(seconds);

  useEffect(() => {
    const end = Date.parse(deadline);
    if (!Number.isFinite(end)) return;
    const update = () => setRemaining(Math.max(0, Math.ceil((end - Date.now() - clockOffset) / 1000)));
    update();
    const timer = window.setInterval(update, 500);
    return () => window.clearInterval(timer);
  }, [deadline, clockOffset]);

  return remaining === 0
    ? <p role="status" className="font-semibold text-amber-800">Extra time</p>
    : <p role="timer" className="inline-flex items-center gap-2 text-sm font-semibold tabular-nums">
      <Clock3 className="size-4" aria-hidden="true" /> {timerText(remaining)} remaining
    </p>;
}

export function QuizDialog({ quiz, clockOffset, draftKey, close, start, submit, busy, error }) {
  const [draft, setDraft] = useState(() => ({ ...quiz.draft, ...loadDraft(draftKey) }));
  const answers = quiz.submitted ? (quiz.draft ?? {}) : draft;
  const ready = quiz.questions.every(question => answers[question.id]?.trim());

  function update(id, value) {
    const next = { ...draft, [id]: value };
    setDraft(next);
    storeDraft(draftKey, next);
  }

  return <Modal title="Topic quiz" close={close} busy={busy}>
    {!quiz.started_at ? <>
      <p className="text-sm">You have <strong>{timerText(quiz.duration_seconds)}</strong> for {quiz.questions.length === 1 ? '1 question' : `${quiz.questions.length} questions`}. You can finish in extra time if the timer runs out.</p>
      <Failure error={error} />
      {busy && <Loading>{busy}</Loading>}
      <Button variant="primary" onClick={start} disabled={!!busy}>Start timer</Button>
    </> : <form className="space-y-4" onSubmit={event => {
      event.preventDefault();
      if (ready && !busy) submit(answers);
    }}>
      {!quiz.submitted && <div className="sticky top-[68px] z-10 rounded-lg border border-line bg-page px-3 py-2">
        <QuizTimer seconds={quiz.duration_seconds} deadline={quiz.deadline} clockOffset={clockOffset} />
      </div>}
      {quiz.submitted && <p className="text-sm text-muted">Your answers are saved. You can resume grading from here.</p>}
      {quiz.questions.map((question, index) => <fieldset key={question.id} className="space-y-2 rounded-xl border border-line p-3"
        disabled={!!busy || quiz.submitted}>
        <legend className="max-w-full px-1 text-sm font-semibold">Question {index + 1}</legend>
        {question.recall_topic && <p className="text-xs font-semibold text-accent">Recall · {question.recall_topic}</p>}
        <div id={`question-${index}`}><Markdown text={question.prompt} /></div>
        {question.type === 'multiple_choice'
          ? <div className="space-y-2" role="radiogroup" aria-labelledby={`question-${index}`}>
            {question.choices.map((choice, optionIndex) => <label key={optionIndex} className="flex items-start gap-2 rounded-lg border border-line p-2">
              <input type="radio" name={question.id} value={choice} checked={answers[question.id] === choice}
                onChange={() => update(question.id, choice)} className="mt-0.5 size-4 shrink-0 accent-accent" />
              <span>{choice}</span>
            </label>)}
          </div>
          : <textarea rows={3} maxLength={2000} aria-labelledby={`question-${index}`} value={answers[question.id] ?? ''}
              onChange={event => update(question.id, event.target.value)} />}
      </fieldset>)}
      <Failure error={error} />
      {busy && <Loading>{busy}</Loading>}
      <Button type="submit" variant="primary" disabled={!ready || !!busy}>
        {quiz.submitted ? 'Resume grading' : 'Submit answers'}
      </Button>
    </form>}
  </Modal>;
}
