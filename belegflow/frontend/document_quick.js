import { focusDocument, getFocus, goTo, clearFocus } from "./flow_context.js";
import { api, listDocuments, hasSession } from "./api.js";

let selectedDocument = null;
let activeCleanup = null;

function element(tag, text, className) {
    const node = document.createElement(tag);

    if (text !== undefined) {
        node.textContent = text;
    }

    if (className) {
        node.className = className;
    }

    return node;
}

function navigate(name) {
    const target = Array.from(
        document.querySelectorAll("[data-view]")
    ).find(node => node.dataset.view === name);

    if (target) {
        target.click();
    }
}

export function clearDocumentPreview() {
    if (activeCleanup) {
        activeCleanup();
        activeCleanup = null;
    }
}

export function clearDocumentSelection() {
    clearDocumentPreview();
    selectedDocument = null;
}

function createButton(text, callback) {
    const button = element(
        "button",
        text,
        "bf-quick-button"
    );

    button.type = "button";
    button.addEventListener("click", callback);

    return button;
}

function validId(value) {
    return typeof value === "string" &&
        /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
}

export function renderDocumentQuick(
    container,
    currentView,
    isCurrent
) {
    clearDocumentPreview();

    if (!hasSession()) {
        clearDocumentSelection();
        return;
    }

    if (currentView !== "documents") {
        return;
    }

    const panel = element(
        "section",
        undefined,
        "bf-quick-panel"
    );

    const heading = element(
        "h2",
        "Beleg Quick-Center"
    );

    const description = element(
        "p",
        "Original ansehen, analysieren und weiterverarbeiten.",
        "bf-quick-description"
    );

    const controls = element(
        "div",
        undefined,
        "bf-quick-controls"
    );

    const selector = element("select");

    selector.setAttribute(
        "aria-label",
        "Dokument auswählen"
    );

    const initial = element(
        "option",
        "Dokument auswählen"
    );

    initial.value = "";

    selector.append(initial);

    const status = element(
        "p",
        "",
        "bf-quick-status"
    );

    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");

    const preview = element(
        "div",
        undefined,
        "bf-quick-preview"
    );

    const result = element(
        "div",
        undefined,
        "bf-quick-result"
    );

    let documents = [];
    let busy = false;
    let objectURL = null;
    let disposed = false;

    const alive = () =>
        !disposed && isCurrent() && hasSession();

    function releaseURL() {
        preview.replaceChildren();

        if (objectURL) {
            URL.revokeObjectURL(objectURL);
            objectURL = null;
        }
    }

    function cleanup() {
        disposed = true;
        releaseURL();
        result.replaceChildren();
        status.textContent = "";
        panel.remove();
    }

    activeCleanup = cleanup;

    function selection() {
        return documents.find(
            doc => doc.id === selector.value
        );
    }

    function updateControls() {
        const disabled = busy || !selection();

        selector.disabled = busy;
        refreshButton.disabled = busy;
        previewButton.disabled = disabled;
        analyzeButton.disabled = disabled;
        reviewButton.disabled = disabled;
    }

    async function perform(task) {
        if (busy || !alive()) {
            return;
        }

        busy = true;
        updateControls();

        try {
            await task();
        } catch (error) {
            if (alive()) {
                status.textContent =
                    error.message || "Vorgang fehlgeschlagen.";
            }
        } finally {
            busy = false;

            if (alive()) {
                updateControls();
            }
        }
    }

    async function refresh() {
        const response = await listDocuments();

        if (!alive()) {
            return;
        }

        const records = Array.isArray(response)
            ? response
            : response.documents;

        if (!Array.isArray(records)) {
            throw new Error(
                "Dokumentenliste konnte nicht gelesen werden."
            );
        }

        documents = records.filter(
            doc => doc && validId(doc.id)
        );

        selector.replaceChildren(initial);

        for (const doc of documents) {
            const option = element(
                "option",
                String(doc.filename || doc.id)
            );

            option.value = doc.id;

            selector.append(option);
        }

        selectedDocument = getFocus().documentId || selectedDocument;
        if (
            selectedDocument &&
            documents.some(
                doc => doc.id === selectedDocument
            )
        ) {
            selector.value = selectedDocument;
        } else {
            selectedDocument = null;
        }

        status.textContent =
            `${documents.length} Dokumente verfügbar.`;

        updateControls();
    }

    async function showPreview() {
        const doc = selection();

        if (!doc) {
            return;
        }

        releaseURL();

        status.textContent =
            "Originaldokument wird geladen...";

        const blob = await api(
            `/api/documents/${doc.id}`,
            { responseType: "blob" }
        );

        if (!alive()) {
            return;
        }

        if (
            !(blob instanceof Blob) ||
            blob.size === 0 ||
            blob.size > 25 * 1024 * 1024
        ) {
            throw new Error(
                "Ungültige Dokumentengröße."
            );
        }

        const bytes = new Uint8Array(
            await blob.slice(0, 16).arrayBuffer()
        );

        if (!alive()) {
            return;
        }

        let mime = null;

        const pdf = bytes.length >= 5 &&
            String.fromCharCode(...bytes.slice(0, 5))
            === "%PDF-";

        const png = bytes.length >= 8 &&
            [137, 80, 78, 71, 13, 10, 26, 10]
                .every((value, i) => bytes[i] === value);

        const jpeg = bytes.length >= 3 &&
            bytes[0] === 255 &&
            bytes[1] === 216 &&
            bytes[2] === 255;

        if (pdf) {
            mime = "application/pdf";
        } else if (png) {
            mime = "image/png";
        } else if (jpeg) {
            mime = "image/jpeg";
        }

        if (!mime) {
            preview.append(
                element(
                    "p",
                    "Keine integrierte Vorschau für dieses Format. Bitte den Originaldownload im Dokumentenarchiv verwenden."
                )
            );

            status.textContent =
                "Original geladen. Vorschau nicht verfügbar.";

            return;
        }

        const safeBlob = blob.slice(
            0,
            blob.size,
            mime
        );

        objectURL = URL.createObjectURL(safeBlob);

        if (mime === "application/pdf") {
            const frame = element("iframe");

            frame.title = "Originalbeleg PDF";
            frame.setAttribute("sandbox", "");
            const fallback = element("a", "PDF herunterladen, falls die Vorschau blockiert wird.");
            fallback.href = objectURL;
            fallback.download = String(doc.filename || "Beleg.pdf");
            preview.append(fallback);
            frame.src = objectURL;

            preview.append(frame);
        } else {
            const image = element("img");

            image.alt =
                "Originalbeleg " + doc.filename;

            image.src = objectURL;

            preview.append(image);
        }

        status.textContent =
            "Originaldokument geladen.";
    }

    async function analyze() {
        const doc = selection();

        if (!doc) {
            return;
        }

        result.replaceChildren();

        status.textContent =
            "Lokale KI analysiert den Beleg...";

        await api(
            `/api/documents/${doc.id}/analyze`,
            { method: "POST" }
        );

        if (!alive()) {
            return;
        }

        const knowledge = await api(
            `/api/documents/${doc.id}/knowledge`
        );

        if (!alive()) {
            return;
        }

        const invoice = knowledge.invoice || {};
        const validation = knowledge.validation || {};

        result.append(
            element("h3", "Analyseergebnis")
        );

        const fields = [
            ["Dokumenttyp", invoice.document_type],
            ["Lieferant", invoice.supplier],
            ["Rechnungsnummer", invoice.invoice_number],
            ["Rechnungsdatum", invoice.invoice_date],
            ["Nettobetrag", invoice.net_amount],
            ["Steuerbetrag", invoice.tax_amount],
            ["Bruttobetrag", invoice.gross_amount],
            ["Währung", invoice.currency]
        ];

        const grid = element(
            "dl",
            undefined,
            "bf-quick-fields"
        );

        for (const [label, value] of fields) {
            const field = element("div");

            field.append(
                element("dt", label),
                element(
                    "dd",
                    value === null ||
                    value === undefined ||
                    value === ""
                        ? "Nicht erkannt"
                        : String(value)
                )
            );

            grid.append(field);
        }

        result.append(grid);

        if (Array.isArray(validation.warnings)) {
            for (const warning of validation.warnings) {
                result.append(
                    element("p", String(warning))
                );
            }
        }

        result.append(
            element(
                "p",
                "KI-Ergebnis bitte vor der Finanzverarbeitung kontrollieren.",
                "bf-quick-description"
            )
        );

        status.textContent =
            "Analyse abgeschlossen. Manuelle Prüfung erforderlich.";
    }

    const refreshButton = createButton(
        "Aktualisieren",
        () => perform(refresh)
    );

    const previewButton = createButton(
        "Original ansehen",
        () => perform(showPreview)
    );

    const analyzeButton = createButton(
        "KI-Analyse",
        () => perform(analyze)
    );

    const reviewButton = createButton(
        "Zur Belegprüfung",
        () => {
            const doc = selection();

            if (doc) {
                selectedDocument = doc.id;
                focusDocument(doc.id);
                goTo("reviews");
            }
        }
    );

    selector.addEventListener("change", () => {
        selectedDocument = selector.value || null;
        if (selectedDocument) focusDocument(selectedDocument);
        else clearFocus();

        releaseURL();
        result.replaceChildren();

        status.textContent = "";
        updateControls();
    });

    controls.append(
        selector,
        refreshButton,
        previewButton,
        analyzeButton,
        reviewButton
    );

    panel.append(
        heading,
        description,
        controls,
        status,
        preview,
        result
    );

    container.append(panel);

    updateControls();

    void perform(refresh);
}

window.addEventListener(
    "session-expired",
    clearDocumentSelection
);

window.addEventListener("workspace-cleared", clearDocumentSelection);
window.addEventListener(
    "pagehide",
    clearDocumentSelection
);
