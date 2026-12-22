let requestId = 0;

async function read(response) {
  const reply = await response.json().catch(() => null);
  if (reply?.error) {
    const error = new Error(reply.error.message);
    error.code = reply.error.code;
    if (error.code === 'storage_unavailable') window.dispatchEvent(new Event('storage-unavailable'));
    throw error;
  }
  if (!response.ok || !reply?.result) {
    throw new Error('The local study server is unavailable. Check that it is running and try again.');
  }
  return reply.result;
}

export async function operation(op, params = {}, signal) {
  return read(await fetch('/api/operation', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id: ++requestId, op, params }),
    signal,
  }));
}

export async function upload(file, courseId) {
  const query = courseId ? '?' + new URLSearchParams({ course_id: courseId }) : '';
  return read(await fetch('/api/upload' + query, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream', 'X-File-Name': encodeURIComponent(file.name) },
    body: file,
  }));
}

export function sourceUrl(courseId, path) {
  const [file, location] = path.split('#', 2);
  const url = '/api/source?' + new URLSearchParams({ course_id: courseId, path: file });
  return location?.startsWith('page=') ? url + '#' + location : url;
}
