const steps = [
    {
        id: "documents",
        number: "01",
        title: "Belege",
        description: "Hochladen und analysieren"
    },
    {
        id: "reviews",
        number: "02",
        title: "Prüfung",
        description: "Ergebnisse freigeben"
    },
    {
        id: "finance",
        number: "03",
        title: "Finanzen",
        description: "Einträge und Zahlungen"
    },
    {
        id: "accounting",
        number: "04",
        title: "Kontierung",
        description: "Konten zuordnen"
    },
    {
        id: "export",
        number: "05",
        title: "Export",
        description: "Unterlagen bereitstellen"
    }
];

const navigationDescriptions = {
    dashboard: "Deine Finanzzentrale",
    documents: "Dokumente erfassen und analysieren",
    assistant: "Fragen an deinen lokalen KI-Assistenten",
    reviews: "Erkannte Belegdaten kontrollieren",
    finance: "Finanzvorgaenge verwalten",
    accounting: "Kontierung vorbereiten",
    export: "Unterlagen zusammenstellen",
    settings: "Anwendung und System verwalten"
};

function element(tag, className, content) {
    const node = document.createElement(tag);

    if (className) {
        node.className = className;
    }

    if (content !== undefined) {
        node.textContent = content;
    }

    return node;
}

function navigate(view) {
    const button = Array.from(
        document.querySelectorAll("[data-view]")
    ).find(node => node.dataset.view === view);

    if (button) {
        button.click();
    }
}

export function renderWorkflow(container, currentView) {
    const panel = element("section", "bf-workflow");

    panel.setAttribute(
        "aria-label",
        "Belegverarbeitung"
    );

    const heading = element(
        "div",
        "bf-workflow-heading"
    );

    const headingText = element("div");

    headingText.append(
        element(
            "div",
            "bf-workflow-eyebrow",
            "DEIN ARBEITSABLAUF"
        ),
        element(
            "div",
            "bf-workflow-caption",
            navigationDescriptions[currentView]
            || "BelegFlow AI"
        )
    );

    heading.append(headingText);
    panel.append(heading);

    const track = element(
        "nav",
        "bf-workflow-track"
    );

    track.setAttribute(
        "aria-label",
        "Verarbeitungsschritte"
    );

    for (const step of steps) {
        const button = element(
            "button",
            "bf-workflow-step"
        );

        button.type = "button";

        if (step.id === currentView) {
            button.classList.add("is-active");

            button.setAttribute(
                "aria-current",
                "step"
            );
        }

        const number = element(
            "span",
            "bf-workflow-number",
            step.number
        );

        const content = element(
            "span",
            "bf-workflow-content"
        );

        content.append(
            element(
                "strong",
                "",
                step.title
            ),
            element(
                "small",
                "",
                step.description
            )
        );

        button.append(number, content);

        button.addEventListener(
            "click",
            () => navigate(step.id)
        );

        track.append(button);
    }

    panel.append(track);
    container.append(panel);
}