import { focusDocument, focusEntry, getFocus, goTo } from "./flow_context.js";
import {
    api,
    hasSession,
    listDocuments
} from "./api.js";

function el(tag, cls = "", text = "") {
    const node = document.createElement(tag);
    node.className = cls;
    node.textContent = text;
    return node;
}

function btn(text, handler, primary = false) {
    const node = el(
        "button",
        primary ? "button primary" : "button secondary",
        text
    );

    node.type = "button";
    node.addEventListener("click", handler);
    return node;
}

function input(type = "text", value = "") {
    const node = document.createElement("input");

    node.type = type;
    node.value = value;

    return node;
}

function select(options) {
    const node = document.createElement("select");

    for (const [value, label] of options) {
        const option = el("option", "", label);
        option.value = value;
        node.append(option);
    }

    return node;
}

function field(label, node) {
    const wrapper = el("label", "accounting-field");

    wrapper.append(
        el("span", "", label),
        node
    );

    return wrapper;
}

function arrayFrom(data, key) {
    const result = Array.isArray(data)
        ? data
        : data[key];

    if (!Array.isArray(result)) {
        throw new Error(
            `Unbekanntes Antwortformat: ${key}`
        );
    }

    return result;
}

function confirmation(label) {
    const node = input("checkbox");
    node.required = true;

    const wrapper = el(
        "label",
        "accounting-confirmation"
    );

    wrapper.append(
        node,
        el("span", "", label)
    );

    return [wrapper, node];
}

