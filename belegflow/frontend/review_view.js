import { focusDocument, focusEntry, getFocus, goTo } from "./flow_context.js";
import {
    api,
    hasSession,
    listDocuments,
    downloadDocument
} from "./api.js";

function element(tag, className = "", text = "") {
    const node = document.createElement(tag);

    node.className = className;
    node.textContent = text;

    return node;
}

function button(label, handler, primary = false) {
    const node = element(
        "button",
        primary
            ? "button primary"
            : "button secondary",
        label
    );

    node.type = "button";
    node.addEventListener("click", handler);

    return node;
}

const fields = [
    ["supplier", "Rechnungsaussteller", true],
    ["customer", "Rechnungsempfänger", false],
    ["invoice_number", "Rechnungsnummer", true],
    ["invoice_date", "Rechnungsdatum", true],
    ["due_date", "Fälligkeitsdatum", false],
    ["currency", "Währung", true],
    ["net_amount", "Nettobetrag", true],
    ["tax_amount", "Umsatzsteuer", true],
    ["gross_amount", "Bruttobetrag", true],
    ["tax_rate", "Steuersatz (%)", false],
    ["category", "Kategorie", false]
];

function validId(id) {
    return typeof id === "string" &&
        /^[0-9a-f-]{36}$/i.test(id);
}

