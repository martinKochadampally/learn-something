import { dateLabel } from '../../utils/dateLabel';
import { ArrowRight, BookOpen, Link2, Plus } from 'lucide-react';
import { Button, Empty, Pending } from '../../components/Status';

export function CourseHome({ state, create, link }) {
  return <>
    <section className="hero">
      <div className="relative z-10 max-w-lg">
        <h1 className="text-3xl font-bold tracking-tight sm:text-5xl">Your courses</h1>
        <p className="mt-3 max-w-sm text-sm leading-6 text-indigo-100 sm:text-base">Bring your lectures together in a searchable wiki, then study with a tutor that cites your material.</p>
        <div className="mt-6 flex flex-wrap gap-2">
          <Button variant="white" onClick={create}><Plus className="size-4" /> New course</Button>
          <Button variant="glass" onClick={link}><Link2 className="size-4" /> Link existing wiki</Button>
        </div>
      </div>
      <div className="hero-art" aria-hidden="true">
        <div className="hero-orbit" />
        <div className="hero-card hero-card-back" />
        <div className="hero-card hero-card-front">
          <span><BookOpen className="size-7" strokeWidth={1.5} /></span>
          <i /><i /><i />
        </div>
      </div>
    </section>
    <section className="mt-8 space-y-4" aria-labelledby="library-title">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="library-title" className="text-xl font-bold tracking-tight">Course library</h2>
        {state.data && <span className="text-sm text-muted">{state.data.courses.length} {state.data.courses.length === 1 ? 'course' : 'courses'}</span>}
      </div>
      <Pending state={state}>{data => data.courses.length ? <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {data.courses.map((course, index) => <a key={course.id} href={`#${course.id}/classes`}
          className="surface group flex min-h-40 flex-col items-start gap-3 p-5 transition hover:border-accent/45 hover:shadow-md">
          <span className={`icon-tile ${['', 'tile-teal', 'tile-amber'][index % 3]}`}><BookOpen className="size-5" aria-hidden="true" /></span>
          <h3 className="min-w-0 break-words text-base font-semibold group-hover:text-accent">{course.name}</h3>
          <span className="mt-auto flex w-full items-center justify-between gap-2 text-xs text-muted">
            {course.updated_at ? `Updated ${dateLabel(course.updated_at)}` : 'Open course'} <ArrowRight className="size-4 shrink-0 text-accent" aria-hidden="true" />
          </span>
        </a>)}
      </div> : <Empty icon={BookOpen} title="No courses yet">Upload your first lecture or link a wiki you already use.</Empty>}</Pending>
    </section>
  </>;
}
