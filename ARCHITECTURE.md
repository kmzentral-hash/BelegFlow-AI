# BelegFlow AI – implementierte Architektur

Stand: 10.12.2026. Diese Übersicht beschreibt den aktuellen Code in `belegflow/`, nicht einen geplanten Zielzustand.

## Laufzeit und Datenfluss

- `main.py` startet die lokale FastAPI-Anwendung, richtet den Workspace-Lock ein und stellt die lokale Weboberfläche sowie Setup, Anmeldung, Sitzung und Dokumenten-HTTP-Routen bereit.
- `database.py` öffnet den SQLCipher-Arbeitsbereich. Originaldateien, Belegtext, Analyse und Finanzdaten werden in der verschlüsselten Datenbank gespeichert; Prüfsummen erkennen Änderungen an Originalen.
- `vault.py` und `document_parser.py` verwalten Import-/Lesefunktionen und Textgewinnung. Unterstützt werden PDF, PNG/JPEG, TIFF, WebP, DOCX, XLSX, XML, TXT und CSV. Für PDF-/Bild-OCR wird ausschließlich die lokale Ollama-Instanz verwendet.
- `invoice_analysis.py` lässt Ollama strukturierte Rechnungsdaten extrahieren und prüft Datenformat, Pflichtfelder sowie die arithmetische Summe. Die Analyse ist keine Freigabe.
- `invoice_review.py`, `finance_ledger.py`, `accounting.py` und `datev_prepare.py` speichern bestätigte manuelle Entscheidungen, Finanzvorgänge, Kontierungen und DATEV-Vorbereitungen mit Versions-/Historieninformationen.
- `knowledge.py`, `tax_knowledge.py`, `assistant.py` und `orchestrator.py` bilden Dokumentensuche, Chat, Gesprächsspeicher und freigegebene lokale Fachquellen ab. Der Assistent greift nicht selbst auf externe Webseiten zu.
- `export_engine.py` und `datev_prepare.py` erzeugen lokale Finanz- bzw. Vorbereitungsdateien. Exportpakete werden vor der Ausgabe verifiziert; die Dateien sind anschließend nicht automatisch verschlüsselt.
- `frontend/` enthält die acht in `index.html` registrierten Oberflächenbereiche und ruft die jeweiligen lokalen API-Routen auf.

## Sicherheits- und Betriebsgrenzen

- Der Server ist auf Loopback ausgelegt; Host-/Origin-Prüfungen, authentifizierte Browsersitzungen, Ablaufzeit und explizite Bestätigungen schützen schreibende Finanz- und Exportaktionen.
- Uploads sind auf 25 MiB begrenzt. Office-Archive haben zusätzliche Grenzen für Einträge und entpackte Größe; Makros und verschlüsselte Archive werden abgelehnt. Bild-, Seiten- und Extraktionstextlimits sind im Parser definiert.
- Ollama ist optional. Fehlt es oder fehlen benötigte Modelle, schlägt die KI-Funktion fehl; sie liefert keine simulierte Ersatzanalyse.
- DATEV-Daten sind eine manuell geprüfte Vorbereitung. Der Code kennzeichnet `datev_import_verified` und `posted` explizit als `false`; ein erfolgreicher DATEV-Import ist nicht nachgewiesen.
- Das Projekt ist ein Release Candidate für Tests mit synthetischen Daten. Automatisierte Regressionstests ersetzen keine Browser-, Fach- oder Produktivabnahme.

## Code- und Teststruktur

```text
belegflow/                 Anwendung, APIs, Parser, Datenhaltung und UI
belegflow/frontend/        HTML/CSS/JavaScript-Oberfläche
tests/                     Regression, Sicherheit, Export, Fachquellen und Startskript
scripts/quality_gate.py    Dependency- und Regression-Gate
```

Siehe [Funktionsinventar](FUNCTIONS.md) für die tatsächlich vorhandenen Funktionen und ausdrücklich nicht verifizierten Grenzen.
