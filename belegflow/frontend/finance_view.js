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

function money(value) {
    if (
        value === null ||
        value === undefined ||
        value === ""
    ) {
        return "-";
    }

    const number = Number(value);

    if (!Number.isFinite(number)) {
        return "-";
    }

    return new Intl.NumberFormat("de-DE", {
        style: "currency",
        currency: "EUR"
    }).format(number);
}

function today() {
    const date = new Date();

    return [
        date.getFullYear(),
        String(date.getMonth() + 1).padStart(2, "0"),
        String(date.getDate()).padStart(2, "0")
    ].join("-");
}

function field(label, input) {
    const wrapper = el("label", "finance-field");

    wrapper.append(
        el("span", "", label),
        input
    );

    return wrapper;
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

const statuses = {
    open: "Offen",
    partially_paid: "Teilbezahlt",
    paid: "Bezahlt",
    cancelled: "Storniert"
};

export async function renderFinance(
    container,
    isCurrent = () => true
) {
    if (!hasSession()) {
        return;
    }

    let busy = false;
    let records = [];
    let documents = [];

    function active() {
        return isCurrent() && hasSession();
    }

    const status = el("p", "muted", "");
    status.setAttribute("role", "status");

    const filters = el("section", "finance-panel");

    const currentYear = new Date().getFullYear();

    const dateFrom = input(
        "date", `${currentYear}-01-01`
    );

    const dateTo = input(
        "date", `${currentYear}-12-31`
    );

    const metrics = el("div", "finance-metrics");

    const report = el("section", "finance-panel");

    const technical = el("details", "finance-panel");

    const reportData = el("pre", "finance-report-data");

    technical.append(
        el("summary", "", "Detaillierte Finanzanalyse"),
        reportData
    );

    function metric(label, value, note = "") {
        const node = el("article", "finance-metric");

        node.append(
            el("small", "muted", label),
            el("strong", "", money(value)),
            el("small", "muted", note)
        );

        return node;
    }

    async function refreshAnalytics() {
        if (!dateFrom.value || !dateTo.value) {
            throw new Error("Bitte Zeitraum angeben.");
        }

        if (dateFrom.value > dateTo.value) {
            throw new Error("Ungültiger Zeitraum.");
        }

        const query = new URLSearchParams({
            date_from: dateFrom.value,
            date_to: dateTo.value
        });

        const data = await api(
            `/api/v2/finance/analytics?${query}`
        );

        if (!active()) {
            return;
        }

        reportData.textContent = JSON.stringify(
            data, null, 2
        );

        const cash =
            data.cash_flow ||
            data.cash ||
            data.cash_summary ||
            data.payments ||
            data;

        metrics.replaceChildren(
            metric(
                "Einnahmen",
                cash.income,
                "Erfasste Zahlungseingänge"
            ),
            metric(
                "Ausgaben",
                cash.expenses,
                "Erfasste Zahlungsausgänge"
            ),
            metric(
                "Zahlungsüberschuss",
                cash.cash_balance ?? cash.balance,
                "Kein tatsächlicher Kontostand"
            )
        );

        report.replaceChildren(
            el("h3", "", "Finanzentwicklung")
        );

        const monthly = data.monthly ||
            data.monthly_breakdown ||
            data.months;

        if (!Array.isArray(monthly)) {
            report.append(
                el(
                    "p",
                    "muted",
                    "Monatsdaten siehe detaillierte Finanzanalyse."
                )
            );
            return;
        }

        const maximum = Math.max(
            1,
            ...monthly.flatMap(item => [
                Number(item.income) || 0,
                Number(item.expenses) || 0
            ])
        );

        for (const month of monthly) {
            const row = el("div", "finance-chart-row");

            row.append(
                el(
                    "small",
                    "muted",
                    String(month.month || month.period || "")
                )
            );

            for (const [key, cls, label] of [
                ["income", "income", "Einnahmen"],
                ["expenses", "expense", "Ausgaben"]
            ]) {
                const value = Number(month[key]) || 0;

                const track = el(
                    "div", "finance-chart-track"
                );

                const bar = el(
                    "div", `finance-chart-bar ${cls}`
                );

                bar.style.width = `${
                    Math.max(
                        0,
                        Math.min(100, value / maximum * 100)
                    )
                }%`;

                track.append(bar);

                const line = el(
                    "div", "finance-chart-line"
                );

                line.append(
                    el("small", "muted", label),
                    track,
                    el("small", "", money(value))
                );

                row.append(line);
            }

            report.append(row);
        }
    }

    filters.append(
        el("h3", "", "Berichtszeitraum"),
        field("Von", dateFrom),
        field("Bis", dateTo),
        btn("Auswertung aktualisieren", async () => {
            if (busy) {
                return;
            }

            busy = true;

            try {
                await refreshAnalytics();
                status.textContent = "";
            } catch (error) {
                status.textContent = error.message;
            } finally {
                busy = false;
            }
        }, true)
    );

    const createPanel = el(
        "section", "finance-panel"
    );

    createPanel.append(
        el("h3", "", "Freigegebene Rechnung erfassen")
    );

    const createForm = el(
        "form", "finance-form"
    );

    const documentSelect = select([
        ["", "Rechnung auswählen"]
    ]);

    documentSelect.required = true;

    const direction = select([
        ["expense", "Ausgabe"],
        ["income", "Einnahme"]
    ]);

    const bookingDate = input("date", today());
    bookingDate.required = true;

    const category = input("text", "Sonstiges");
    category.maxLength = 100;

    const note = input("text");
    note.maxLength = 500;

    const createConfirm = input("checkbox");
    createConfirm.required = true;

    const createSubmit = el(
        "button",
        "button primary",
        "Finanzeintrag speichern"
    );

    createSubmit.type = "submit";

    const createGrid = el("div", "finance-grid");

    createGrid.append(
        field("Rechnung", documentSelect),
        field("Art", direction),
        field("Erfassungsdatum", bookingDate),
        field("Kategorie", category),
        field("Notiz", note)
    );

    const createConfirmation = el(
        "label", "finance-confirmation"
    );

    createConfirmation.append(
        createConfirm,
        el("span", "", "Ich bestätige diese Erfassung.")
    );

    createForm.append(
        createGrid,
        createConfirmation,
        createSubmit
    );

    createPanel.append(createForm);

    const register = el(
        "section", "finance-panel"
    );

    register.append(
        el("h3", "", "Finanzregister")
    );

    const search = input("search");

    search.placeholder =
        "Einträge durchsuchen ...";

    search.setAttribute(
        "aria-label",
        "Finanzregister durchsuchen"
    );

    const statusFilter = select([
        ["all", "Alle Einträge"],
        ["open", "Offen"],
        ["partially_paid", "Teilbezahlt"],
        ["paid", "Bezahlt"],
        ["cancelled", "Storniert"]
    ]);

    const filterRow = el("div", "finance-grid");

    filterRow.append(
        field("Suche", search),
        field("Status", statusFilter)
    );

    const list = el("div", "finance-list");

    register.append(filterRow, list);

    async function refreshDocuments() {
        documents = await listDocuments();

        if (!active()) {
            return;
        }

        documentSelect.replaceChildren();

        const placeholder = el(
            "option", "", "Rechnung auswählen"
        );

        placeholder.value = "";
        documentSelect.append(placeholder);

        for (const documentRecord of documents) {
            if (!active()) {
                return;
            }

            const id = documentRecord.id;

            try {
                const review = await api(
                    `/api/v2/reviews/${id}`
                );

                if (!active()) {
                    return;
                }

                const state = review.review || review;

                const approved =
                    state.status === "approved" ||
                    state.approved === true;

                if (!approved) {
                    continue;
                }

                const option = el(
                    "option",
                    "",
                    String(documentRecord.filename)
                );

                option.value = id;
                documentSelect.append(option);

            } catch (error) {
                if (error.status !== 404) {
                    throw error;
                }
            }
        }
    }

    function restoreDocumentSelection() {
        const id = getFocus().documentId;
        if (Array.from(documentSelect.options).some(option => option.value === id)) {
            documentSelect.value = id;
        }
    }

    async function refreshEntries() {
        const response = await api(
            "/api/v2/finance/entries"
        );

        if (!active()) {
            return;
        }

        records = Array.isArray(response)
            ? response
            : response.entries;

        if (!Array.isArray(records)) {
            throw new Error(
                "Invalid finance register format"
            );
        }

        renderEntries();
    }

    function documentName(id) {
        return documents.find(
            item => item.id === id
        )?.filename || id;
    }

    function renderEntries() {
        if (!active()) {
            return;
        }

        list.replaceChildren();

        const query = search.value.toLowerCase();

        const filtered = records.filter(record => {
            if (
                statusFilter.value !== "all" &&
                record.status !== statusFilter.value
            ) {
                return false;
            }

            return [
                documentName(record.document_id),
                record.category,
                record.booking_date
            ].join(" ").toLowerCase().includes(query);
        });

        if (!filtered.length) {
            list.append(
                el(
                    "p",
                    "muted",
                    "Keine passenden Finanzeinträge vorhanden."
                )
            );

            return;
        }

        for (const record of filtered) {
            const row = el(
                "article", "finance-entry"
            );

            const title = el(
                "div", "finance-entry-title"
            );

            title.append(
                el(
                    "strong",
                    "",
                    String(documentName(record.document_id))
                ),
                el(
                    "small",
                    "muted",
                    [
                        record.booking_date,
                        record.category,
                        record.direction === "income"
                            ? "Einnahme"
                            : "Ausgabe"
                    ].filter(Boolean).join(" / ")
                )
            );

            const amount = el(
                "div", "finance-entry-amount"
            );

            amount.append(
                el("strong", "", money(record.gross_amount)),
                el(
                    "small",
                    "muted",
                    statuses[record.status] || record.status
                )
            );

            const balance = el(
                "div", "finance-grid"
            );

            balance.append(
                metric("Bezahlt", record.paid_amount),
                metric("Offen", record.open_amount)
            );

            row.append(title, amount, balance);

            if (record.review_current === false) {
                row.append(
                    el(
                        "p",
                        "finance-warning",
                        "Die zugehörige Belegfreigabe "
                        + "ist nicht mehr aktuell."
                    )
                );
            }

            const actions = el(
                "div", "finance-entry-actions"
            );

            if (
                ["open", "partially_paid"].includes(
                    record.status
                ) &&
                record.review_current === true
            ) {
                actions.append(
                    btn(
                        "Zahlung erfassen",
                        () => openPayment(row, record),
                        true
                    )
                );
            }

            if (
                record.status === "open" &&
                Number(record.paid_amount) === 0
            ) {
                actions.append(
                    btn("Stornieren", async () => {
                        if (busy || !active()) {
                            return;
                        }

                        const reason = window.prompt(
                            "Grund der Stornierung:"
                        );

                        if (!reason || !reason.trim()) {
                            return;
                        }

                        if (!window.confirm(
                            "Eintrag wirklich stornieren?"
                        )) {
                            return;
                        }

                        busy = true;

                        try {
                            await api(
                                `/api/v2/finance/entries/${record.id}/cancel`,
                                {
                                    method: "POST",
                                    body: JSON.stringify({
                                        reason: reason.trim(),
                                        confirmed: true
                                    })
                                }
                            );

                            status.textContent =
                                "Eintrag wurde storniert.";

                            await refreshEntries();
                            await refreshAnalytics();

                        } catch (error) {
                            status.textContent = error.message;
                        } finally {
                            busy = false;
                        }
                    })
                );
            }

            if (record.status !== "cancelled" && record.review_current === true) {
                actions.append(btn("Kontieren", () => {
                    if (!active() || busy) return;
                    focusEntry(record);
                    goTo("accounting");
                }));
            }
            row.append(actions);
            list.append(row);
        }
    }

    function openPayment(row, record) {
        if (
            busy ||
            !active() ||
            row.querySelector(".finance-payment-form")
        ) {
            return;
        }

        const form = el(
            "form", "finance-payment-form"
        );

        const amount = input(
            "text", String(record.open_amount || "")
        );

        amount.inputMode = "decimal";
        amount.required = true;

        const date = input("date", today());
        date.required = true;
        date.max = today();

        const reference = input("text");

        reference.required = true;
        reference.maxLength = 200;

        reference.placeholder =
            "Zahlungsreferenz oder Kontoauszug";

        const confirmation = input("checkbox");

        confirmation.required = true;

        const confirmationLabel = el(
            "label", "finance-confirmation"
        );

        confirmationLabel.append(
            confirmation,
            el("span", "", "Zahlung tatsächlich erfolgt.")
        );

        const submit = el(
            "button",
            "button primary",
            "Zahlung speichern"
        );

        submit.type = "submit";

        const cancel = btn(
            "Abbrechen",
            () => {
                if (!busy) {
                    form.remove();
                }
            }
        );

        form.append(
            field("Betrag in EUR", amount),
            field("Zahlungsdatum", date),
            field("Referenz", reference),
            confirmationLabel,
            submit,
            cancel
        );

        form.addEventListener("submit", async event => {
            event.preventDefault();

            if (
                busy ||
                !active() ||
                !confirmation.checked
            ) {
                return;
            }

            const value = amount.value
                .trim()
                .replace(",", ".");

            if (!/^\d{1,12}\.\d{2}$/.test(value)) {
                status.textContent =
                    "Bitte Betrag mit zwei Nachkommastellen eingeben.";
                return;
            }

            busy = true;
            submit.disabled = true;

            try {
                await api(
                    `/api/v2/finance/entries/${record.id}/payments`,
                    {
                        method: "POST",
                        body: JSON.stringify({
                            amount: value,
                            payment_date: date.value,
                            reference: reference.value.trim(),
                            confirmed: true
                        })
                    }
                );

                status.textContent =
                    "Zahlung gespeichert.";

                form.remove();

                await refreshEntries();
                await refreshAnalytics();

            } catch (error) {
                status.textContent = error.message;
            } finally {
                busy = false;
                submit.disabled = false;
            }
        });

        row.append(form);
    }

    createForm.addEventListener(
        "submit",
        async event => {
            event.preventDefault();

            if (
                busy ||
                !active() ||
                !createConfirm.checked
            ) {
                return;
            }

            busy = true;
            createSubmit.disabled = true;

            try {
                const created = await api(
                    "/api/v2/finance/entries",
                    {
                        method: "POST",
                        body: JSON.stringify({
                            document_id: documentSelect.value,
                            direction: direction.value,
                            booking_date: bookingDate.value,
                            category: category.value.trim(),
                            note: note.value.trim(),
                            confirmed: true
                        })
                    }
                );

                if (!active()) return;
                focusEntry(created);
                createConfirm.checked = false;

                status.textContent =
                    "Finanzeintrag gespeichert.";

                await refreshEntries();
                await refreshAnalytics();

            } catch (error) {
                status.textContent = error.message;
            } finally {
                busy = false;
                createSubmit.disabled = false;
            }
        }
    );

    documentSelect.addEventListener("change", () => focusDocument(documentSelect.value));
    search.addEventListener("input", renderEntries);
    statusFilter.addEventListener("change", renderEntries);

    container.append(
        status,
        filters,
        metrics,
        report,
        createPanel,
        register,
        technical
    );

    try {
        busy = true;

        await refreshDocuments();
        restoreDocumentSelection();
        await refreshEntries();
        await refreshAnalytics();

    } catch (error) {
        if (active()) {
            status.textContent = error.message;
        }
    } finally {
        busy = false;
    }
}
