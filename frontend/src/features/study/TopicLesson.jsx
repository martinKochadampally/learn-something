import { useId } from 'react';
import { TopicMarkdown } from '../../components/TopicMarkdown';
import { topicLessonBlocks } from './topicLessonBlocks';

const cellClasses = {
  default: 'border-line bg-white text-ink',
  active: 'border-indigo-300 bg-indigo-100 text-indigo-950',
  eliminated: 'border-line bg-page text-muted',
  result: 'border-emerald-300 bg-emerald-100 text-emerald-950',
};
const cellLabels = { active: 'Active', eliminated: 'Eliminated', result: 'Result' };
const phaseColors = ['bg-indigo-600', 'bg-teal-600', 'bg-blue-600', 'bg-violet-600', 'bg-rose-600', 'bg-amber-600'];

function AlgorithmTrace({ trace }) {
  const titleId = useId();
  const columnCount = Math.max(1, ...trace.steps.map(step => step.cells.length));
  const gridTemplateColumns = `repeat(${columnCount}, minmax(4.25rem, 1fr))`;

  return <figure className="space-y-3 rounded-xl border border-line bg-page p-3 sm:p-4">
    <figcaption className="space-y-1">
      <p id={titleId} className="text-sm font-semibold">{trace.title}</p>
      {trace.caption && <p className="text-sm text-muted">{trace.caption}</p>}
    </figcaption>
    <div role="region" aria-labelledby={titleId} tabIndex={0} className="overflow-x-auto rounded-md pb-1">
      <ol className="space-y-3" role="list" style={{ minWidth: `${columnCount * 4.25 + (columnCount - 1) * 0.375}rem` }}>
        {trace.steps.map((step, stepIndex) => <li className="space-y-1.5" key={stepIndex}>
          <p className="text-sm font-medium">{step.label}</p>
          {step.cells.length === 0 ? <p className="text-sm text-muted">Empty</p> : <ul className="grid gap-1.5" role="list" style={{ gridTemplateColumns }}>
            {step.cells.map(({ value, state }, cellIndex) => <li
              className={`flex min-h-12 min-w-0 flex-col items-center justify-center rounded-md border px-1 py-1.5 text-center text-sm font-semibold [overflow-wrap:anywhere] ${cellClasses[state]}`}
              key={cellIndex}
            >
              {state === 'eliminated' ? <del>{value}</del> : <span>{value}</span>}
              {cellLabels[state] && <span className="text-xs leading-4">{cellLabels[state]}</span>}
            </li>)}
          </ul>}
        </li>)}
      </ol>
    </div>
    <p className="text-sm font-medium">{trace.outcome}</p>
  </figure>;
}

function TimedBreakdown({ timing }) {
  const total = timing.phases.reduce((sum, phase) => sum + phase.minutes, 0);
  return <figure className="space-y-3 rounded-xl border border-line bg-page p-3 sm:p-4">
    <figcaption className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
      <p className="text-sm font-semibold">{timing.title}</p>
      <p className="text-sm tabular-nums text-muted">{total} {total === 1 ? 'minute' : 'minutes'}</p>
    </figcaption>
    <div aria-hidden="true" className="flex h-3 gap-1">
      {timing.phases.map((phase, index) => <div
        className={`min-w-0 rounded ${phaseColors[index % phaseColors.length]}`}
        key={index}
        style={{ flexGrow: phase.minutes, flexBasis: 0 }}
      />)}
    </div>
    <ul className="space-y-2 text-sm" role="list">
      {timing.phases.map((phase, index) => <li className="flex items-baseline gap-2" key={index}>
        <span aria-hidden="true" className={`size-2 shrink-0 rounded-full ${phaseColors[index % phaseColors.length]}`} />
        <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">{phase.label}</span>
        <span className="shrink-0 tabular-nums text-muted">{phase.minutes} min</span>
      </li>)}
    </ul>
  </figure>;
}

export function TopicLesson({ entry }) {
  const blocks = topicLessonBlocks(entry.text);
  const showTrace = entry.trace && blocks.filter(block => block.type === 'trace').length === 1;
  const showTiming = entry.timing && blocks.filter(block => block.type === 'timing').length === 1;

  return blocks.map((block, index) => {
    if (block.type === 'trace') return showTrace && <AlgorithmTrace key={index} trace={entry.trace} />;
    if (block.type === 'timing') return showTiming && <TimedBreakdown key={index} timing={entry.timing} />;
    return <TopicMarkdown key={index} text={block.text} />;
  });
}
