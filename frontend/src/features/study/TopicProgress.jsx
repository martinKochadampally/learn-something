import { Pending } from '../../components/Status';
import { Markdown } from '../../components/Markdown';
import { Modal } from '../../components/Modal';
import { useOperation } from '../../hooks/operations';

export function TopicProgress({ courseId, classId, chatId, close }) {
  const state = useOperation('topic.progress', { course_id: courseId, class_id: classId, chat_id: chatId });
  return <Modal title="Topic study plan and progress" close={close}>
    <Pending state={state}>{({ text }) => text
      ? <Markdown text={text} />
      : <p className="text-sm text-muted">No progress has been recorded for this topic yet.</p>}
    </Pending>
  </Modal>;
}
