let selection = { documentId: null, entryId: null, year: null, framework: null };
const validId = id => typeof id === "string" && /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(id);
export function clearFocus() { selection = { documentId: null, entryId: null, year: null, framework: null }; }
export function focusDocument(id) { if (!validId(id)) return; if (selection.documentId !== id) { clearFocus(); selection.documentId = id; } }
export function focusEntry(entry, framework = null) {
    if (!entry || !validId(entry.id) || !validId(entry.document_id)) return;
    focusDocument(entry.document_id);
    selection.entryId = entry.id;
    selection.year = /^\d{4}-/.test(entry.booking_date) ? Number(entry.booking_date.slice(0,4)) : null;
    selection.framework = framework === "SKR03" || framework === "SKR04" ? framework : null;
}
export function getFocus() { return { ...selection }; }
export function goTo(name) {
    const target = Array.from(document.querySelectorAll("#navigation [data-view]")).find(button => button.dataset.view === name);
    if (target) target.click();
}
window.addEventListener("session-expired", clearFocus);
window.addEventListener("pagehide", clearFocus);
