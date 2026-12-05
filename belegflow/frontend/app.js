import { goTo } from "./flow_context.js";
import { renderDocumentQuick, clearDocumentSelection } from "./document_quick.js";
import { renderWorkflow } from "./workflow.js";
import { restoreSession } from "./api.js";
import { renderSettings } from "./settings_view.js";
import { renderExport } from "./export_view.js";
import { renderAccounting } from "./accounting_view.js";
import { renderFinance } from "./finance_view.js";
import { renderReviews } from "./review_view.js";
import { renderAssistant } from "./assistant_view.js";

import { renderDocuments } from "./documents.js";

import {
    listDocuments,
    uploadDocument,
    downloadDocument
} from "./api.js";



import {

    api,

    analytics,

    clearSession,

    hasSession,

    workspaceStatus,

    workspaceLogin,

    workspaceLogout

} from "./api.js";





const view = document.querySelector("#view");

const dialog = document.querySelector("#session-dialog");

const sessionButton = document.querySelector("#session-button");



let currentView = "dashboard";

let renderVersion = 0;



const views = {

    dashboard: "Dashboard",

    documents: "Dokumente",

    assistant: "KI-Assistent",

    reviews: "Belegprüfung",

    finance: "Finanzcenter",

    accounting: "Kontierung",

    export: "Exportcenter",

    settings: "Einstellungen"

};



const months = [

    "Jan", "Feb", "Mrz", "Apr",

    "Mai", "Jun", "Jul", "Aug",

    "Sep", "Okt", "Nov", "Dez"

];



const currency = new Intl.NumberFormat("de-DE", {

    style: "currency",

    currency: "EUR"

});



function money(value) {

    return currency.format(Number(value));

}



function notify(message) {

    const element = document.querySelector("#notification");



    element.textContent = message;

    element.hidden = false;



    window.clearTimeout(notify.timeout);



    notify.timeout = window.setTimeout(() => {

        element.hidden = true;

    }, 5000);

}



function element(tag, className, text) {

    const node = document.createElement(tag);



    if (className) {

        node.className = className;

    }



    if (text !== undefined) {

        node.textContent = text;

    }



    return node;

}



function hero(label, title, description) {

    const wrapper = element("div", "hero");



    wrapper.append(

        element("div", "eyebrow", label),

        element("h1", "", title),

        element("p", "", description)

    );



    return wrapper;

}



function metric(label, value, style = "") {

    const panel = element("article", "panel");



    panel.append(

        element("div", "metric-label", label),

        element(

            "strong",

            `metric-value ${style}`,

            value

        )

    );



    return panel;

}



function chart(data) {

    const panel = element("section", "panel");



    panel.append(

        element("h2", "", "Zahlungsentwicklung"),

        element(

            "p",

            "",

            "Gelb: Einnahmen / Grau: Ausgaben"

        )

    );



    const grid = element("div", "chart");



    grid.setAttribute("role", "group");

    grid.setAttribute(

        "aria-label",

        "Monatliche Zahlungsentwicklung"

    );



    const maximum = Math.max(

        1,

        ...data.flatMap(item => [

            Number(item.income),

            Number(item.expenses)

        ])

    );



    data.forEach((item, index) => {

        const month = element("div", "chart-month");

        const columns = element("div", "chart-columns");



        for (const [type, value] of [

            ["income", item.income],

            ["expense", item.expenses]

        ]) {

            const bar = element("div", `bar ${type}`);



            const height = Math.max(

                0,

                Math.min(100, Number(value) / maximum * 100)

            );



            bar.style.height = `${height}%`;



            bar.title = money(value);



            columns.append(bar);

        }



        month.setAttribute(

            "aria-label",

            `${item.month}: Einnahmen ${money(item.income)}, ` +

            `Ausgaben ${money(item.expenses)}`

        );



        month.append(

            columns,

            element("small", "", months[index] || item.month)

        );



        grid.append(month);

    });



    panel.append(grid);



    return panel;

}



