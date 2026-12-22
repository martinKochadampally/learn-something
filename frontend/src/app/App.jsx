import { lazy, Suspense, useEffect, useState } from 'react';
import { ChevronRight, Upload } from 'lucide-react';
import { Button, Empty, Loading, Pending } from '../components/Status';
import { ClassTopics } from '../features/courses/ClassTopics';
import { Classes } from '../features/courses/Classes';
import { CourseHome } from '../features/courses/CourseHome';
import { ImportDialog, LinkDialog } from '../features/imports/ImportDialogs';
import { Chat } from '../features/reviews/Chat';
import { Reviews } from '../features/reviews/Reviews';
import { CourseSettings, Models, StudyFile } from '../features/settings/Settings';
import { StorageSettings, StorageSetup } from '../features/settings/Storage';
import { Library, PageDialog, SearchWiki } from '../features/wiki/Library';
import { useOperation } from '../hooks/operations';
import { navigate, route } from './routes';
import { courseSections, Sidebar } from './Sidebar';

const TopicChat = lazy(() => import('../features/study/TopicChat').then(module => ({ default: module.TopicChat })));

export function App() {
  const storage = useOperation('storage.status');
  const reload = storage.reload;

  useEffect(() => {
    window.addEventListener('storage-unavailable', reload);
    return () => window.removeEventListener('storage-unavailable', reload);
  }, [reload]);

  if (storage.data?.ready) return <StudyApp storage={storage.data} />;
  if (storage.data) return <StorageSetup storage={storage.data} update={storage.setData} />;
  return <main className="mx-auto max-w-xl p-6"><Pending state={storage}>{() => null}</Pending></main>;
}