export async function renderAccounting(
    container,
    isCurrent = () => true
) {
    if (!hasSession()) {
        return;
    }

    let busy = false;
    let accounts = [];
    let entries = [];
    let documents = [];

    function active() {
        return isCurrent() && hasSession();
    }

    const status = el("p", "muted", "");
    status.setAttribute("role", "status");

    const contextPanel = el(
        "section",
        "accounting-panel"
    );

    const framework = select([
        ["SKR03", "SKR03"],
        ["SKR04", "SKR04"]
    ]);

    const year = input(
        "number",
        String(new Date().getFullYear())
    );

    year.min = "2000";
    year.max = "2100";
    year.step = "1";

    function context() {
        const value = Number(year.value);

        if (
            !Number.isInteger(value) ||
            value < 2000 ||
            value > 2100
        ) {
            throw new Error("Ungültiges Wirtschaftsjahr.");
        }

        return {
            framework: framework.value,
            fiscal_year: value
        };
    }

    function query() {
        return new URLSearchParams(context()).toString();
    }

    async function run(operation) {
        if (busy || !active()) {
            return;
        }

        busy = true;
        status.textContent = "";

        const controls = Array.from(
            container.querySelectorAll(
                "input, select, button, textarea"
            )
        );

        const previous = controls.map(
            control => control.disabled
        );

        controls.forEach(control => {
            control.disabled = true;
        });

        try {
            await operation();
        } catch (error) {
            if (active()) {
                status.textContent = error.message;
            }
        } finally {
            busy = false;

            controls.forEach((control, index) => {
                control.disabled = previous[index];
            });
        }
    }

    contextPanel.append(
        el("h3", "", "Kontenrahmen"),
        field("Kontenrahmen", framework),
        field("Wirtschaftsjahr", year),
        btn(
            "Konten laden",
            () => run(async () => {
                await refreshAccounts();
                refreshEntryOptions();
                clearAssignment();
            }),
            true
        )
    );

    const accountPanel = el(
        "section",
        "accounting-panel"
    );

    accountPanel.append(
        el("h3", "", "Sachkonten verwalten"),
        el(
            "p",
            "muted",
            "Nur geprüfte Konten aus einer nachvollziehbaren Quelle erfassen."
        )
    );

    const accountForm = el(
        "form",
        "accounting-form"
    );

    const accountNumber = input("text");

    accountNumber.required = true;
    accountNumber.pattern = "[0-9]{4,8}";
    accountNumber.maxLength = 8;
    accountNumber.inputMode = "numeric";

    const accountName = input("text");

    accountName.required = true;
    accountName.maxLength = 200;

    const accountDirection = select([
        ["expense", "Ausgaben"],
        ["income", "Einnahmen"],
        ["both", "Beide"]
    ]);

    const sourceUrl = input("url");
    sourceUrl.required = true;

    const rightsNote = input("text");
    rightsNote.required = true;
    rightsNote.maxLength = 500;

    const [
        accountConfirmation,
        accountConfirmed
    ] = confirmation(
        "Ich habe Konto, Quelle und Nutzungsrechte geprüft."
    );

    const accountSubmit = el(
        "button",
        "button primary",
        "Sachkonto speichern"
    );

    accountSubmit.type = "submit";

    const accountGrid = el(
        "div",
        "accounting-grid"
    );

    accountGrid.append(
        field("Kontonummer", accountNumber),
        field("Kontobezeichnung", accountName),
        field("Richtung", accountDirection),
        field("Quellen-URL", sourceUrl),
        field("Quellen- und Lizenzvermerk", rightsNote)
    );

    accountForm.append(
        accountGrid,
        accountConfirmation,
        accountSubmit
    );

    const accountList = el(
        "div", "accounting-list"
    );

    accountPanel.append(
        accountForm,
        el("h3", "", "Vorhandene Sachkonten"),
        accountList
    );

    const assignmentPanel = el(
        "section",
        "accounting-panel"
    );

    assignmentPanel.append(
        el("h3", "", "Finanzeintrag kontieren")
    );

    const entrySelect = select([
        ["", "Finanzeintrag auswählen"]
    ]);

    const suggestions = el(
        "div", "accounting-suggestions"
    );

    const accountSelect = select([
        ["", "Sachkonto auswählen"]
    ]);

    accountSelect.required = true;

    const reviewNote = document.createElement(
        "textarea"
    );

    reviewNote.required = true;
    reviewNote.maxLength = 1000;
    reviewNote.rows = 3;

    const [
        assignmentConfirmation,
        assignmentConfirmed
    ] = confirmation(
        "Ich bestätige diese fachliche Kontenzuordnung."
    );

    const assignmentForm = el(
        "form",
        "accounting-form"
    );

    const assignSubmit = el(
        "button",
        "button primary",
        "Kontierung freigeben"
    );

    assignSubmit.type = "submit";

    const historyPanel = el(
        "details",
        "accounting-panel"
    );

    const historyData = el(
        "pre",
        "accounting-history"
    );

    historyPanel.append(
        el("summary", "", "Kontierungshistorie"),
        historyData
    );

    function clearAssignment() {
        suggestions.replaceChildren();

        accountSelect.replaceChildren();

        const placeholder = el(
            "option", "", "Sachkonto auswählen"
        );

        placeholder.value = "";

        accountSelect.append(placeholder);

        reviewNote.value = "";
        assignmentConfirmed.checked = false;

        historyData.textContent = "";
    }

    function entryLabel(entry) {
        const name = documents.find(
            doc => doc.id === entry.document_id
        )?.filename || entry.document_id;

        return [
            name,
            entry.direction === "income"
                ? "Einnahme"
                : "Ausgabe",
            entry.gross_amount + " EUR"
        ].join(" / ");
    }

    function refreshEntryOptions() {
        entrySelect.replaceChildren();

        const placeholder = el(
            "option", "", "Finanzeintrag auswählen"
        );

        placeholder.value = "";
        entrySelect.append(placeholder);

        const fiscalYear = context().fiscal_year;

        for (const entry of entries) {
            if (
                entry.status === "cancelled" ||
                entry.review_current !== true ||
                String(entry.booking_date).slice(0,4)
                    !== String(fiscalYear)
            ) {
                continue;
            }

            const option = el(
                "option", "", entryLabel(entry)
            );

            option.value = entry.id;
            entrySelect.append(option);
        }
    }

    function selectedEntry() {
        const entry = entries.find(
            item => item.id === entrySelect.value
        );

        if (!entry) {
            throw new Error(
                "Bitte einen Finanzeintrag auswählen."
            );
        }

        return entry;
    }

    function refreshAccountOptions() {
        accountSelect.replaceChildren();

        const placeholder = el(
            "option", "", "Sachkonto auswählen"
        );

        placeholder.value = "";
        accountSelect.append(placeholder);

        if (!entrySelect.value) {
            return;
        }

        const entry = selectedEntry();

        for (const account of accounts) {
            if (
                account.direction !== "both" &&
                account.direction !== entry.direction
            ) {
                continue;
            }

            const option = el(
                "option",
                "",
                `${account.account_number} - ${account.account_name}`
            );

            option.value = String(
                account.account_number
            );

            accountSelect.append(option);
        }
    }

    async function refreshAccounts() {
        const data = await api(
            `/api/v2/accounting/accounts?${query()}`
        );

        if (!active()) {
            return;
        }

        accounts = arrayFrom(data, "accounts");

        accountList.replaceChildren();

        if (!accounts.length) {
            accountList.append(
                el(
                    "p",
                    "muted",
                    "Noch keine Sachkonten registriert."
                )
            );
        }

        for (const account of accounts) {
            const row = el(
                "article",
                "accounting-account"
            );

            row.append(
                el(
                    "strong",
                    "",
                    String(account.account_number)
                ),
                el(
                    "span",
                    "",
                    String(account.account_name)
                ),
                el(
                    "small",
                    "muted",
                    String(account.source_url || "")
                )
            );

            accountList.append(row);
        }
    }

    async function loadSuggestions() {
        const entry = selectedEntry();

        const data = await api(
            `/api/v2/accounting/entries/${entry.id}/suggestions?${query()}`
        );

        if (!active()) {
            return;
        }

        const records = arrayFrom(
            data,
            "suggestions"
        );

        suggestions.replaceChildren();

        refreshAccountOptions();

        if (!records.length) {
            suggestions.append(
                el(
                    "p",
                    "muted",
                    "Noch keine passende bestätigte Kontierungsregel vorhanden."
                )
            );

            return;
        }

        for (const suggestion of records) {
            const item = el(
                "article",
                "accounting-suggestion"
            );

            item.append(
                el(
                    "small",
                    "accounting-kicker",
                    "GELERNTER VORSCHLAG"
                ),
                el(
                    "strong",
                    "",
                    `${suggestion.account_number} - ${suggestion.account_name}`
                ),
                el(
                    "small",
                    "muted",
                    `${suggestion.confirmations || 0} bisherige Bestätigungen`
                ),
                btn(
                    "Konto übernehmen",
                    () => {
                        accountSelect.value = String(
                            suggestion.account_number
                        );

                        assignmentConfirmed.checked = false;
                    }
                )
            );

            suggestions.append(item);
        }
    }

    accountForm.addEventListener(
        "submit",
        event => {
            event.preventDefault();

            if (!accountConfirmed.checked) {
                return;
            }

            void run(async () => {
                const source = new URL(sourceUrl.value);

                if (source.protocol !== "https:") {
                    throw new Error(
                        "Bitte eine HTTPS-Quellenadresse verwenden."
                    );
                }

                await api(
                    "/api/v2/accounting/accounts",
                    {
                        method: "POST",
                        body: JSON.stringify({
                            ...context(),
                            account_number: accountNumber.value.trim(),
                            account_name: accountName.value.trim(),
                            direction: accountDirection.value,
                            source_url: sourceUrl.value.trim(),
                            rights_note: rightsNote.value.trim(),
                            confirmed: true
                        })
                    }
                );

                accountConfirmed.checked = false;

                await refreshAccounts();
                refreshAccountOptions();

                status.textContent =
                    "Sachkonto gespeichert.";
            });
        }
    );

    const loadButton = btn(
        "Kontierungsvorschläge laden",
        () => run(loadSuggestions),
        true
    );

    entrySelect.addEventListener(
        "change",
        () => {
            clearAssignment();
            refreshAccountOptions();
        }
    );

    for (const control of [framework, year]) {
        control.addEventListener("change", () => {
            accounts = [];
            accountList.replaceChildren();
            refreshEntryOptions();
            clearAssignment();

            status.textContent =
                "Bitte Konten für den neuen Zeitraum laden.";
        });
    }

    assignmentForm.addEventListener(
        "input",
        event => {
            if (event.target !== assignmentConfirmed) {
                assignmentConfirmed.checked = false;
            }
        }
    );

    assignmentForm.addEventListener(
        "submit",
        event => {
            event.preventDefault();

            if (
                !assignmentConfirmed.checked ||
                !reviewNote.value.trim()
            ) {
                return;
            }

            void run(async () => {
                const entry = selectedEntry();

                const result = await api(
                    `/api/v2/accounting/entries/${entry.id}/assign`,
                    {
                        method: "POST",
                        body: JSON.stringify({
                            ...context(),
                            account_number: accountSelect.value,
                            review_note: reviewNote.value.trim(),
                            confirmed: true
                        })
                    }
                );

                assignmentConfirmed.checked = false;

                historyData.textContent =
                    JSON.stringify(result, null, 2);

                historyPanel.open = true;

                focusEntry(entry, context().framework);
                status.textContent =
                    "Kontenzuordnung gespeichert. "
                    + "Noch keine endgültige Buchung.";
            });
        }
    );

    const historyButton = btn(
        "Historie laden",
        () => run(async () => {
            const entry = selectedEntry();

            const result = await api(
                `/api/v2/accounting/entries/${entry.id}/history`
            );

            historyData.textContent =
                JSON.stringify(result, null, 2);

            historyPanel.open = true;
        })
    );

    const exportButton = btn("Weiter zur Buchungsvorbereitung", () => {
        if (!active() || !entrySelect.value) return;
        focusEntry(selectedEntry(), context().framework);
        goTo("export");
    });
    assignmentForm.append(
        field("Sachkonto", accountSelect),
        field("Prüfvermerk", reviewNote),
        assignmentConfirmation,
        assignSubmit,
        historyButton, exportButton
    );

    assignmentPanel.append(
        field("Finanzeintrag", entrySelect),
        loadButton,
        suggestions,
        assignmentForm
    );

    container.append(
        status,
        contextPanel,
        accountPanel,
        assignmentPanel,
        historyPanel,
        el(
            "small",
            "muted",
            "Kontierungsvorschläge sind keine fachliche Steuerprüfung."
        )
    );

    await run(async () => {
        documents = await listDocuments();

        const response = await api(
            "/api/v2/finance/entries"
        );

        entries = arrayFrom(response, "entries");

        const selected = entries.find(entry => entry.id === getFocus().entryId && entry.review_current === true && entry.status !== "cancelled");
        if (selected) {
            year.value = String(selected.booking_date).slice(0,4);
            if (getFocus().framework) framework.value = getFocus().framework;
        }
        await refreshAccounts();
        refreshEntryOptions();
        clearAssignment();
        if (selected && Array.from(entrySelect.options).some(option => option.value === selected.id)) {
            entrySelect.value = selected.id;
            refreshAccountOptions();
        }
    });
}