function sessionRequired() {

    const panel = element("section", "panel");



    panel.append(

        element("h2", "", "Workspace ist gesperrt"),

        element(

            "p",

            "",

            "Entsperre deine verschl?sselte Datenbank."

        )

    );



    const button = element(

        "button",

        "button primary",

        "Anmelden"

    );



    button.addEventListener("click", () => {

        void openWorkspaceDialog();

    });



    panel.append(button);



    return panel;

}



async function dashboard(version) {

    view.append(

        hero(

            "FINANCE WORKSPACE",

            "Finanzen. Einfach.",

            "Deine Belege. Deine Daten. Deine Kontrolle."

        )

    );



    if (!hasSession()) {

        view.append(sessionRequired());

        return;

    }



    const year = new Date().getFullYear();



    const loading = element(

        "p", "muted", "Finanzdaten werden geladen ..."

    );



    view.append(loading);



    try {

        const report = await analytics(year);



        if (version !== renderVersion) {

            return;

        }



        loading.remove();



        const metrics = element("div", "metrics");



        metrics.append(

            metric(

                "Einnahmen",

                money(report.cash_flow.income),

                "positive"

            ),

            metric(

                "Ausgaben",

                money(report.cash_flow.expenses)

            ),

            metric(

                "Zahlungssaldo",

                money(report.cash_flow.cash_balance),

                Number(report.cash_flow.cash_balance) < 0

                    ? "negative"

                    : "accent"

            )

        );



        view.append(metrics);



        const open = element("div", "metrics");



        open.append(

            metric(

                "Offene Forderungen",

                money(report.outstanding.receivables)

            ),

            metric(

                "Verbindlichkeiten",

                money(report.outstanding.payables)

            ),

            metric(

                "Qualitätshinweise",

                String(report.quality.issue_count)

            )

        );



        view.append(open, chart(report.monthly));
        const taskPanel = element("section", "bf-quick-panel");
        taskPanel.append(element("h2", "", "Offene Aufgaben"));
        const taskList = element("div", "bf-quick-controls");
        taskPanel.append(taskList);
        view.append(taskPanel);
        const tasks = [
            ["Belege erfassen und prüfen", "documents"],
            [`${report.outstanding.receivables_count} offene Forderungen`, "finance"],
            [`${report.outstanding.payables_count} offene Verbindlichkeiten`, "finance"],
            [`${report.quality.issue_count} Qualitätshinweise`, "finance"],
            ["Steuerberater-Unterlagen erstellen", "export"]
        ];
        for (const [label, target] of tasks) {
            const button = element("button", "bf-quick-button", label);
            button.type = "button";
            button.addEventListener("click", () => goTo(target));
            taskList.append(button);
        }



        view.append(

            element(

                "p",

                "muted",

                "Berichtsjahr " + year +

                " / Kein steuerrechtlicher Abschluss."

            )

        );



    } catch (error) {

        if (version === renderVersion) {

            loading.textContent = error.message;

        }

    }

}



