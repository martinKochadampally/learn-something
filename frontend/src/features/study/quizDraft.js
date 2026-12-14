export function draftStorageKey(courseId, chatId, quizId) {
  return `learn-something:quiz:${courseId}:${chatId}:${quizId}`;
}

export function loadDraft(key) {
  try {
    return JSON.parse(window.localStorage.getItem(key)) || {};
  } catch {
    return {};
  }
}

export function storeDraft(key, answers) {
  try {
    if (answers) window.localStorage.setItem(key, JSON.stringify(answers));
    else window.localStorage.removeItem(key);
  } catch {
    // The current dialog remains usable if browser storage is unavailable.
  }
}
