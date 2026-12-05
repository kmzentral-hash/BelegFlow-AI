
import {
    api,
    hasSession,
    workspaceLogout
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
        primary
            ? "button primary"
            : "button secondary",
        text
    );

    node.type = "button";
    node.addEventListener("click", handler);

    return node;
}

function size(value) {
    if (
        value === null ||
        value === undefined
    ) {
        return "-";
    }

    const number = Number(value);

    if (!Number.isFinite(number) || number < 0) {
        return "-";
    }

    const units = ["B", "KB", "MB", "GB", "TB"];

    let amount = number;
    let index = 0;

    while (
        amount >= 1024 &&
        index < units.length - 1
    ) {
        amount /= 1024;
        index += 1;
    }

    return new Intl.NumberFormat("de-DE", {
        maximumFractionDigits: 2
    }).format(amount) + " " + units[index];
}

function metric(label, value, note = "") {
    const node = el("article", "system-metric");

    node.append(
        el("small", "muted", label),
        el("strong", "", String(value ?? "-")),
        el("small", "muted", note)
    );

    return node;
}

export async function renderSettings(
    container,
    isCurrent = () => true
) {
    if (!hasSession()) {
        return;
    }

    let busy = false;

    function active() {
        return isCurrent() && hasSession();
    }

    const status = el("p", "muted", "");

    status.setAttribute("role", "status");

    const overview = el(
        "section", "system-panel"
    );

    const metrics = el(
        "div", "system-grid"
    );

    const aiPanel = el(
        "section", "system-panel"
    );

    const modelList = el(
        "div", "system-model-list"
    );

    const aiStatus = el(
        "p", "muted", "Noch nicht geprüft."
    );

    const securityPanel = el(
        "section", "system-panel"
    );

    const securityInfo = el(
        "div", "system-grid"
    );

    const diagnosticPanel = el(
        "details", "system-panel"
    );

    const diagnostics = el(
        "pre", "system-diagnostics"
    );

    diagnosticPanel.append(
        el("summary", "", "Technische Diagnosedaten"),
        diagnostics
    );

    async function refresh() {
        if (busy || !active()) {
            return;
        }

        busy = true;
        refreshButton.disabled = true;

        status.textContent =
            "Lokale Systemdiagnose wird ausgeführt ...";

        try {
            const data = await api(
                "/api/v2/system/status"
            );

            if (!active()) {
                return;
            }

            const runtime = data.runtime || {};
            const database = data.database || {};
            const security = data.security || {};
            const ollama = data.ollama || {};

            metrics.replaceChildren(
                metric(
                    "Betriebssystem",
                    runtime.operating_system,
                    runtime.architecture
                ),
                metric(
                    "Python Runtime",
                    runtime.python
                ),
                metric(
                    "Datenbankgröße",
                    size(database.size_bytes)
                ),
                metric(
                    "Freier Speicher",
                    size(database.disk_free_bytes)
                )
            );

            securityInfo.replaceChildren(
                metric(
                    "Datenbankzugriff",
                    database.accessible
                        ? "Verifiziert"
                        : "Nicht verfügbar"
                ),
                metric(
                    "Verschlüsselungsengine",
                    database.cipher_version
                        ? "SQLCipher " + database.cipher_version
                        : "Nicht verifiziert"
                ),
                metric(
                    "Server-Sitzungsdauer",
                    security.session_timeout_seconds
                        ? security.session_timeout_seconds / 60 + " Minuten"
                        : "-"
                )
            );

            aiStatus.textContent = ollama.available
                ? "Ollama erreichbar / Version "
                    + (ollama.version || "-")
                : "Ollama derzeit nicht erreichbar.";

            aiStatus.className = ollama.available
                ? "system-positive"
                : "system-warning";

            modelList.replaceChildren();

            const models = Array.isArray(ollama.models)
                ? ollama.models
                : [];

            for (const model of models) {
                const row = el(
                    "article", "system-model"
                );

                row.append(
                    el(
                        "strong",
                        "",
                        String(model.name)
                    ),
                    el(
                        "small",
                        "muted",
                        size(model.size_bytes)
                    )
                );

                modelList.append(row);
            }

            if (!models.length) {
                modelList.append(
                    el(
                        "p",
                        "muted",
                        "Keine Modelle verfügbar."
                    )
                );
            }

            diagnostics.textContent = JSON.stringify(
                data, null, 2
            );

            status.textContent =
                "Systemdiagnose abgeschlossen.";

        } catch (error) {
            if (active()) {
                status.textContent = error.message;
            }
        } finally {
            busy = false;
            refreshButton.disabled = false;
        }
    }

    const refreshButton = btn(
        "Systemdiagnose aktualisieren",
        () => void refresh(),
        true
    );

    overview.append(
        el("h3", "", "Systeminformationen"),
        metrics,
        refreshButton
    );

    aiPanel.append(
        el("h3", "", "Lokale KI-Infrastruktur"),
        aiStatus,
        modelList
    );

    const lockButton = btn(
        "Workspace jetzt sperren",
        async () => {
            if (busy || !active()) {
                return;
            }

            lockButton.disabled = true;

            try {
                await workspaceLogout();
            } catch {
                // Local data is still cleared from the UI.
            } finally {
                window.dispatchEvent(
                    new Event("session-expired")
                );
            }
        },
        true
    );

    securityPanel.append(
        el("h3", "", "Sicherheit und Datenschutz"),
        securityInfo,
        el(
            "p",
            "muted",
            "Die Datenbank wird lokal gespeichert. "
            + "KI-Anfragen verwenden den lokalen Ollama-Dienst."
        ),
        el(
            "p",
            "system-warning",
            "Heruntergeladene Dokumente und Exportdateien "
            + "liegen außerhalb des verschlüsselten Workspace."
        ),
        lockButton
    );

    const applicationPanel = el(
        "section", "system-panel"
    );

    applicationPanel.append(
        el("small", "system-kicker", "STUDIO M360"),
        el("h2", "", "BelegFlow AI"),
        el(
            "p",
            "muted",
            "Lokale Dokumenten- und Finanzverwaltung."
        ),
        el(
            "p",
            "muted",
            "Entwicklungsstand: M6.9A"
        )
    );

    container.append(
        status,
        overview,
        aiPanel,
        securityPanel,
        applicationPanel,
        diagnosticPanel
    );

    await refresh();
}