async function render(name) {

    currentView = Object.hasOwn(views, name)

        ? name

        : "dashboard";



    const version = ++renderVersion;



    view.replaceChildren();



    document.querySelector("#current-view").textContent =

        views[currentView];



    document.querySelectorAll("[data-view]").forEach(button => {

        const active = button.dataset.view === currentView;



        button.classList.toggle("active", active);



        if (active) {

            button.setAttribute("aria-current", "page");

        } else {

            button.removeAttribute("aria-current");

        }

    });



    if (hasSession()) {
        renderWorkflow(view, currentView);
    }

    renderDocumentQuick(
        view,
        currentView,
        () => renderVersion === version
    );

    if (currentView === "dashboard") {

        await dashboard(version);

        return;

    }

    if (currentView === "settings") {
        view.append(
            hero(
                "SYSTEM WORKSPACE",
                "Dein System.",
                "Lokal. Privat. Unter deiner Kontrolle."
            )
        );

        if (!hasSession()) {
            view.append(sessionRequired());
            return;
        }

        await renderSettings(
            view,
            () => (
                version === renderVersion &&
                hasSession()
            )
        );

        return;
    }


    if (currentView === "export") {
        view.append(
            hero(
                "EXPORT WORKSPACE",
                "Deine Unterlagen.",
                "Vorbereiten. Kontrollieren. Exportieren."
            )
        );

        if (!hasSession()) {
            view.append(sessionRequired());
            return;
        }

        await renderExport(
            view,
            () => (
                version === renderVersion &&
                hasSession()
            )
        );

        return;
    }


    if (currentView === "accounting") {
        view.append(
            hero(
                "ACCOUNTING WORKSPACE",
                "Intelligent kontieren.",
                "Sachkonten. Lernende Regeln. Manuelle Freigabe."
            )
        );

        if (!hasSession()) {
            view.append(sessionRequired());
            return;
        }

        await renderAccounting(
            view,
            () => (
                version === renderVersion &&
                hasSession()
            )
        );

        return;
    }


    if (currentView === "finance") {
        view.append(
            hero(
                "FINANCE WORKSPACE",
                "Deine Finanzen.",
                "Erfassen. Organisieren. Überblick behalten."
            )
        );

        if (!hasSession()) {
            view.append(sessionRequired());
            return;
        }

        await renderFinance(
            view,
            () => (
                version === renderVersion &&
                hasSession()
            )
        );

        return;
    }


    if (currentView === "reviews") {
        view.append(
            hero(
                "DOCUMENT REVIEW",
                "Belege kontrollieren.",
                "Erkennen. Kontrollieren. Freigeben."
            )
        );

        if (!hasSession()) {
            view.append(sessionRequired());
            return;
        }

        await renderReviews(
            view,
            () => (
                version === renderVersion &&
                hasSession()
            )
        );

        return;
    }


    if (currentView === "assistant") {
        view.append(
            hero(
                "PRIVATE AI ASSISTANT",
                "Dein KI-Assistent.",
                "Deine Dokumente. Dein Wissen. Deine KI."
            )
        );

        if (!hasSession()) {
            view.append(sessionRequired());
            return;
        }

        await renderAssistant(
            view,
            () => (
                version === renderVersion &&
                hasSession()
            )
        );

        return;
    }


    if (currentView === "documents") {
        view.append(
            hero(
                "DOCUMENT WORKSPACE",
                "Deine Dokumente.",
                "Importieren. Verstehen. Organisieren."
            )
        );

        if (!hasSession()) {
            view.append(sessionRequired());
            return;
        }

        await renderDocuments(
            view,
            {
                listDocuments,
                uploadDocument,
                downloadDocument
            },
            () => (
                version === renderVersion &&
                hasSession()
            )
        );

        return;
    }




    view.append(

        hero(

            "BELEGFLOW WORKSPACE",

            views[currentView],

            "Dieser Arbeitsbereich folgt im n?chsten Entwicklungsschritt."

        )

    );



    if (!hasSession()) {

        view.append(sessionRequired());

    }

}



document.querySelector("#navigation").addEventListener(

    "click",

    event => {

        const button = event.target.closest("[data-view]");



        if (button) {

            window.location.hash = button.dataset.view;

        }

    }

);



window.addEventListener("hashchange", () => {

    render(window.location.hash.slice(1));

});









let setupMode = false;

let busy = false;



const passwordInput = document.querySelector(

    "#database-password"

);



const confirmInput = document.querySelector(

    "#password-confirm"

);



const submitButton = document.querySelector(

    "#login-submit"

);



const closeButton = document.querySelector(

    "#close-session"

);



const errorBox = document.querySelector(

    "#login-error"

);



function showError(message) {

    errorBox.textContent = message;

    errorBox.hidden = !message;

}



