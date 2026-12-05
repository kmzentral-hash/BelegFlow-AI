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
    const wrapper = el("label", "export-field");

    wrapper.append(
        el("span", "", label),
        node
    );

    return wrapper;
}

function confirmation(label) {
    const node = input("checkbox");
    const wrapper = el("label", "export-confirmation");

    wrapper.append(
        node,
        el("span", "", label)
    );

    return [wrapper, node];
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

function saveBlob(blob, filename, expectedMime) {
    if (!(blob instanceof Blob) || !blob.size) {
        throw new Error("Exportdatei ist leer.");
    }

    if (
        expectedMime &&
        blob.type &&
        !blob.type.toLowerCase().includes(expectedMime) &&
        blob.type !== "application/octet-stream"
    ) {
        throw new Error("Unerwarteter Export-Dateityp.");
    }

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = filename;

    document.body.append(link);

    try {
        link.click();
    } finally {
        link.remove();

        setTimeout(() => {
            URL.revokeObjectURL(url);
        }, 2000);
    }
}

export async function renderExport(
    container,
    isCurrent = () => true
) {
    if (!hasSession()) {
        return;
    }

    let busy = false;
    let entries = [];
    let documents = [];
    let previewSignature = null;

    const currentYear = new Date().getFullYear();

    function active() {
        return isCurrent() && hasSession();
    }

    const status = el("p", "muted", "");
    status.setAttribute("role", "status");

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

    const periodPanel = el(
        "section", "export-panel"
    );

    const dateFrom = input(
        "date", `${currentYear}-01-01`
    );

    const dateTo = input(
        "date", `${currentYear}-12-31`
    );

    function period() {
        if (
            !dateFrom.value ||
            !dateTo.value ||
            dateFrom.value > dateTo.value
        ) {
            throw new Error("Ungültiger Exportzeitraum.");
        }

        return {
            date_from: dateFrom.value,
            date_to: dateTo.value
        };
    }

    const periodGrid = el(
        "div", "export-grid"
    );

    periodGrid.append(
        field("Von", dateFrom),
        field("Bis", dateTo)
    );

    periodPanel.append(
        el("h3", "", "Exportzeitraum"),
        periodGrid
    );

    const packagePanel = el(
        "section", "export-panel"
    );

    packagePanel.append(
        el("small", "export-kicker", "STEUERBERATER-PAKET"),
        el("h2", "", "Alle Unterlagen in einem Paket."),
        el(
            "p",
            "muted",
            "Enthält Finanzregister, Zahlungen, Berichte "
            + "und zugehörige Originalbelege gemäss Exportlogik."
        )
    );

    const packageFiles = el(
        "div", "export-file-list"
    );

    for (const [type, name] of [
        ["CSV", "Finanzregister.csv"],
        ["CSV", "Zahlungen.csv"],
        ["XLSX", "Finanzbericht.xlsx"],
        ["PDF", "Finanzbericht.pdf"],
        ["JSON", "Finanzanalyse.json"],
        ["JSON", "manifest.json"],
        ["FILES", "Originalbelege"]
    ]) {
        const item = el("div", "export-file");

        item.append(
            el("strong", "export-format", type),
            el("span", "", name)
        );

        packageFiles.append(item);
    }

    const [
        packageConfirmation,
        packageConfirmed
    ] = confirmation(
        "Ich bestätige den Export meiner Finanzdaten."
    );

    const privacy = el(
        "p",
        "export-warning",
        "Exportdateien sind außerhalb des verschlüsselten "
        + "Workspace nicht automatisch verschlüsselt. "
        + "Bitte sicher aufbewahren und übertragen."
    );

    const packageButton = btn(
        "ZIP-Paket erstellen und herunterladen",
        () => run(async () => {
            if (!packageConfirmed.checked) {
                throw new Error(
                    "Bitte den Export ausdrücklich bestätigen."
                );
            }

            const dates = period();

            status.textContent =
                "Steuerberater-Paket wird erstellt ...";

            const blob = await api(
                "/api/v2/export/package",
                {
                    method: "POST",
                    body: JSON.stringify({
                        ...dates,
                        confirmed: true
                    }),
                    responseType: "blob"
                }
            );

            if (!active()) {
                return;
            }

            saveBlob(
                blob,
                `BelegFlow_${dates.date_from}_${dates.date_to}.zip`,
                "zip"
            );

            packageConfirmed.checked = false;

            status.textContent =
                "ZIP-Download wurde gestartet.";
        }),
        true
    );

    packagePanel.append(
        packageFiles,
        privacy,
        packageConfirmation,
        packageButton
    );

    const preparation = el(
        "section", "export-panel"
    );

    preparation.append(
        el("small", "export-kicker", "BUCHUNGSVORBEREITUNG"),
        el("h2", "", "Buchungsdaten vorbereiten."),
        el(
            "p",
            "muted",
            "Nur manuell geprüfte Kontierungen verwenden."
        )
    );

    const framework = select([
        ["SKR03", "SKR03"],
        ["SKR04", "SKR04"]
    ]);

    const fiscalYear = input(
        "number", String(currentYear)
    );

    fiscalYear.min = "2000";
    fiscalYear.max = "2100";
    fiscalYear.step = "1";

    function context() {
        const year = Number(fiscalYear.value);

        if (
            !Number.isInteger(year) ||
            year < 2000 ||
            year > 2100
        ) {
            throw new Error("Ungültiges Wirtschaftsjahr.");
        }

        return {
            framework: framework.value,
            fiscal_year: year
        };
    }

    function exportContext() {
        const dates = period();
        const accountContext = context();

        if (
            !dates.date_from.startsWith(
                String(accountContext.fiscal_year) + "-"
            ) ||
            !dates.date_to.startsWith(
                String(accountContext.fiscal_year) + "-"
            )
        ) {
            throw new Error(
                "Der Zeitraum muss innerhalb des gewählten "
                + "Wirtschaftsjahres liegen."
            );
        }

        return {
            ...dates,
            ...accountContext
        };
    }

    const entrySelect = select([
        ["", "Finanzeintrag auswählen"]
    ]);

    const counterAccount = select([
        ["", "Gegenkonto auswählen"]
    ]);

    const debitCredit = select([
        ["S", "Soll (S)"],
        ["H", "Haben (H)"]
    ]);

    const taxKey = input("text");

    taxKey.placeholder =
        "Fachlich geprüfter Steuerschlüssel";

    taxKey.maxLength = 4;

    const postingText = input("text");
    postingText.maxLength = 60;

    const reviewNote = document.createElement(
        "textarea"
    );

    reviewNote.rows = 3;
    reviewNote.maxLength = 1000;

    const [
        postingConfirmation,
        postingConfirmed
    ] = confirmation(
        "Ich habe die Buchungsvorbereitung einschließlich "
        + "Gegenkonto und Steuerschlüssel geprüft."
    );

    const assignment = el(
        "pre", "export-technical"
    );

    assignment.textContent =
        "Bitte eine vorhandene Kontierung laden.";

    function invalidatePreview() {
        previewSignature = null;
        csvConfirmed.checked = false;
        previewOutput.replaceChildren();

        previewOutput.append(
            el(
                "p",
                "muted",
                "Bitte eine aktuelle Vorschau erstellen."
            )
        );
    }

    function resetPreparation() {
        postingConfirmed.checked = false;
        counterAccount.replaceChildren();

        const placeholder = el(
            "option", "", "Gegenkonto auswählen"
        );

        placeholder.value = "";
        counterAccount.append(placeholder);

        assignment.textContent =
            "Bitte Kontierung laden.";
    }

    function selectedEntry() {
        const entry = entries.find(
            item => item.id === entrySelect.value
        );

        if (!entry) {
            throw new Error(
                "Bitte Finanzeintrag auswählen."
            );
        }

        return entry;
    }

    function refreshEntryOptions() {
        entrySelect.replaceChildren();

        const placeholder = el(
            "option", "", "Finanzeintrag auswählen"
        );

        placeholder.value = "";
        entrySelect.append(placeholder);

        const year = String(
            context().fiscal_year
        );

        for (const entry of entries) {
            if (
                entry.status === "cancelled" ||
                entry.review_current !== true ||
                !String(entry.booking_date).startsWith(year + "-")
            ) {
                continue;
            }

            const name = documents.find(
                doc => doc.id === entry.document_id
            )?.filename || entry.document_id;

            const option = el(
                "option",
                "",
                `${name} / ${entry.gross_amount} EUR`
            );

            option.value = entry.id;
            entrySelect.append(option);
        }
    }

    const loadAssignment = btn(
        "Kontierung und Gegenkonten laden",
        () => run(async () => {
            resetPreparation();

            const entry = selectedEntry();

            const result = await api(
                `/api/v2/accounting/entries/${entry.id}/history`
            );

            const history = arrayFrom(
                result, "history"
            );

            if (!history.length) {
                throw new Error(
                    "Es ist noch keine Kontierung vorhanden."
                );
            }

            const latest = [...history].sort(
                (a, b) => Number(b.version) - Number(a.version)
            )[0];

            const selectedContext = context();

            if (
                latest.framework !== selectedContext.framework ||
                Number(latest.fiscal_year) !== selectedContext.fiscal_year
            ) {
                throw new Error(
                    "Die letzte Kontierung gehört zu einem "
                    + "anderen Kontenrahmen oder Wirtschaftsjahr."
                );
            }

            const query = new URLSearchParams(
                selectedContext
            );

            const accountResponse = await api(
                `/api/v2/accounting/accounts?${query}`
            );

            if (!active()) {
                return;
            }

            const accounts = arrayFrom(
                accountResponse, "accounts"
            );

            assignment.textContent = JSON.stringify(
                latest, null, 2
            );

            for (const account of accounts) {
                if (
                    String(account.account_number) ===
                    String(latest.account_number)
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

                counterAccount.append(option);
            }

            status.textContent =
                "Kontierung und Gegenkonten geladen.";
        }),
        true
    );

    const prepareButton = btn(
        "Buchungsvorbereitung speichern",
        () => run(async () => {
            const entry = selectedEntry();

            if (
                !counterAccount.value ||
                !postingText.value.trim() ||
                !reviewNote.value.trim() ||
                !postingConfirmed.checked
            ) {
                throw new Error(
                    "Bitte alle erforderlichen Buchungsdaten "
                    + "ausfüllen und bestätigen."
                );
            }

            if (
                !/^\d{0,4}$/.test(taxKey.value.trim())
            ) {
                throw new Error(
                    "Bitte einen gültigen Steuerschlüssel eingeben."
                );
            }

            const result = await api(
                `/api/v2/datev/entries/${entry.id}/prepare`,
                {
                    method: "POST",
                    body: JSON.stringify({
                        counter_account: counterAccount.value,
                        debit_credit: debitCredit.value,
                        tax_key: taxKey.value.trim(),
                        posting_text: postingText.value.trim(),
                        review_note: reviewNote.value.trim(),
                        confirmed: true
                    })
                }
            );

            if (!active()) {
                return;
            }

            postingConfirmed.checked = false;

            assignment.textContent = JSON.stringify(
                result, null, 2
            );

            invalidatePreview();

            status.textContent =
                "Buchungsvorbereitung gespeichert. "
                + "Keine endgültige Buchung erfolgt.";
        }),
        true
    );

    const contextGrid = el(
        "div", "export-grid"
    );

    contextGrid.append(
        field("Kontenrahmen", framework),
        field("Wirtschaftsjahr", fiscalYear),
        field("Finanzeintrag", entrySelect)
    );

    const postingGrid = el(
        "div", "export-grid"
    );

    postingGrid.append(
        field("Gegenkonto", counterAccount),
        field("Soll/Haben", debitCredit),
        field("Steuerschlüssel", taxKey),
        field("Buchungstext", postingText),
        field("Prüfvermerk", reviewNote)
    );

    preparation.append(
        contextGrid,
        loadAssignment,
        assignment,
        postingGrid,
        postingConfirmation,
        prepareButton
    );

    const previewPanel = el(
        "section", "export-panel"
    );

    previewPanel.append(
        el("small", "export-kicker", "BUCHUNGSEXPORT"),
        el("h2", "", "CSV-Export vorbereiten."),
        el(
            "p",
            "export-warning",
            "Neutraler Vorbereitungsdatensatz. "
            + "Keine verifizierte DATEV-EXTF-Importdatei."
        )
    );

    const previewOutput = el(
        "div", "export-preview"
    );

    const [
        csvConfirmation,
        csvConfirmed
    ] = confirmation(
        "Ich habe die aktuelle Vorschau geprüft "
        + "und bestätige den CSV-Export."
    );

    function renderPreview(data) {
        previewOutput.replaceChildren();

        const rows = Array.isArray(data.rows)
            ? data.rows
            : [];

        const issues = Array.isArray(data.issues)
            ? data.issues
            : [];

        previewOutput.append(
            el(
                "strong",
                "",
                `${rows.length} vorbereitete Datensätze`
            )
        );

        if (issues.length) {
            previewOutput.append(
                el(
                    "p",
                    "export-warning",
                    `${issues.length} offene Prüfhinweise`
                )
            );

            for (const issue of issues) {
                previewOutput.append(
                    el(
                        "p",
                        "export-warning",
                        typeof issue === "string"
                            ? issue
                            : JSON.stringify(issue)
                    )
                );
            }
        }

        const details = el("details", "");

        details.append(
            el("summary", "", "Vollständige Vorschau"),
            el(
                "pre",
                "export-technical",
                JSON.stringify(data, null, 2)
            )
        );

        previewOutput.append(details);
    }

    const previewButton = btn(
        "Buchungsvorschau erstellen",
        () => run(async () => {
            invalidatePreview();

            const parameters = exportContext();

            const query = new URLSearchParams(
                parameters
            );

            const data = await api(
                `/api/v2/datev/preview?${query}`
            );

            if (!active()) {
                return;
            }

            renderPreview(data);

            if (
                data.ready_for_manual_review === true &&
                Array.isArray(data.rows) &&
                data.rows.length > 0 &&
                Array.isArray(data.issues) &&
                data.issues.length === 0
            ) {
                previewSignature = JSON.stringify(
                    parameters
                );
            }

            status.textContent =
                previewSignature
                    ? "Vorschau zur manuellen Prüfung bereit."
                    : "CSV-Export noch nicht freigegeben.";
        })
    );

    const csvButton = btn(
        "Vorbereitungs-CSV herunterladen",
        () => run(async () => {
            const parameters = exportContext();

            if (
                !csvConfirmed.checked ||
                previewSignature !== JSON.stringify(parameters)
            ) {
                throw new Error(
                    "Bitte zuerst die aktuelle Vorschau "
                    + "erstellen und bestätigen."
                );
            }

            const blob = await api(
                "/api/v2/datev/export",
                {
                    method: "POST",
                    body: JSON.stringify({
                        ...parameters,
                        confirmed: true
                    }),
                    responseType: "blob"
                }
            );

            if (!active()) {
                return;
            }

            saveBlob(
                blob,
                `BelegFlow_Buchungsvorbereitung_${parameters.framework}_${parameters.fiscal_year}.csv`,
                "csv"
            );

            invalidatePreview();

            status.textContent =
                "CSV-Download wurde gestartet.";
        }),
        true
    );

    previewPanel.append(
        previewButton,
        previewOutput,
        csvConfirmation,
        csvButton
    );

    for (const control of [
        framework,
        fiscalYear
    ]) {
        control.addEventListener("change", () => {
            try {
                refreshEntryOptions();
                resetPreparation();
                invalidatePreview();
            } catch (error) {
                status.textContent = error.message;
            }
        });
    }

    entrySelect.addEventListener(
        "change", resetPreparation
    );

    for (const control of [dateFrom, dateTo]) {
        control.addEventListener("change", () => {
            packageConfirmed.checked = false;
            invalidatePreview();
        });
    }

    for (const control of [
        counterAccount,
        debitCredit,
        taxKey,
        postingText,
        reviewNote
    ]) {
        control.addEventListener("input", () => {
            postingConfirmed.checked = false;
        });
    }

    container.append(
        status,
        periodPanel,
        packagePanel,
        preparation,
        previewPanel
    );

    invalidatePreview();

    await run(async () => {
        documents = await listDocuments();

        const response = await api(
            "/api/v2/finance/entries"
        );

        entries = arrayFrom(
            response, "entries"
        );

        if (active()) {
            const selected = entries.find(entry => entry.id === getFocus().entryId && entry.review_current === true && entry.status !== "cancelled");
            if (selected) {
                fiscalYear.value = String(selected.booking_date).slice(0,4);
                if (getFocus().framework) framework.value = getFocus().framework;
            }
            refreshEntryOptions();
            if (selected && Array.from(entrySelect.options).some(option => option.value === selected.id)) entrySelect.value = selected.id;
        }
    });
}
