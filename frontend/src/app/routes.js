export function route() {
  const [course, section, classId, topic] = window.location.hash.slice(1).split('/').filter(Boolean);
  if (!course || course === 'models' || course === 'storage') return { section: course || 'courses' };
  let topicId;
  try {
    topicId = topic ? decodeURIComponent(topic) : undefined;
  } catch {
    topicId = undefined;
  }
  return { course, section: section || 'classes', classId, topicId };
}

export function navigate(course, section, classId, topicId) {
  window.location.hash = [course, section, classId, topicId && encodeURIComponent(topicId)].filter(Boolean).join('/');
}
