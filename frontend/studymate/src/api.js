const API = "/api";
export const APPI = "/api";
async function handle(res) {
  if (res.ok) return res.json();
  let msg = `Request failed (${res.status})`, dup = null;
  try {
    const data = await res.json();
    if (typeof data.detail === "string") msg = data.detail;
    else if (Array.isArray(data.detail)) msg = data.detail.map((d) => d.msg).join("; ");
    else if (data.detail && data.detail.message) { msg = data.detail.message; dup = data.detail; }
  } catch {}
  const err = new Error(msg);
  if (dup) err.duplicate = dup;
  throw err;
}

export const listBooks = () => fetch(`${API}/books`).then(handle);

export function uploadBook(file, title, pageOffset) {
  const form = new FormData();
  form.append("file", file);
  form.append("title", title);
  form.append("page_offset", String(pageOffset));
  return fetch(`${API}/books`, { method: "POST", body: form }).then(handle);
}

export const generate = (payload) =>
  fetch(`${API}/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then(handle);

export function extractText(file) {
  const form = new FormData();
  form.append("file", file);
  return fetch(`${API}/ocr`, { method: "POST", body: form }).then(handle);
}

export const listDocuments = () => fetch(`${API}/documents`).then(handle);
export const getDocument = (id) => fetch(`${API}/documents/${id}`).then(handle);
export const deleteDocument = (id) =>
  fetch(`${API}/documents/${id}`, { method: "DELETE" }).then(handle);

export const getSession = (docId) => fetch(`${API}/documents/${docId}/session`).then(handle);
export const startSession = (docId, mode) =>
  fetch(`${API}/documents/${docId}/session?mode=${mode}`, { method: "POST" }).then(handle);
export const extendSession = (id) =>
  fetch(`${API}/sessions/${id}/extend`, { method: "POST" }).then(handle);
export const finishSession = (id) =>
  fetch(`${API}/sessions/${id}/finish`, { method: "POST" }).then(handle);
export const getRating = () => fetch(`${API}/rating`).then(handle);

export const setSessionMode = (id, mode) =>
  fetch(`${API}/sessions/${id}/mode?mode=${mode}`, { method: "POST" }).then(handle);

export const listBackgrounds = () => fetch(`${API}/backgrounds`).then(handle);
export function addBackgrounds(files) {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  return fetch(`${API}/backgrounds`, { method: "POST", body: form }).then(handle);
}
export const deleteBackground = (name) =>
  fetch(`${API}/backgrounds/${name}`, { method: "DELETE" }).then(handle);


export const listQuestions = (q = "") =>
  fetch(`${API}/questions?q=${encodeURIComponent(q)}`).then(handle);
export function addQuestion({ file, text, correct, difficulty }) {
  const form = new FormData();
  if (file) form.append("file", file);
  form.append("text", text);
  form.append("correct", correct);
  form.append("difficulty", String(difficulty));
  return fetch(`${API}/questions`, { method: "POST", body: form }).then(handle);
}
export const deleteQuestion = (id) =>
  fetch(`${API}/questions/${id}`, { method: "DELETE" }).then(handle);

export const getTodayExam = () => fetch(`${API}/exams/today`).then(handle);
export const getExamHistory = () => fetch(`${API}/exams/history`).then(handle);
export const getExam = (id) => fetch(`${API}/exams/${id}`).then(handle);
export const startExam = (id) =>
  fetch(`${API}/exams/${id}/start`, { method: "POST" }).then(handle);
export const answerExam = (id, position, choice) =>
  fetch(`${API}/exams/${id}/answer`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ position, choice }),
  }).then(handle);
export const submitExam = (id) =>
  fetch(`${API}/exams/${id}/submit`, { method: "POST" }).then(handle);

export function listQuestionsBeta({ q = "", topic = "", tags = [], match = "all", page = 1, size = 20 } = {}) {
  const p = new URLSearchParams({ q, topic, tags: tags.join(","), match, page, size });
  return fetch(`${API}/beta/questions?${p}`).then(handle);
}
export const getBetaTags = () => fetch(`${API}/beta/questions/tags`).then(handle);
export const getBetaTopics = () => fetch(`${API}/beta/questions/topics`).then(handle);
export const editQuestionBeta = (id, body) =>
  fetch(`${API}/beta/questions/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then(handle);

export function parseQuestionBeta(file, reader = "ocr") {
  const form = new FormData();
  form.append("file", file);
  return fetch(`${API}/beta/questions/parse?reader=${reader}`,
               { method: "POST", body: form }).then(handle);
}
export const addQuestionBeta = (payload) =>
  fetch(`${API}/beta/questions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then(handle);

  export function uploadDrafts(files, reader) {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  return fetch(`${API}/beta/drafts?reader=${reader}`, { method: "POST", body: form }).then(handle);
}
export const listDrafts = () => fetch(`${API}/beta/drafts`).then(handle);
export const deleteDraft = (id) =>
  fetch(`${API}/beta/drafts/${id}`, { method: "DELETE" }).then(handle);
export const retryDraft = (id) =>
  fetch(`${API}/beta/drafts/${id}/retry`, { method: "POST" }).then(handle);
export const saveDraft = (id, payload) =>
  fetch(`${API}/beta/drafts/${id}/save`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then(handle);

export function uploadFigure(qid, blob) {
  const form = new FormData();
  form.append("file", blob, "figure.jpg");
  return fetch(`${API}/beta/questions/${qid}/figure`, { method: "POST", body: form }).then(handle);
}
export const deleteFigure = (qid) =>
  fetch(`${API}/beta/questions/${qid}/figure`, { method: "DELETE" }).then(handle);
export const getGenerateStatus = () => fetch(`${API}/generate/status`).then(handle);

export const deleteBook = (id) =>
  fetch(`${API}/books/${id}`, { method: "DELETE" }).then(handle);

export const generateWide = (payload) =>
  fetch(`${API}/generate/wide`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then(handle);

export const getDocumentsPage = (page, size = 10) =>
  fetch(`${API}/documents/page?page=${page}&size=${size}`).then(handle);

export const getUpcomingExams = () => fetch(`${API}/exams/upcoming`).then(handle);

export const getFairness = () => fetch(`${API}/exams/fairness`).then(handle);