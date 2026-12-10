# BelegFlow AI – Funktionsinventar

Stand: 10.12.2026 · Umfang: Repository `kmzentral-hash/BelegFlow-AI`.

## Ergebnis der Demo-/Platzhalter-Prüfung

In den geprüften Laufzeitpfaden wurden keine Demo-Routen oder simulierten Erfolgsantworten gefunden. Die Oberflächenaktionen sind mit lokalen API-Routen verbunden. Die `unittest.mock`-Verwendungen liegen in Tests und ersetzen dort gezielt externe Ollama-Aufrufe; sie sind kein Laufzeit-Fallback. Der Release Candidate ist ausdrücklich für synthetische Testdaten gedacht und damit nicht für eine Produktivfreigabe abgenommen.

| Bereich | Tatsächlich implementiert | Grenze / offene Abnahme |
|---|---|---|
| Workspace und Sicherheit | Lokales Setup, Entsperren/Sperren, SQLCipher-Datenbank, authentifizierte Browsersitzung, Ablaufzeit, Loopback-Host-/Origin-Prüfung und Systemdiagnose. | Passwort, Backup und Datenzugriff erfordern lokale Betriebs-/Wiederherstellungsdisziplin; keine Produktivfreigabe. |
| Dokumente | Upload, Größen-/Formatprüfung, Hash-Deduplikation, verschlüsselte Speicherung, Suche nach Dateiname, Integritätsprüfung und Download des Originals. | 25 MiB je Datei. Importformate: PDF, PNG/JPEG, TIFF, WebP, DOCX, XLSX, XML, TXT und CSV. ODT/ODS werden nicht als Analyseformate angeboten. |
| Analyse | PDF-Textgewinnung, Bild-OCR über Ollama, strukturierte lokale Extraktion, Pflichtfeld-/Datums-/Betragssummenprüfungen und Warnungen. | Ollama und passende lokale Modelle sind erforderlich; Ergebnis ist ein Vorschlag und benötigt manuelle Prüfung. Modellqualität ist nicht repräsentativ abgenommen. |
| KI-Assistent | Dokumenten-RAG/Suche, Chatverlauf, finanzielle Zusammenfassung sowie Recherche in manuell importierten, freigegebenen lokalen Fachauszügen. | Keine simulierte KI-Antwort bei fehlendem Modell. Fachquellen werden nicht abgerufen; Freigabe prüft nicht ihre Aktualität. |
| Belegprüfung | Korrigierte Daten mit Bestätigung speichern, freigeben, widerrufen und Änderungshistorie abrufen. | Freigabe ist eine Nutzerentscheidung, keine automatische Steuer-/Buchhaltungsprüfung. |
| Finanzen | Einnahmen-/Ausgabenposten, Zahlungen, Storno, Status, Historie und Zeitraum-Analysen. | Buchhaltungsregeln und steuerliche Freigabe sind nicht automatisch abgedeckt. |
| Kontierung | Nutzergepflegte Konten mit Quelle/Nutzungsnotiz; Vorschläge basieren auf früheren manuellen Zuordnungen; Kontierung mit Bestätigung und Historie. | Kein eingebauter, verbindlicher Kontenrahmen und keine selbstlernende oder fachlich verifizierte Kontierung. |
| Export | Finanzpaket mit CSV, ZIP, PDF, XLSX, JSON-Analyse und Manifest; Verifikation vor Download. | Exportdateien sind nicht automatisch verschlüsselt; Export ist keine Steuererklärung. |
| DATEV-Vorbereitung | Manuelle Kontierung und Buchungsvorbereitung, Vorschau, Prüfliste und CSV-Export für SKR03/SKR04. | `datev_import_verified` und `posted` bleiben `false`. DATEV-Importkonformität ist nicht nachgewiesen. |
| Fachquellen | Erlaubte HTTPS-Quelladresse, Textauszug, Datum und Rechteangabe lokal speichern; nach expliziter Prüfung lokal indexieren und durchsuchen. | Die URL wird nicht abgerufen. Keine Aktualitätsprüfung; nur freigegebene Auszüge dienen als Fachquellen. |
| Wartung | Passwortwechsel sowie bestätigtes Backup, Prüfung und Wiederherstellung sind als lokale Wartungsfunktionen vorhanden. | Wiederherstellung und Releasebetrieb müssen auf einem sauberen Windows-System manuell abgenommen werden. |

## Nicht als echt/abgenommen ausgeben

- DATEV-Import, GoBD-Konformität, Steuerberatung oder automatische steuerliche Freigabe.
- Automatischer Abruf und Aktualitätsnachweis für Gesetze, DATEV-Dokumentation oder sonstige Webseiten.
- Repräsentative OCR-/Extraktionsqualität oder Freigabe für echte Finanzdaten.
- Verschlüsselung exportierter Dateien nach dem Download.
- Anforderungen für XRechnung/ZUGFeRD, Zahlungsabgleich oder fachliche Aufbewahrungs-/Löschregeln ohne zusätzliche Spezifikation.

Die aktuelle Umsetzung und noch offenen Produktabnahmen stehen in [ROADMAP.md](ROADMAP.md); technische Grenzen im [Architekturdokument](ARCHITECTURE.md).
