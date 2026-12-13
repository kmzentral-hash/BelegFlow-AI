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
| M7 – Sicherheits- und Releaseprüfung | Teilweise | Automatisierte Sicherheits-, Finanz-, Export-, Recovery- und Regressionstests vorhanden. `pip-audit` fand am 10.12.2026 keine bekannten Schwachstellen in `requirements-test.txt`; unabhängige Sicherheitsprüfung und Neuinstallation auf sauberem Windows-System bleiben offen. |
| M8 – Distribution | Teilweise | Windows-Startskript und Quellcode-Distribution sind dokumentiert. Vollständige Release-/Lizenzabnahme bleibt offen. |

## Entscheidungen, die weitere Implementierung benötigen

- Anforderungen für DATEV-Importkonformität, GoBD-/Steuerfreigaben und verbindliche Buchungsregeln.
- Fachliche Spezifikation und Quellen für weitere Formate wie XRechnung/ZUGFeRD sowie deren Validierung.
- Produktanforderungen für automatische Quellenaktualisierung, Zahlungsabgleich und Aufbewahrungs-/Löschregeln.
- Abnahme echter Belege und vollständige Browser-/Windows-Releaseprüfung.

## Konkrete Spezifikations- und Abnahmenachweise für M5b

- **XRechnung:** Die [KoSIT-Informationsseite](https://xeinkauf.de/xrechnung/) nennt Version 3.0 als weiterhin gültig bis mindestens 31.07.2027 und Version 4.0 als Vorversion; finale technische Komponenten werden erst für Frühjahr 2027 erwartet. Die [KoSIT-Validator-Konfiguration](https://github.com/itplr-kosit/validator-configuration-xrechnung) verlangt XSD- und Schematron-Artefakte sowie den separaten KoSIT Validator. Vor Implementierung muss feststehen, welche stabile Version, Syntaxen und Validator-Laufzeit unterstützt werden.
- **ZUGFeRD:** Das [FeRD-Infopaket 2.6](https://www.ferd-net.de/publikationen-produkte/publikationen/detailseite/zugferd-26-deutsch) sagt: gültig ab 02.01.2027, mit versions- und profilbezogenen XSD-/Schematron-Artefakten; das Infopaket selbst ist keine Software und der Download setzt die Annahme der Nutzungsbedingungen voraus. Benötigt werden Zielversion, unterstützte Profile, lizenzierter Artefaktbezug und reproduzierbare Positiv-/Negativbelege.
- **DATEV:** Das öffentliche [DATEV-Entwicklerportal](https://developer.datev.de/en/) liefert in dieser Prüfung nur eine JavaScript-App, keine öffentlich lesbare Importformatspezifikation. Für einen DATEV-Importanspruch fehlen eine versionierte offizielle Feld-/Kodierungs-/Buchungsschlüssel-Spezifikation und ein reproduzierbarer Beleg, der sich in einer benannten DATEV-Anwendungsversion tatsächlich importieren lässt. Bis dahin bleibt die vorhandene CSV eine manuelle Vorbereitung, keine Importdatei.
- **Kontierungs-/Steuerregeln:** Benötigt werden autorisierte Kontenrahmen- und Steuerschlüsselquellen sowie bestätigte Regeln für Richtung, Gegenkonto, Rundung und Sonderfälle. Ohne diese Angaben werden keine Buchungsregeln ergänzt.

Das [Funktionsinventar](FUNCTIONS.md) trennt vorhandene Abläufe von Demo-/Testdaten und nicht zugesagten Fähigkeiten.