export async function renderReviews(
    container,
    isCurrent = () => true
) {
    if (!hasSession()) {
        return;
    }

    let busy = false;

    const layout = element("section", "review-layout");

    const sidebar = element("aside", "review-sidebar");

    const editor = element("section", "review-editor");

    const status = element("p", "muted", "");

    status.setAttribute("role", "status");

    function active() {
        return isCurrent() && hasSession();
    }

    sidebar.append(
        element("h3", "", "Dokumente")
    );

    const documentList = element(
        "div", "review-document-list"
    );

    sidebar.append(documentList);

    editor.append(
        element(
            "p",
            "muted",
            "Wähle einen analysierten Beleg aus."
        )
    );

    layout.append(sidebar, editor);
    container.append(status, layout);

    async function openDocument(record) {
        if (busy || !active()) {
            return;
        }

        const id = record.id;
        focusDocument(id);

        if (!validId(id)) {
            status.textContent = "Invalid document ID";
            return;
        }

        busy = true;

        status.textContent = "Lade Belegdaten ...";

        editor.replaceChildren();

        try {
            const knowledge = await api(
                `/api/documents/${id}/knowledge`
            );

            if (!active()) {
                return;
            }

            const invoice = knowledge.invoice;

            if (!invoice || typeof invoice !== "object") {
                throw new Error(
                    "Keine strukturierte KI-Analyse vorhanden."
                );
            }

            editor.append(
                element(
                    "small",
                    "review-kicker",
                    "DOCUMENT REVIEW"
                ),
                element(
                    "h2",
                    "",
                    String(record.filename)
                ),
                button(
                    "Originalbeleg herunterladen",
                    async () => {
                        try {
                            await downloadDocument(
                                id,
                                record.filename
                            );
                        } catch (error) {
                            status.textContent = error.message;
                        }
                    }
                )
            );

            const original = element(
                "details",
                "review-original-text"
            );

            original.append(
                element(
                    "summary",
                    "",
                    "Extrahierten Originaltext anzeigen"
                ),
                element(
                    "pre",
                    "",
                    String(
                        knowledge.text ||
                        knowledge.extracted_text ||
                        "Kein Text vorhanden."
                    )
                )
            );

            editor.append(original);

            const validation = knowledge.validation || {};

            const warnings = Array.isArray(
                validation.warnings
            ) ? validation.warnings : [];

            for (const warning of warnings) {
                editor.append(
                    element(
                        "p",
                        "review-warning",
                        String(warning)
                    )
                );
            }

            if (invoice.document_type !== "invoice") {
                editor.append(
                    element(
                        "p",
                        "review-warning",
                        "Dieses Dokument ist nicht als Rechnung "
                        + "klassifiziert. Eine Rechnungsfreigabe "
                        + "ist derzeit nicht möglich."
                    )
                );

                status.textContent = "";
                return;
            }

            let existing = null;

            try {
                existing = await api(
                    `/api/v2/reviews/${id}`
                );
            } catch (error) {
                if (error.status !== 404) {
                    throw error;
                }
            }

            if (!active()) {
                return;
            }

            if (existing) {
                const details = element(
                    "details",
                    "review-original-text"
                );

                details.append(
                    element(
                        "summary",
                        "",
                        "Vorhandenen Freigabestatus anzeigen"
                    ),
                    element(
                        "pre",
                        "",
                        JSON.stringify(existing, null, 2)
                    )
                );

                editor.append(details);
            }

            const editableInvoice = existing?.invoice || invoice;
            const financeLink = button("Weiter zum Finanzregister", () => {
                if (!active() || busy) return;
                focusDocument(id);
                goTo("finance");
            }, true);
            financeLink.hidden = existing?.status !== "approved";
            editor.append(financeLink);
            const form = element("form", "review-form");

            const grid = element("div", "review-fields");

            const inputs = new Map();

            for (const [key, label, required] of fields) {
                const wrapper = element(
                    "label",
                    "review-field"
                );

                const input = document.createElement("input");

                input.type = "text";
                input.required = required;
                input.maxLength = 500;

                input.value = editableInvoice[key] == null
                    ? ""
                    : String(editableInvoice[key]);

                if (
                    key === "net_amount" ||
                    key === "tax_amount" ||
                    key === "gross_amount" ||
                    key === "tax_rate"
                ) {
                    input.inputMode = "decimal";
                }

                if (
                    key === "invoice_date" ||
                    key === "due_date"
                ) {
                    input.placeholder = "JJJJ-MM-TT";
                }

                wrapper.append(
                    element("span", "", label),
                    input
                );

                inputs.set(key, input);
                grid.append(wrapper);
            }

            const payment = document.createElement("select");

            for (const [value, label] of [
                ["unknown", "Unbekannt"],
                ["paid", "Bezahlt"],
                ["unpaid", "Offen"]
            ]) {
                const option = element(
                    "option",
                    "",
                    label
                );

                option.value = value;
                payment.append(option);
            }

            payment.value = [
                "unknown", "paid", "unpaid"
            ].includes(editableInvoice.payment_status)
                ? editableInvoice.payment_status
                : "unknown";

            const paymentLabel = element(
                "label",
                "review-field"
            );

            paymentLabel.append(
                element("span", "", "Zahlungsstatus laut Beleg"),
                payment
            );

            grid.append(paymentLabel);

            const arithmetic = element(
                "p",
                "review-warning",
                ""
            );

            function cents(value) {
                const normalized = value.trim().replace(",", ".");

                if (!/^-?\d{1,12}\.\d{2}$/.test(normalized)) {
                    return null;
                }

                const negative = normalized.startsWith("-");

                const parts = normalized
                    .replace("-", "")
                    .split(".");

                const result =
                    BigInt(parts[0]) * 100n +
                    BigInt(parts[1]);

                return negative ? -result : result;
            }

            function checkArithmetic() {
                const net = cents(
                    inputs.get("net_amount").value
                );

                const tax = cents(
                    inputs.get("tax_amount").value
                );

                const gross = cents(
                    inputs.get("gross_amount").value
                );

                const complete = [
                    net, tax, gross
                ].every(value => value !== null);

                const correct = complete &&
                    net + tax === gross;

                arithmetic.textContent = correct
                    ? "Netto + Umsatzsteuer = Brutto"
                    : "Beträge unvollstaendig oder rechnerisch abweichend.";

                arithmetic.classList.toggle(
                    "review-valid",
                    correct
                );

                return correct;
            }

            for (const key of [
                "net_amount",
                "tax_amount",
                "gross_amount"
            ]) {
                inputs.get(key).addEventListener(
                    "input",
                    checkArithmetic
                );
            }

            const noteLabel = element(
                "label",
                "review-field"
            );

            const note = document.createElement("textarea");

            note.required = true;
            note.maxLength = 1000;
            note.rows = 3;

            note.placeholder =
                "Was wurde kontrolliert oder korrigiert?";

            noteLabel.append(
                element("span", "", "Prüfvermerk"),
                note
            );

            const confirmation = document.createElement(
                "input"
            );

            confirmation.type = "checkbox";
            confirmation.required = true;

            const confirmationLabel = element(
                "label",
                "review-confirmation"
            );

            confirmationLabel.append(
                confirmation,
                element(
                    "span",
                    "",
                    "Ich habe die Angaben mit dem Originalbeleg "
                    + "verglichen und bestätige die Freigabe."
                )
            );

            const submit = element(
                "button",
                "button primary",
                "Rechnung freigeben"
            );

            submit.type = "submit";

            const actions = element(
                "div",
                "review-actions"
            );

            const history = button(
                "Versionshistorie",
                async () => {
                    if (busy || !active()) {
                        return;
                    }

                    try {
                        const result = await api(
                            `/api/v2/reviews/${id}/history`
                        );

                        if (!active()) {
                            return;
                        }

                        historyOutput.hidden = false;

                        historyOutput.textContent =
                            JSON.stringify(result, null, 2);

                    } catch (error) {
                        status.textContent = error.message;
                    }
                }
            );

            const historyOutput = element(
                "pre",
                "review-history",
                ""
            );

            historyOutput.hidden = true;

            const revoke = button(
                "Freigabe widerrufen",
                async () => {
                    if (busy || !active()) {
                        return;
                    }

                    if (!window.confirm(
                        "Bestehende Rechnungsfreigabe widerrufen?"
                    )) {
                        return;
                    }

                    busy = true;

                    try {
                        await api(
                            `/api/v2/reviews/${id}/revoke`,
                            {
                                method: "POST",
                                body: JSON.stringify({
                                    confirmed: true
                                })
                            }
                        );

                        financeLink.hidden = true;
                        status.textContent =
                            "Freigabe widerrufen.";

                    } catch (error) {
                        status.textContent = error.message;
                    } finally {
                        busy = false;
                    }
                }
            );

            actions.append(submit, history, revoke);

            form.append(
                grid,
                arithmetic,
                noteLabel,
                confirmationLabel,
                actions,
                historyOutput
            );

            editor.append(form);

            checkArithmetic();

            form.addEventListener("submit", async event => {
                event.preventDefault();

                if (
                    busy ||
                    !active() ||
                    !confirmation.checked
                ) {
                    return;
                }

                if (!checkArithmetic()) {
                    status.textContent =
                        "Bitte korrigiere die Rechnungsbeträge.";
                    return;
                }

                const corrected = {
                    document_type: "invoice",
                    payment_status: payment.value
                };

                for (const [key, input] of inputs) {
                    let value = input.value.trim();

                    if (
                        key === "net_amount" ||
                        key === "tax_amount" ||
                        key === "gross_amount" ||
                        key === "tax_rate"
                    ) {
                        value = value.replace(",", ".");
                    }

                    if (key === "currency") {
                        value = value.toUpperCase();
                    }

                    corrected[key] = value || null;
                }

                busy = true;
                submit.disabled = true;

                try {
                    const result = await api(
                        `/api/v2/reviews/${id}/approve`,
                        {
                            method: "POST",
                            body: JSON.stringify({
                                corrected_data: corrected,
                                review_note: note.value.trim(),
                                confirmed: true
                            })
                        }
                    );

                    if (!active()) {
                        return;
                    }

                    confirmation.checked = false;
                    financeLink.hidden = false;

                    historyOutput.hidden = false;

                    historyOutput.textContent =
                        JSON.stringify(result, null, 2);

                    status.textContent =
                        "Rechnungsfreigabe vom Backend gespeichert.";

                } catch (error) {
                    status.textContent = error.message;
                } finally {
                    busy = false;
                    submit.disabled = false;
                }
            });

            status.textContent = "";

        } catch (error) {
            if (active()) {
                status.textContent = error.message;
            }
        } finally {
            busy = false;
        }
    }

    try {
        const records = await listDocuments();

        if (!active()) {
            return;
        }

        if (!records.length) {
            documentList.append(
                element(
                    "p",
                    "muted",
                    "Noch keine Dokumente vorhanden."
                )
            );
        }

        for (const record of records) {
            documentList.append(
                button(
                    String(record.filename || "Dokument"),
                    () => void openDocument(record)
                )
            );
        }

        const selected = records.find(record => record.id === getFocus().documentId);
        if (selected && active()) await openDocument(selected);
    } catch (error) {
        status.textContent = error.message;
    }
}
