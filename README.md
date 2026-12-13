# BelegFlow AI

Intelligente Belegverarbeitung, Buchhaltungsvorbereitung und Dokumentenarchivierung – lokal, verschlüsselt und mit lokaler KI.

**Ein Open-Source-Tool von MausOrbit** · Tool 05 von 5

1. Python 3.13 (64 Bit) installieren. Administrative Rechte, Docker und Abonnements sind für BelegFlow nicht erforderlich.
2. Quellcode auschecken oder die Quellcode-ZIP unter [Releases](https://github.com/kmzentral-hash/BelegFlow-AI/releases) vollständig entpacken.
3. start.bat per Doppelklick ausführen. Beim ersten Start werden die gepinnten Python-Abhängigkeiten in einer projektlokalen Umgebung installiert. Dafür ist Internetzugriff auf PyPI nötig. Das Skript respektiert die PowerShell-Ausführungsrichtlinie.
4. Eine neue verschlüsselte Ablage mit Testdaten einrichten und das Passwort sicher verwahren.

**Release Candidate `v1.0.0-rc2`** – kein finales Produktivrelease.

Die [historische RC2-Abnahme](RELEASE_ACCEPTANCE.md) vom 05.12.2026 dokumentiert:

- Automatisierte Tests: 29/29 PASS
- Abhängigkeitskonsistenz: PASS
- Bekannte Abhängigkeitsschwachstellen: 0 erkannt
- Heuristischer Secret-Scan: 0 Funde
- Datenbankverschlüsselung, Sitzungssicherheit, Finanzexport, Passwortrotation sowie Backup und Wiederherstellung: PASS

Noch offen vor einer uneingeschränkten Produktivfreigabe:

- Manuelle Browser-Abnahme
- Abschließende Prüfung der Drittanbieter-Lizenzpflichten
- Exakter Herkunftsnachweis der verwendeten Modellvarianten

Uneingeschränkte Produktivfreigabe: **ausstehend**.

Der aktuelle Arbeitsstand und die noch offenen Prüfungen sind in der [Wiederholungsabnahme](CURRENT_ACCEPTANCE.md) dokumentiert. Das vorhandene RC2-Archiv enthält die neueren Starter-Änderungen nicht.

## Funktionen

- Finanz-Dashboard
- Dokumentenverwaltung mit Vorschau
- Lokale OCR und Rechnungsanalyse über Ollama
- Lokaler KI-Assistent mit RAG über eigene Belege
- Prüfung und Freigabe von Rechnungen durch den Anwender
- Finanzjournal, Zahlungen und Kontierung
- Exporte als PDF, Excel, CSV und ZIP
- Systemdiagnose und geführte Workflow-Navigation
- SQLCipher-verschlüsselter Arbeitsbereich
- Loopback-only Anwendungsserver mit authentifizierten Browser-Sitzungen
- Windows-Starter (`start.bat`)

## Lokale KI mit Ollama

BelegFlow AI nutzt ausschließlich eine lokale Ollama-Instanz (`127.0.0.1:11434`):

| Aufgabe | Modell | Lizenz (laut Abnahme) |
|---|---|---|
| OCR | `glm-ocr` | MIT (upstream) |
| Embeddings / Suche | `nomic-embed-text-v2-moe` | Apache-2.0 (upstream) |
| Assistent / Analyse | `gemma4` | Apache-2.0 (lokale Metadaten) |

Modellgewichte sind nicht Bestandteil des Repositories und müssen lokal über Ollama bereitgestellt werden. KI-Ergebnisse sind unverbindlich und ersetzen keine fachliche oder steuerliche Prüfung.

## Schnellstart (Windows)

Voraussetzungen:

- Windows
- Python 3.13
- Ollama mit den oben genannten Modellen (für OCR und KI-Funktionen)

Start:

    start.bat

Der Starter prüft, ob bereits eine Instanz läuft, legt bei Bedarf eine lokale Python-Umgebung (`.venv`) an, installiert die versionierten Abhängigkeiten aus `requirements.txt` und öffnet das Dashboard. Standard ist `http://127.0.0.1:8765/ui/`. Ist dieser Port belegt, wählt Windows einen freien lokalen Port; BelegFlow zeigt die tatsächliche Adresse an. Ein fremder Dienst bleibt unverändert. Ein erneuter Start öffnet dieselbe verifizierte BelegFlow-Instanz für diesen Arbeitsbereich.

`start.bat --no-browser` startet ohne Browser. `start.bat --check-only` prüft ausschließlich die vorhandene lokale Python-Umgebung und ihre Abhängigkeiten: kein Server, kein Browser, kein Datenbank- oder Modellzugriff, keine Downloads. `start.bat --help` zeigt die Optionen. Die Codes sind `0` bei Erfolg, `1` bei fehlender Laufzeit im Prüfmodus und `2` bei ungültigen Optionen; beim normalen Start wird der Rückgabecode der Laufzeit weitergegeben.

Wenn die lokale Python-Umgebung intakt ist, ruft die Batchdatei sie direkt auf. Nur Einrichtung oder Reparatur nutzen das PowerShell-Skript und respektieren die Windows-Ausführungsrichtlinie.

Es werden keine Docker-Installation, keine Administratorrechte und kein Abonnement benötigt. Für die Erstinstallation der Abhängigkeiten ist eine Internetverbindung erforderlich.

## Gemeinsame Produktphilosophie von MausOrbit

| Grundsatz | Stand in BelegFlow AI `v1.0.0-rc2` |
|---|---|
| Open Source unter MIT-Lizenz | Umgesetzt (siehe [LICENSE](LICENSE)) |
| Lokale KI mit Ollama | Umgesetzt (OCR, Embeddings, Assistent) |
| Datenschutz und Offline-First | Umgesetzt – lokaler Betrieb, verschlüsselte Datenbank; Ollama-Modelle müssen lokal vorhanden sein |
| Intelligente, selbstheilende `start.bat` | Teilweise – Instanzerkennung und automatische Einrichtung der Python-Umgebung |
| Keine Docker-Pflicht | Umgesetzt |
| Keine verpflichtenden Abonnements | Umgesetzt |
| Eigenständiges GitHub-Repository | Umgesetzt (`kmzentral-hash/BelegFlow-AI`) |
| Kostenfreie kommerzielle Nutzbarkeit des eigenen Quellcodes | Umgesetzt im Rahmen der MIT-Lizenz |

## Grenzen

- Exportierte Dateien werden nicht automatisch verschlüsselt.
- Die DATEV-Vorbereitung ist kein verifizierter DATEV-Import.
- Die Software ersetzt keine Steuer- oder Buchhaltungsberatung.
- Verteilung nur als Quellcode, ohne gebündelte Modellgewichte oder Python-Binärumgebung.
- Konsolentitel, UI und Metadaten sind vollständig auf **MausOrbit** aktualisiert.

## Lokale Fachquellen

- [Architektur](ARCHITECTURE.md)
- [Roadmap](ROADMAP.md)
- [Tests](TESTING.md)
- [Release-Abnahme](RELEASE_ACCEPTANCE.md)
- [Release Notes](RELEASE_NOTES.md)
- [Sicherheit](SECURITY.md)
- [Mitwirken](CONTRIBUTING.md)
- [Drittanbieter-Hinweise](THIRD_PARTY_NOTICES.md)

- Exportierte Dateien sind nicht automatisch verschlüsselt.
- Die DATEV-Vorbereitung ist kein nachgewiesener DATEV-Import. BelegFlow ersetzt keine Steuer- oder Buchhaltungsberatung.
- OCR und Beleganalyse wurden mit künstlichen Einzelbelegen geprüft. Das ist keine repräsentative Qualitäts- oder fachliche Abnahme. KI-Ergebnisse vor Verwendung prüfen.

Der eigene Quellcode steht unter der MIT-Lizenz (siehe [LICENSE](LICENSE)). Drittanbieter-Software und KI-Modelle behalten ihre jeweiligen Lizenzen.

## Die 5 Open-Source-Tools von MausOrbit

| Nr. | Software | Funktion |
|---|---|---|
| 01 | UpdatePilot AI | Intelligente Software- und Systemupdates |
| 02 | PerformancePilot AI | KI-gestützte PC- und Systemoptimierung |
| 03 | BackupPilot AI | Automatisierte Datensicherung und Wiederherstellung |
| 04 | LocalOffice AI | Lokale KI-Office-Suite mit Dokumenten- und Wissensmanagement |
| 05 | BelegFlow AI | Intelligente Belegverarbeitung, Buchhaltungsvorbereitung und Dokumentenarchivierung |

**MausOrbit** (vormals STUDIO M360) · https://github.com/kmzentral-hash

