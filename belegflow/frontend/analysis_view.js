
function element(tag, className = "", text = "") {
    const item = document.createElement(tag);

    item.className = className;
    item.textContent = text;

    return item;
}

const documentTypes = {
    invoice: "Rechnung",
    receipt: "Kassenbeleg",
    credit_note: "Gutschrift",
    bank_statement: "Kontoauszug",
    contract: "Vertrag",
    other: "Allgemeines Dokument"
};

function field(label, value) {
    const item = element("div", "analysis-field");

    item.append(
        element("small", "muted", label),
        element(
            "strong",
            "",
            value === null ||
            value === undefined ||
            value === ""
                ? "Nicht erkannt"
                : String(value)
        )
    );

    return item;
}

function amount(value, currency) {
    if (
        value === null ||
        value === undefined ||
        value === ""
    ) {
        return "Nicht erkannt";
    }

    return `${String(value).replace(".", ",")} ${currency || ""}`.trim();
}

export function renderAnalysis(container, data) {
    container.replaceChildren();
    container.hidden = false;

    const invoice = data.invoice || {};
    const validation = data.validation || {};

    const documentType = invoice.document_type || "other";

    const header = element("div", "analysis-heading");

    header.append(
        element("small", "analysis-kicker", "DOCUMENT INTELLIGENCE"),
        element(
            "h2",
            "",
            documentTypes[documentType] || "Unbekannter Dokumententyp"
        ),
        element(
            "p",
            "muted",
            "KI-Analyse - manuelle Prüfung erforderlich"
        )
    );

    container.append(header);

    const metadata = element("div", "analysis-grid");

    metadata.append(
        field("Dokumententyp", documentTypes[documentType] || documentType),
        field("KI-Modell", data.model || data.analysis_model),
        field("Kategorie", invoice.category)
    );

    container.append(metadata);

    if (documentType === "invoice" ||
        documentType === "receipt" ||
        documentType === "credit_note") {

        const financial = element("div", "analysis-amounts");

        financial.append(
            field("Nettobetrag", amount(invoice.net_amount, invoice.currency)),
            field("Umsatzsteuer", amount(invoice.tax_amount, invoice.currency)),
            field("Gesamtbetrag", amount(invoice.gross_amount, invoice.currency))
        );

        container.append(financial);

        const details = element("div", "analysis-grid");

        details.append(
            field("Aussteller", invoice.supplier),
            field("Empfänger", invoice.customer),
            field("Rechnungsnummer", invoice.invoice_number),
            field("Rechnungsdatum", invoice.invoice_date),
            field("Fälligkeit", invoice.due_date),
            field(
                "Steuersatz",
                invoice.tax_rate == null
                    ? null
                    : `${invoice.tax_rate} %`
            )
        );

        container.append(details);
    }

    const review = element("section", "analysis-review");

    const statuses = {
        passed: "Rechnerische Prüfung bestanden",
        failed: "Rechnerische Abweichung erkannt",
        not_checked: "Nicht rechnerisch geprüft"
    };

    review.append(
        element("h3", "", "Prüfstatus"),
        element(
            "p",
            "",
            statuses[validation.arithmetic_status]
                || "Keine rechnerische Bewertung vorhanden"
        ),
        element(
            "p",
            "muted",
            "Das KI-Ergebnis ist nicht automatisch freigegeben."
        )
    );

    if (Array.isArray(validation.warnings)) {
        for (const warning of validation.warnings) {
            review.append(
                element(
                    "p",
                    "analysis-warning",
                    String(warning)
                )
            );
        }
    }

    container.append(review);

    const textPanel = element("details", "analysis-text-panel");

    textPanel.append(
        element("summary", "", "Extrahierten Dokumententext anzeigen"),
        element(
            "pre",
            "analysis-extracted-text",
            String(data.text || data.extracted_text || "Kein Text vorhanden.")
        )
    );

    container.append(textPanel);

    const technical = element("details", "analysis-text-panel");

    technical.append(
        element("summary", "", "Technische Analysedaten"),
        element(
            "pre",
            "analysis-extracted-text",
            JSON.stringify(data, null, 2)
        )
    );

    container.append(technical);
}