async function openWorkspaceDialog() {

    if (busy || dialog.open || hasSession()) {

        return;

    }



    busy = true;



    try {

        const status = await workspaceStatus();



        setupMode = !status.initialized;



        passwordInput.value = "";

        confirmInput.value = "";



        showError("");



        document.querySelector(

            "#login-title"

        ).textContent = setupMode

            ? "Dein neuer Workspace."

            : "Willkommen zurück.";



        document.querySelector(

            "#login-description"

        ).textContent = setupMode

            ? "Erstelle dein persönliches Passwort."

            : "Melde dich mit deinem Passwort an.";



        document.querySelector(

            "#confirm-section"

        ).hidden = !setupMode;



        confirmInput.disabled = !setupMode;

        confirmInput.required = setupMode;



        passwordInput.autocomplete = setupMode

            ? "new-password"

            : "current-password";



        submitButton.textContent = setupMode

            ? "Workspace erstellen"

            : "Anmelden";



        dialog.showModal();



    } catch (error) {

        notify(error.message);

    } finally {

        busy = false;

    }

}



sessionButton.addEventListener("click", async () => {

    if (busy) {

        return;

    }



    if (!hasSession()) {

        await openWorkspaceDialog();

        return;

    }



    busy = true;

    sessionButton.disabled = true;



    try {

        await workspaceLogout();

        notify("Workspace gesperrt");

    } catch (error) {

        notify("Serverseitige Abmeldung nicht bestätigt.");

    } finally {

        busy = false;

        sessionButton.disabled = false;

        sessionButton.textContent = "Anmelden";

        await render(currentView);

    }

});



closeButton.addEventListener("click", () => {

    if (!busy) {

        dialog.close();

    }

});



dialog.addEventListener("close", () => {

    passwordInput.value = "";

    confirmInput.value = "";

    showError("");

});



dialog.addEventListener("cancel", event => {

    if (busy) {

        event.preventDefault();

    }

});



document.querySelector("#session-form").addEventListener(

    "submit",

    async event => {

        event.preventDefault();



        if (busy) {

            return;

        }



        if (

            passwordInput.value.length < 12 ||

            passwordInput.value.length > 256

        ) {

            showError("Bitte 12 bis 256 Zeichen verwenden.");

            return;

        }



        if (

            setupMode &&

            passwordInput.value !== confirmInput.value

        ) {

            showError("Passwörter stimmen nicht überein.");

            return;

        }



        busy = true;

        submitButton.disabled = true;

        closeButton.disabled = true;



        showError("");



        try {

            const pending = workspaceLogin(

                passwordInput.value,

                setupMode ? confirmInput.value : null

            );



            passwordInput.value = "";

            confirmInput.value = "";



            await pending;



            await api("/api/v2/finance/entries");



            sessionButton.textContent = "Workspace sperren";



            dialog.close();



            if (window.location.hash === "#dashboard") {
                await render("dashboard");
            } else {
                window.location.hash = "dashboard";
            }



            notify("Workspace entsperrt");



        } catch (error) {

            if (hasSession()) {

                try {

                    await workspaceLogout();

                } catch {

                    clearSession();

                }

            }



            sessionButton.textContent = "Anmelden";

            showError(error.message);



        } finally {

            busy = false;

            submitButton.disabled = false;

            closeButton.disabled = false;



            passwordInput.value = "";

            confirmInput.value = "";

        }

    }

);



window.addEventListener("session-expired", () => {

    sessionButton.textContent = "Anmelden";

    render(currentView);

});




async function bootstrapWorkspace() {
    try {
        const authenticated = await restoreSession();

        sessionButton.textContent = authenticated
            ? "Workspace sperren"
            : "Anmelden";

        await render(
            window.location.hash.slice(1)
        );

        if (!authenticated) {
            const status = await workspaceStatus();

            if (!status.initialized) {
                await openWorkspaceDialog();
            }
        }

    } catch (error) {
        clearSession();
        sessionButton.textContent = "Anmelden";

        await render(
            window.location.hash.slice(1)
        );

        notify(error.message);
    }
}

void bootstrapWorkspace();
