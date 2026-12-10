# BelegFlow AI – Umsetzungsstand

Stand: 10.12.2026. Status bezieht sich auf den vorhandenen Quellcode und die vorhandenen Tests; „implementiert“ bedeutet nicht fachlich oder produktiv freigegeben.

| Paket | Stand | Vorhanden / noch offen |
|---|---|---|
| M1 – Konzept und Architektur | Teilweise | Konzept-/Architekturdokumentation vorhanden; fachliche Freigabe und verbindliche Anforderungen sind nicht belegt. |
| M2a – verschlüsselter Workspace | Implementiert, automatisiert geprüft | SQLCipher, Setup/Unlock/Lock, Sitzung, Passwortwechsel sowie Backup/Wiederherstellung mit synthetischen Daten. |
| M2b – Dokumentimport | Implementiert | Größen-/Formatprüfung, Hash-Deduplikation, verschlüsselte Speicherung und Originalabruf. Importierte Dateien können analysiert werden; eine separate Jobqueue ist nicht vorhanden. |
| M3a – Parser und OCR | Implementiert, Modelllaufzeit optional | PDF-Text, lokale OCR für Bilder bzw. bildbasierte PDF-Seiten, DOCX/XLSX/XML/TXT/CSV; Modellverfügbarkeit und repräsentative OCR-Qualität bleiben gesondert abzunehmen. |
| M3b – Extraktion und Review | Implementiert, fachliche Abnahme offen | Lokale Ollama-Extraktion in ein Schema, Plausibilitäts-/Summenprüfung, Korrektur, manuelle Freigabe/Widerruf und Historie. Keine automatische fachliche Freigabe. |
| M4 – Chat und Suche | Implementiert, Ollama optional | Dokumentensuche/-chat, Gesprächsspeicher, Finanz-Zusammenfassung und manuell importierte/freigegebene lokale Fachauszüge. Kein automatischer Webseitenabruf und keine verifizierte Rechtsaktualität. |
| M5a – Finanzexport | Implementiert, automatisiert geprüft | CSV-/ZIP-Paket mit PDF-, XLSX-, JSON- und Manifestdateien; Exportdaten werden vor der Ausgabe verifiziert. Ausgabedateien sind nicht automatisch verschlüsselt. |
| M5b – DATEV/XRechnung/ZUGFeRD | Teilweise / externe Spezifikation nötig | SKR03/SKR04-Kontierung und DATEV-Vorbereitungs-CSV sind implementiert. DATEV-Testimport oder Konformität, XRechnung-/ZUGFeRD-Validierung und externe Fachabnahme sind nicht nachgewiesen. |
| M6 – Oberfläche und Workflow | Implementiert, Browserabnahme offen | Dashboard, Dokumente, Assistent, Belegprüfung, Finanzcenter, Kontierung, Exportcenter und Einstellungen sind an lokale Funktionen angebunden. Vollständige Browser-/Barrierefreiheitsabnahme bleibt offen. |
| M7 – Sicherheits- und Releaseprüfung | Teilweise | Automatisierte Sicherheits-, Finanz-, Export-, Recovery- und Regressionstests vorhanden. Unabhängige Sicherheitsprüfung, aktueller Schwachstellencheck und Neuinstallation auf sauberem Windows-System bleiben offen. |
| M8 – Distribution | Teilweise | Windows-Startskript und Quellcode-Distribution sind dokumentiert. Vollständige Release-/Lizenzabnahme bleibt offen. |

## Entscheidungen, die weitere Implementierung benötigen

- Anforderungen für DATEV-Importkonformität, GoBD-/Steuerfreigaben und verbindliche Buchungsregeln.
- Fachliche Spezifikation und Quellen für weitere Formate wie XRechnung/ZUGFeRD sowie deren Validierung.
- Produktanforderungen für automatische Quellenaktualisierung, Zahlungsabgleich und Aufbewahrungs-/Löschregeln.
- Abnahme echter Belege und vollständige Browser-/Windows-Releaseprüfung.

Das [Funktionsinventar](FUNCTIONS.md) trennt vorhandene Abläufe von Demo-/Testdaten und nicht zugesagten Fähigkeiten.