function StudyApp({ storage }) {
  const [current, setCurrent] = useState(route);
  const [dialog, setDialog] = useState(null);
  const [notice, setNotice] = useState('');
  const [libraryVersion, setLibraryVersion] = useState(0);
  const courses = useOperation('course.list');
  const status = useOperation('status');
  const refreshModels = status.reload;
  const chatModel = status.data?.chat ?? status.data?.secondary;
  const course = courses.data?.courses.find(item => item.id === current.course);
  const close = () => setDialog(null);
  const openPage = page => setDialog({ type: 'page', page });
  const openUpload = () => setDialog({ type: 'upload' });
  const openFile = kind => setDialog({ type: 'file', kind });
  const openChat = id => navigate(course.id, 'chat', id);
  const openClass = id => navigate(course.id, id === 'legacy' ? 'chat' : 'class', id);
  const section = id => navigate(course.id, id);

  useEffect(() => {
    const change = () => {
      setCurrent(route());
      setDialog(null);
      setNotice('');
      window.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', change);
    return () => window.removeEventListener('hashchange', change);
  }, []);

  useEffect(() => {
    if (current.section === 'models') refreshModels();
  }, [current.section, refreshModels]);

  function updateCourse(updated) {
    const records = courses.data?.courses || [];
    const sorted = [...records.filter(item => item.id !== updated.id), updated];
    sorted.sort((left, right) => left.name.localeCompare(right.name, undefined, { sensitivity: 'base' }));
    courses.setData({ courses: sorted });
  }

  function enterCourse(created) {
    updateCourse(created);
    close();
    navigate(created.id, 'classes');
  }

  const sectionName = { chat: 'Chat', class: 'Topics', topic: 'Topic chat' }[current.section] ??
    courseSections.find(([id]) => id === current.section)?.[1];
  let content;
  if (current.section === 'models') {
    content = <Models status={status} />;
  } else if (current.section === 'storage') {
    content = <StorageSettings storage={storage} />;
  } else if (current.course && !courses.data) {
    content = <Pending state={courses}>{() => null}</Pending>;
  } else if (current.course && !course) {
    content = <Empty title="Course unavailable" action={<a href="#" className="button button-primary">Return to courses</a>} />;
  } else if (course) {
    switch (current.section) {
      case 'chat':
        content = <Chat key={`${course.id}/${current.classId}`} course={course} classId={current.classId}
          back={() => {
            if (current.classId === 'review') section('reviews');
            else if (current.classId === 'legacy') section('classes');
            else openClass(current.classId);
          }}
          openPage={openPage} model={chatModel} />;
        break;
      case 'class':
        content = <ClassTopics key={`${course.id}/${current.classId}/${libraryVersion}`} course={course}
          classId={current.classId} back={() => section('classes')}
          openTopic={id => navigate(course.id, 'topic', current.classId, id)} openHistory={() => openChat(current.classId)} />;
        break;
      case 'topic':
        content = current.topicId
          ? <Suspense fallback={<Loading>Opening topic…</Loading>}>
            <TopicChat key={`${course.id}/${current.classId}/${current.topicId}`} course={course}
              classId={current.classId} topicId={current.topicId}
              back={() => openClass(current.classId)} openPage={openPage} model={chatModel} />
          </Suspense>
          : <Empty title="Topic unavailable" action={<Button onClick={() => openClass(current.classId)}>Back to class</Button>} />;
        break;
      case 'library':
        content = <Library key={libraryVersion} course={course} openPage={openPage} openUpload={openUpload} />;
        break;
      case 'search':
        content = <SearchWiki course={course} openPage={openPage} model={status.data?.secondary} />;
        break;
      case 'reviews':
        content = <Reviews course={course} openChat={openChat} />;
        break;
      case 'settings':
        content = <CourseSettings course={course} updateCourse={updateCourse} openFile={openFile} />;
        break;
      default:
        content = <Classes course={course} openClass={openClass} openReviews={() => section('reviews')} />;
    }
  } else {
    content = <CourseHome state={courses} create={() => setDialog({ type: 'new' })} link={() => setDialog({ type: 'link' })} />;
  }

  return <div className="min-h-dvh lg:grid lg:grid-cols-[15rem_minmax(0,1fr)]">
    <Sidebar current={current} course={course} />
    <div className="min-w-0">
      <header className="flex min-h-17 flex-wrap items-center justify-between gap-2 border-b border-line bg-white px-4 py-3 sm:px-7 lg:px-9">
        <nav className="flex flex-wrap items-center gap-2 text-sm" aria-label="Breadcrumb">
          <a href="#" className={current.section === 'courses' ? 'font-semibold' : 'text-link'}>Courses</a>
          {course && <>
            <ChevronRight className="size-3 text-muted" aria-hidden="true" />
            <a href={`#${course.id}/classes`} className="max-w-56 truncate font-medium">{course.name}</a>
            {sectionName && current.section !== 'classes' && <><ChevronRight className="size-3 text-muted" aria-hidden="true" /><span>{sectionName}</span></>}
          </>}
          {current.section === 'models' && <><ChevronRight className="size-3 text-muted" aria-hidden="true" /><span>Models &amp; logs</span></>}
          {current.section === 'storage' && <><ChevronRight className="size-3 text-muted" aria-hidden="true" /><span>Storage</span></>}
        </nav>
        {course && <div className="flex flex-wrap gap-2">
          {current.section === 'chat' && current.classId && <Button variant="ghost" onClick={() => openFile('prompt')}>Teaching strategy</Button>}
          {current.section !== 'library' && <Button onClick={openUpload}><Upload className="size-4" /> Upload material</Button>}
        </div>}
      </header>
      <main className="mx-auto w-full max-w-6xl px-4 pt-6 pb-12 sm:px-7 sm:pt-8 lg:px-9" id="main-content">
        {notice && <p role="status" className="mb-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</p>}
        <div key={[current.course, current.section, current.classId, current.topicId].join('/')}>{content}</div>
      </main>
    </div>
    {dialog?.type === 'new' && <ImportDialog close={close} complete={enterCourse} model={status.data?.primary} />}
    {dialog?.type === 'link' && <LinkDialog close={close} complete={enterCourse} />}
    {course && dialog?.type === 'upload' && <ImportDialog course={course} close={close} model={status.data?.primary} complete={() => {
      close();
      setLibraryVersion(version => version + 1);
      setNotice('Material added to the course wiki.');
    }} />}
    {course && dialog?.type === 'page' && <PageDialog key={dialog.page} course={course} page={dialog.page} openPage={openPage} close={close} />}
    {course && dialog?.type === 'file' && <StudyFile kind={dialog.kind} course={course} classId={current.classId} close={close} />}
  </div>;
}
