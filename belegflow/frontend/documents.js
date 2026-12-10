import { focusDocument, focusEntry, getFocus, goTo } from "./flow_context.js";
import { renderAnalysis } from "./analysis_view.js";
import { api, hasSession } from "./api.js";

const SUPPORTED_EXTENSIONS = [
    ".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp",
    ".docx", ".xlsx", ".xml", ".txt", ".csv"
];

function node(tag, className = "", text = "") {
    const item = document.createElement(tag);

    item.className = className;
    item.textContent = text;

    return item;
}

function button(label, handler, primary = false) {
    const item = node(
        "button",
        primary ? "button primary" : "button secondary",
        label
    );

    item.type = "button";
    item.addEventListener("click", handler);

    return item;
}

function sizeLabel(bytes) {
    if (!Number.isFinite(Number(bytes))) {
        return "-";
    }

    if (bytes < 1024) {
        return `${bytes} B`;
    }

    if (bytes < 1024 * 1024) {
        return `${(bytes / 1024).toFixed(1)} KB`;
    }

    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function validId(id) {
    return typeof id === "string" &&
        /^[0-9a-f-]{36}$/i.test(id);
}

export async function renderDocuments(
    container,
    services,
    isCurrent = () => true
) {
    const {
        listDocuments,
        uploadDocument,
        downloadDocument
    } = services;

    if (!hasSession()) {
        return;
    }

    const dropzone = node("section", "document-dropzone");

    const picker = document.createElement("input");

    picker.type = "file";
    picker.multiple = true;
    picker.accept = SUPPORTED_EXTENSIONS.join(",");
    picker.hidden = true;

    const headline = node(
        "h2", "", "Dokumente hinzufügen"
    );

    const description = node(
        "p", "",
        "Dateien hier ablegen oder auf dem Computer auswählen."
    );

    const formats = node(
        "small", "muted",
        "PDF, Bilder (PNG, JPEG, TIFF, WebP), DOCX, XLSX, XML, TXT, CSV / Max. 25 MB je Datei"
    );

    const uploadButton = button(
        "Dateien auswählen",
        () => picker.click(),
        true
    );

    const status = node("p", "muted", "");

    status.setAttribute("role", "status");

    dropzone.append(
        headline,
        description,
        uploadButton,
        picker,
        formats,
        status
    );

    const panel = node("section", "panel");

    const heading = node("div", "panel-header");
    const count = node("small", "muted", "");

    heading.append(
        node("h2", "", "Dokumentenarchiv"),
        count
    );

    const search = document.createElement("input");

    search.type = "search";
    search.placeholder = "Dokumente durchsuchen ...";
    search.setAttribute("aria-label", "Dokumente durchsuchen");

    search.className = "document-search";

    const list = node("div", "document-list");

    panel.append(heading, search, list);
    container.append(dropzone, panel);

    let documents = [];
    let busy = false;

    async function refresh() {
        const result = await listDocuments();

        if (!Array.isArray(result)) {
            throw new Error("Invalid document list");
        }

        documents = result;

        if (isCurrent()) {
            renderList();
        }
    }

    function renderList() {
        if (!isCurrent()) {
            return;
        }

        const query = search.value.toLowerCase();

        const filtered = documents.filter(item =>
            String(item.filename || "")
                .toLowerCase()
                .includes(query)
        );

        count.textContent =
            `${filtered.length} / ${documents.length} Dokumente`;

        list.replaceChildren();

        if (!filtered.length) {
            list.append(
                node(
                    "p", "muted",
                    "Keine Dokumente vorhanden."
                )
            );

            return;
        }

        for (const documentRecord of filtered) {
            const row = node("article", "document-row");

            const info = node("div", "document-info");

            const filename = String(
                documentRecord.filename || "Dokument"
            );

            const id = documentRecord.id;

            info.append(
                node("strong", "", filename),
                node(
                    "small",
                    "muted",
                    sizeLabel(documentRecord.size_bytes)
                )
            );

            const actions = node(
                "div", "document-actions"
            );

            const result = node("div", "document-analysis", ""
            );

            result.hidden = true;

            const download = button(
                "Original",
                async () => {
                    download.disabled = true;

                    try {
                        if (!validId(id)) {
                            throw new Error("Invalid document ID");
                        }

                        await downloadDocument(id, filename);

                    } catch (error) {
                        status.textContent = error.message;
                    } finally {
                        download.disabled = false;
                    }
                }
            );

            const analyze = button(
                "KI analysieren",
                async () => {
                    if (busy) {
                        return;
                    }

                    busy = true;
                    analyze.disabled = true;

                    result.hidden = false;
                    result.textContent =
                        "Lokale KI analysiert das Dokument ...";

                    try {
                        if (!validId(id)) {
                            throw new Error("Invalid document ID");
                        }

                        await api(
                            `/api/documents/${id}/analyze`,
                            { method: "POST" }
                        );

                        const knowledge = await api(
                            `/api/documents/${id}/knowledge`
                        );

                        if (!isCurrent() || !hasSession()) {
                            return;
                        }

                        renderAnalysis(result, knowledge);

                        status.textContent =
                            "Analyse abgeschlossen. Manuelle Prüfung erforderlich.";

                    } catch (error) {
                        result.textContent = error.message;
                    } finally {
                        busy = false;
                        analyze.disabled = false;
                    }
                },
                true
            );

            const showAnalysis = button(
                "Analyse anzeigen",
                async () => {
                    showAnalysis.disabled = true;

                    try {
                        if (!validId(id)) {
                            throw new Error("Invalid document ID");
                        }

                        const data = await api(
                            `/api/documents/${id}/knowledge`
                        );

                        if (!isCurrent() || !hasSession()) {
                            return;
                        }

                        result.hidden = false;

                        renderAnalysis(result, data);

                    } catch {
                        status.textContent =
                            "Keine gespeicherte Analyse verfügbar.";
                    } finally {
                        showAnalysis.disabled = false;
                    }
                }
            );

            const review = button("Zur Belegprüfung", () => {
                if (!isCurrent() || !hasSession() || busy) return;
                focusDocument(id);
                goTo("reviews");
            });
            actions.append(download, analyze, showAnalysis, review);

            row.append(info, actions, result);
            list.append(row);
        }
    }

    async function upload(files) {
        if (busy || !hasSession() || !isCurrent()) {
            return;
        }

        busy = true;
        uploadButton.disabled = true;

        let imported = 0;
        const errors = [];

        try {
            for (const file of files) {
                if (!hasSession() || !isCurrent()) {
                    break;
                }

                status.textContent =
                    `Importiere ${file.name} ...`;

                try {
                    const extension = file.name
                        .slice(file.name.lastIndexOf("."))
                        .toLowerCase();
                    if (!SUPPORTED_EXTENSIONS.includes(extension)) {
                        throw new Error(
                            "Dateityp nicht unterstützt"
                        );
                    }

                    if (
                        file.size === 0 ||
                        file.size > 25 * 1024 * 1024
                    ) {
                        throw new Error(
                            "Dateigröße ungültig"
                        );
                    }

                    await uploadDocument(file);

                    imported += 1;

                } catch (error) {
                    errors.push(
                        `${file.name}: ${error.message}`
                    );
                }
            }

            status.textContent = [
                `${imported} Datei(en) importiert.`,
                ...errors
            ].join(" ");

            if (isCurrent() && hasSession()) {
                await refresh();
            }

        } finally {
            busy = false;
            uploadButton.disabled = false;
            picker.value = "";
        }
    }

    picker.addEventListener(
        "change",
        () => void upload(Array.from(picker.files))
    );

    dropzone.addEventListener("dragover", event => {
        event.preventDefault();
        dropzone.classList.add("drag-active");
    });

    dropzone.addEventListener("dragleave", () => {
        dropzone.classList.remove("drag-active");
    });

    dropzone.addEventListener("drop", event => {
        event.preventDefault();
        dropzone.classList.remove("drag-active");

        void upload(
            Array.from(event.dataTransfer.files)
        );
    });

    search.addEventListener("input", renderList);

    try {
        await refresh();
    } catch (error) {
        status.textContent = error.message;
    }
}
