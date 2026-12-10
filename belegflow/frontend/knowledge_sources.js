
import { api } from "./api.js";

const path = "/api/v2/knowledge-sources";
const validId = value => /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(value);

function node(tag, text = "") {
    const value = document.createElement(tag);
    value.textContent = text;
    return value;
}

function field(form, label, name, type, limit) {
    const wrapper = node("label", label);
    const input = node(type === "textarea" ? "textarea" : "input");
    if (type !== "textarea") input.type = type;
    else input.rows = 6;
    if (limit) input.maxLength = limit;
    input.name = name;
    input.required = true;
    wrapper.append(input);
    form.append(wrapper);
}

function button(label, type = "button") {
    const value = node("button", label);
    value.type = type;
    value.className = "button secondary";
    return value;
}

export function createKnowledgeSources(active) {
    const panel = node("details");
    panel.className = "assistant-knowledge panel";
    panel.append(
        node("summary", "Lokale Fachquellen"),
        node("p", "Manuell geprüfte Textauszüge können im Assistenten als Quellen dienen. BelegFlow lädt keine Website herunter und prüft keine rechtliche Gültigkeit.")
    );

    const status = node("p");
    status.setAttribute("role", "status");

    const form = node("form");
    field(form, "Titel", "title", "text", 250);
    field(form, "Quellenadresse (offizielle HTTPS-Seite)", "source_url", "url", 2048);
    field(form, "Kategorie", "category", "text", 100);
    field(form, "Stand des Auszugs", "reference_date", "date");
    field(form, "Hinweis zu Nutzungsrechten", "rights_note", "text", 1000);
    field(form, "Textauszug (max. 6.000 Zeichen)", "content", "textarea", 6000);
    const add = button("Als ungeprüften Entwurf speichern", "submit");
    form.append(add);

    const listLabel = node("label", "Gespeicherte Quellen");
    const list = node("select");
    listLabel.append(list);
    const reload = button("Quellen neu laden");
    const metadata = node("p");
    const preview = node("pre");
    preview.hidden = true;
    const reviewLabel = node("label", "Text, Stand und Nutzungsrechte geprüft");
    const confirmed = node("input");
    confirmed.type = "checkbox";
    reviewLabel.prepend(confirmed);
    const review = button("Quelle für den Assistenten freigeben");

    let opened = false;
    let busy = false;
    let selected = null;

    function sync() {
        for (const control of form.elements) control.disabled = busy;
        list.disabled = busy;
        reload.disabled = busy;
        confirmed.disabled = busy;
        reviewLabel.hidden = !selected || selected.reviewed;
        review.hidden = reviewLabel.hidden;
        review.disabled = busy || !confirmed.checked;
    }

    async function show(id) {
        selected = null;
        confirmed.checked = false;
        metadata.textContent = "";
        preview.textContent = "";
        preview.hidden = true;
        if (!validId(id)) return;
        const result = await api(path + "/" + id);
        if (!active()) return;
        selected = result;
        metadata.textContent = [
            result.reviewed ? "Freigegeben" : "Ungeprüft",
            result.reference_date, result.source_url, result.rights_note,
        ].join(" · ");
        preview.textContent = result.content;
        preview.hidden = false;
    }

    async function refresh(id = list.value) {
        const response = await api(path);
        if (!active()) return;
        const empty = node("option", "Quelle auswählen");
        empty.value = "";
        list.replaceChildren(empty);
        for (const source of response.sources || []) {
            if (!validId(source.id)) continue;
            const option = node("option", source.title + (source.reviewed ? " (freigegeben)" : " (ungeprüft)"));
            option.value = source.id;
            list.append(option);
        }
        list.value = id;
        await show(list.value);
    }

    async function sendReview(id, payload) {
        for (const delay of [0, 300, 600, 1000]) {
            if (delay) await new Promise(resolve => setTimeout(resolve, delay));
            if (!active()) return;
            try {
                await api(path + "/" + id + "/review", { method: "POST", body: JSON.stringify(payload) });
                return;
            } catch (error) {
                if (error.status !== 409 || delay === 1000) throw error;
            }
        }
    }

    async function run(task) {
        if (busy || !active()) return;
        busy = true;
        status.textContent = "";
        sync();
        try {
            await task();
        } catch (error) {
            if (active()) status.textContent = error.message;
        } finally {
            busy = false;
            if (active()) sync();
        }
    }

    panel.addEventListener("toggle", () => {
        if (panel.open && !opened) {
            opened = true;
            void run(() => refresh(""));
        }
    });
    reload.addEventListener("click", () => void run(() => refresh()));
    list.addEventListener("change", () => void run(() => show(list.value)));
    confirmed.addEventListener("change", sync);

    form.addEventListener("submit", event => {
        event.preventDefault();
        const payload = Object.fromEntries(new FormData(form));
        void run(async () => {
            const result = await api(path, { method: "POST", body: JSON.stringify(payload) });
            if (!active()) return;
            form.reset();
            await refresh(result.id);
            status.textContent = result.duplicate ? "Diese Fassung ist bereits gespeichert." : "Entwurf gespeichert. Bitte separat prüfen und freigeben.";
        });
    });

    review.addEventListener("click", () => {
        if (!selected || !confirmed.checked || !validId(selected.id)) return;
        const id = selected.id;
        const payload = { content_hash: selected.content_hash, confirmed: true };
        void run(async () => {
            status.textContent = "Die lokale KI indexiert die Quelle. Dafür wird Ollama benötigt.";
            await sendReview(id, payload);
            if (!active()) return;
            await refresh(id);
            status.textContent = "Quelle freigegeben und lokal durchsuchbar.";
        });
    });

    panel.append(form, listLabel, reload, metadata, preview, reviewLabel, review, status);
    sync();
    return panel;
}
