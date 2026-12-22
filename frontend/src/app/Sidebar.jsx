import { Activity, BookOpen, FolderOpen, GraduationCap, Layers3, MessageSquare, RefreshCw, Search, Settings } from 'lucide-react';

export const courseSections = [
  ['classes', 'Classes', MessageSquare],
  ['library', 'Wiki library', BookOpen],
  ['search', 'Search wiki', Search],
  ['reviews', 'Reviews', RefreshCw],
  ['settings', 'Course settings', Settings],
];

export function Sidebar({ current, course }) {
  const items = course && courseSections.map(([id, label, Icon]) => {
    const active = current.section === id ||
      (['chat', 'class', 'topic'].includes(current.section) && id === (current.classId === 'review' ? 'reviews' : 'classes'));
    return <a key={id} href={`#${course.id}/${id}`} className={`nav-item ${active ? 'nav-active' : ''}`} aria-current={active ? 'page' : undefined}>
      <Icon className="size-4 shrink-0" aria-hidden="true" /> {label}
    </a>;
  });
  return <aside className="flex flex-col border-b border-line bg-white p-4 sm:p-5 lg:sticky lg:top-0 lg:h-dvh lg:overflow-y-auto lg:border-r lg:border-b-0">
    <a href="#" className="mb-4 flex w-fit items-center gap-3 lg:mb-9" aria-label="Learn Something home">
      <span className="grid size-10 place-items-center rounded-xl bg-accent text-white shadow-sm"><GraduationCap className="size-6" aria-hidden="true" /></span>
      <span className="text-lg font-bold tracking-tight">Learn Something</span>
    </a>
    <nav className="flex flex-1 flex-col gap-3" aria-label="Main navigation">
      <div className="grid grid-cols-2 gap-1 lg:flex lg:flex-col">
        <a href="#" className={`nav-item ${current.section === 'courses' ? 'nav-active' : ''}`} aria-current={current.section === 'courses' ? 'page' : undefined}>
          <Layers3 className="size-4 shrink-0" aria-hidden="true" /> Courses
        </a>
        <a href="#storage" className={`nav-item ${current.section === 'storage' ? 'nav-active' : ''}`} aria-current={current.section === 'storage' ? 'page' : undefined}>
          <FolderOpen className="size-4 shrink-0" aria-hidden="true" /> Storage
        </a>
        <a href="#models" className={`nav-item lg:hidden ${current.section === 'models' ? 'nav-active' : ''}`} aria-current={current.section === 'models' ? 'page' : undefined}>
          <Activity className="size-4 shrink-0" aria-hidden="true" /> Models &amp; logs
        </a>
      </div>
      {course && <div className="border-t border-line pt-3">
        <p className="mb-2 truncate px-2 text-xs font-semibold text-muted" title={course.name}>{course.name}</p>
        <div className="flex flex-wrap gap-1 lg:flex-col">{items}</div>
      </div>}
      <a href="#models" className={`nav-item mt-auto hidden lg:flex ${current.section === 'models' ? 'nav-active' : ''}`} aria-current={current.section === 'models' ? 'page' : undefined}>
        <Activity className="size-4 shrink-0" aria-hidden="true" /> Models &amp; logs
      </a>
    </nav>
  </aside>;
}
