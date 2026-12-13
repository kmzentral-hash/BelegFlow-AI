
import { api, hasSession } from "./api.js";
import { createKnowledgeSources } from "./knowledge_sources.js";

function element(tag, className = "", text = "") {
    const node = document.createElement(tag);

    node.className = className;
    node.textContent = text;

    return node;
}

function button(label, handler, className = "button secondary") {
    const node = element("button", className, label);

    node.type = "button";
    node.addEventListener("click", handler);

    return node;
}

export async function renderAssistant(
    container,
    isCurrent = () => true
) {
    if (!hasSession()) {
        return;
    }

    let currentSession = null;
    let busy = false;

    const layout = element("section", "assistant-layout");

    const sidebar = element("aside", "assistant-sessions");

    const sessionList = element("div", "assistant-session-list");

    const chat = element("section", "assistant-chat");

    const header = element("header", "assistant-header");

    header.append(
        element("strong", "", "BelegFlow Assistent"),
        element(
            "small",
            "muted",
            "Lokale KI / Gemma 4 / Ollama"
        )
    );

    const messages = element("div", "assistant-messages");

    messages.setAttribute("role", "log");
    messages.setAttribute("aria-live", "polite");

    const status = element("p", "muted", "");

    status.setAttribute("role", "status");

    const form = element("form", "assistant-composer");

    const input = document.createElement("textarea");

    input.placeholder = "Stelle eine Frage zu deinen Dokumenten ...";
    input.rows = 3;
    input.maxLength = 4000;

    input.setAttribute(
        "aria-label",
        "Nachricht an BelegFlow AI"
    );

    const submit = element(
        "button",
        "button primary",
        "Senden"
    );

    submit.type = "submit";

    function active() {
        return isCurrent() && hasSession();
    }

    function sessionId(record) {
        const id = record.id || record.session_id;

        if (
            typeof id !== "string" ||
            !/^[0-9a-f-]{36}$/i.test(id)
        ) {
            throw new Error("Invalid session ID");
        }

        return id;
    }

    function addMessage(role, content, sources = []) {
        if (!active()) {
            return;
        }

        const bubble = element(
            "article",
            `assistant-message ${
                role === "user" ? "user" : "assistant"
            }`
        );

        bubble.append(
            element(
                "small",
                "assistant-role",
                role === "user" ? "DU" : "BELEGFLOW AI"
            ),
            element(
                "div",
                "assistant-message-text",
                String(content || "")
            )
        );

        if (Array.isArray(sources) && sources.length) {
            const references = element(
                "details",
                "assistant-references"
            );

            references.append(
                element(
                    "summary",
                    "",
                    `${sources.length} Quellen`
                )
            );

            for (const source of sources) {
                if (typeof source === "string") {
                    references.append(
                        element("p", "", source)
                    );
                    continue;
                }

                if (!source || typeof source !== "object") {
                    continue;
                }

                const item = element(
                    "div", "assistant-reference"
                );

                item.append(
                    element(
                        "strong",
                        "",
                        String(
                            source.filename ||
                            source.title ||
                            source.source_id ||
                            source.document_id ||
                            "Quelle"
                        )
                    )
                );

                if (source.excerpt) {
                    item.append(
                        element(
                            "p",
                            "muted",
                            String(source.excerpt)
                        )
                    );
                }

                references.append(item);
            }

            bubble.append(references);
        }

        messages.append(bubble);

        messages.scrollTop = messages.scrollHeight;
    }

    function welcome() {
        messages.replaceChildren();

        addMessage(
            "assistant",
            "Willkommen bei BelegFlow AI.\n\n"
            + "Ich kann deine analysierten Dokumente durchsuchen, "
            + "Rechnungsinformationen zusammenfassen und "
            + "dich bei der Organisation deiner Finanzen "
            + "unterstützen.\n\n"
            + "Meine Antworten ersetzen keine fachliche "
            + "Steuerberatung."
        );
    }

    async function refreshSessions() {
        const response = await api("/api/v2/sessions");

        if (!active()) {
            return;
        }

        const sessions = Array.isArray(response)
            ? response
            : response.sessions;

        if (!Array.isArray(sessions)) {
            throw new Error(
                "Unerwartetes Chat-Sitzungsformat."
            );
        }

        sessionList.replaceChildren();

        for (const session of sessions) {
            const id = sessionId(session);

            const row = element(
                "div",
                "assistant-session-row"
            );

            if (id === currentSession) {
                row.classList.add("active");
            }

            const open = button(
                String(session.title || "Neuer Chat"),
                async () => {
                    if (busy) {
                        return;
                    }

                    busy = true;

                    try {
                        await loadSession(id);
                        await refreshSessions();
                    } catch (error) {
                        status.textContent = error.message;
                    } finally {
                        busy = false;
                    }
                },
                "assistant-session-button"
            );

            const remove = button(
                "Löschen",
                async () => {
                    if (busy || !active()) {
                        return;
                    }

                    if (!window.confirm(
                        "Dieses Gespräch dauerhaft löschen?"
                    )) {
                        return;
                    }

                    busy = true;

                    try {
                        await api(
                            `/api/v2/sessions/${id}`,
                            { method: "DELETE" }
                        );

                        if (!active()) {
                            return;
                        }

                        if (currentSession === id) {
                            currentSession = null;
                            welcome();
                        }

                        await refreshSessions();

                    } catch (error) {
                        status.textContent = error.message;
                    } finally {
                        busy = false;
                    }
                },
                "assistant-delete-button"
            );

            row.append(open, remove);
            sessionList.append(row);
        }
    }

    async function loadSession(id) {
        const response = await api(
            `/api/v2/sessions/${id}`
        );

        if (!active()) {
            return;
        }

        const history = Array.isArray(response)
            ? response
            : response.messages;

        if (!Array.isArray(history)) {
            throw new Error(
                "Unerwartetes Chat-Verlaufsformat."
            );
        }

        currentSession = id;

        messages.replaceChildren();

        for (const item of history) {
            if (item.role && item.content !== undefined) {
                addMessage(
                    item.role,
                    item.content,
                    item.sources
                );
            } else if (
                item.question !== undefined &&
                item.answer !== undefined
            ) {
                addMessage("user", item.question);

                addMessage(
                    "assistant",
                    item.answer,
                    item.sources
                );
            } else {
                status.textContent =
                    "Ein Chat-Eintrag hat ein unbekanntes Format.";
            }
        }
    }

    async function send(question) {
        if (busy || !active() || !question.trim()) {
            return;
        }

        busy = true;
        submit.disabled = true;
        input.disabled = true;

        status.textContent = "Lokale KI verarbeitet deine Anfrage ...";

        try {
            if (!currentSession) {
                const session = await api(
                    "/api/v2/sessions",
                    {
                        method: "POST",
                        body: JSON.stringify({
                            title: question.slice(0, 60)
                        })
                    }
                );

                if (!active()) {
                    return;
                }

                currentSession = sessionId(
                    session.session || session
                );
            }

            addMessage("user", question);

            const result = await api(
                "/api/v2/chat",
                {
                    method: "POST",
                    body: JSON.stringify({
                        question,
                        session_id: currentSession
                    })
                }
            );

            if (!active()) {
                return;
            }

            if (typeof result.answer !== "string") {
                throw new Error(
                    "Unerwartetes KI-Antwortformat."
                );
            }

            addMessage(
                "assistant",
                result.answer,
                result.sources
            );

            status.textContent = "";

            await refreshSessions();

        } catch (error) {
            if (active()) {
                status.textContent = error.message;
            }
        } finally {
            busy = false;
            submit.disabled = false;
            input.disabled = false;

            if (active()) {
                input.focus();
            }
        }
    }

    const newChat = button(
        "+ Neuer Chat",
        () => {
            if (busy) {
                return;
            }

            currentSession = null;

            status.textContent = "";
            welcome();

            void refreshSessions().catch(error => {
                status.textContent = error.message;
            });

            input.focus();
        },
        "button primary"
    );

    sidebar.append(
        newChat,
        element("small", "muted", "DEINE GESPRÄCHE"),
        sessionList
    );

    const suggestions = element(
        "div", "assistant-suggestions"
    );

    for (const question of [
        "Fasse meine analysierten Dokumente zusammen.",
        "Wie hoch sind meine erfassten Einnahmen und Ausgaben?",
        "Welche Informationen findest du in meinen Rechnungen?",
        "Welche Belege sollten noch geprüft werden?"
    ]) {
        suggestions.append(
            button(question, () => {
                input.value = question;
                input.focus();
            })
        );
    }

    form.append(input, submit);

    chat.append(
        header,
        messages,
        suggestions,
        status,
        form,
        element(
            "small",
            "assistant-disclaimer",
            "KI-Antworten können Fehler enthalten. "
            + "Finanz- und Steuerinformationen bitte prüfen."
        )
    );

    layout.append(sidebar, chat);

    container.append(layout, createKnowledgeSources(active));

    form.addEventListener("submit", event => {
        event.preventDefault();

        if (busy) {
            return;
        }

        const question = input.value.trim();

        if (question) {
            input.value = "";
            void send(question);
        }
    });

    input.addEventListener("keydown", event => {
        if (
            event.key === "Enter" &&
            !event.shiftKey &&
            !event.isComposing
        ) {
            event.preventDefault();
            form.requestSubmit();
        }
    });

    welcome();

    try {
        await refreshSessions();
    } catch (error) {
        status.textContent = error.message;
    }
}
