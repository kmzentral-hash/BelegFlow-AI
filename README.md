# BelegFlow AI

Lokale Belegverarbeitung unter Windows: Dokumente importieren, suchen, prüfen und für die Buchhaltung aufbereiten. Der Arbeitsbereich ist mit SQLCipher verschlüsselt. Lokale KI über Ollama ist optional.

**Release Candidate v1.0.0-rc4**: zum Ausprobieren mit Testdaten, kein Produktivrelease.

## Start unter Windows

1. Python 3.13 (64 Bit) installieren. Administrative Rechte, Docker und Abonnements sind für BelegFlow nicht erforderlich.
2. Quellcode auschecken oder die Quellcode-ZIP unter [Releases](https://github.com/kmzentral-hash/BelegFlow-AI/releases) vollständig entpacken.
3. start.bat per Doppelklick ausführen. Beim ersten Start werden die gepinnten Python-Abhängigkeiten in einer projektlokalen Umgebung installiert. Dafür ist Internetzugriff auf PyPI nötig. Das Skript respektiert die PowerShell-Ausführungsrichtlinie.
4. Eine neue verschlüsselte Ablage mit Testdaten einrichten und das Passwort sicher verwahren.

Der Standardport ist 8765. Falls er belegt ist, wählt das Betriebssystem einen freien Loopback-Port. Die tatsächlich verwendete Adresse wird angezeigt. Ein erneuter Start öffnet die laufende Anwendung desselben Arbeitsbereichs; ein fremder Dienst bleibt unverändert.

- start.bat --no-browser startet ohne Browser.
- start.bat --check-only prüft die vorhandene lokale Laufzeit ohne Installation, Datenbankzugriff oder Serverstart.
- start.bat --help zeigt die Optionen.

## Funktionen

- Lokale Dokumentenverwaltung, sichere Parser für PDF/Bilder/Office/XML und Beleganalyse
- Manuelle Rechnungsprüfung, Finanzjournal, Zahlungen und Kontierung
- Finanzpaket als PDF, Excel, CSV, JSON und ZIP; DATEV-Vorbereitung mit manueller Prüfung
- Verschlüsselter Arbeitsbereich, authentifizierte Browsersitzung, Backups und lokaler Server
- Acht verbundene UI-Bereiche; vollständiges [Funktionsinventar mit Grenzen](FUNCTIONS.md)

Für lokale OCR, semantische Suche und den Assistenten können glm-ocr, nomic-embed-text-v2-moe und gemma4 in einer lokalen Ollama-Instanz bereitgestellt werden. Die App verbindet sich dafür nur mit 127.0.0.1:11434. Modellgewichte und Python-Binärpakete sind nicht gebündelt. Die jeweiligen Modell- und Drittanbieterlizenzen gelten separat.

## Lokale Fachquellen

Im KI-Assistenten unter **Lokale Fachquellen** einen erlaubten, lokal vorliegenden Textauszug mit Quellenadresse, Stand und Nutzungsrechten als Entwurf speichern. BelegFlow ruft die Adresse nicht ab. Erst nach Sichtprüfung und ausdrücklicher Freigabe indexiert das lokale Ollama-Modell den Auszug. Ohne passende freigegebene Quelle liefert der Assistent keine aus Modellwissen generierte Fachauskunft. Eine Freigabe ist keine Bestätigung der rechtlichen Aktualität. Keine individuellen Belege oder personenbezogenen Daten als Fachquelle verwenden.

## Grenzen

- Exportierte Dateien sind nicht automatisch verschlüsselt.
- Die DATEV-Vorbereitung ist kein nachgewiesener DATEV-Import. BelegFlow ersetzt keine Steuer- oder Buchhaltungsberatung.
- OCR und Beleganalyse wurden mit künstlichen Einzelbelegen geprüft. Das ist keine repräsentative Qualitäts- oder fachliche Abnahme. KI-Ergebnisse vor Verwendung prüfen.

## Quellen und Lizenz

[Release Notes](RELEASE_NOTES.md) · [Testanleitung](TESTING.md) · [Architektur](ARCHITECTURE.md) · [Sicherheit](SECURITY.md) · [Drittanbieter-Hinweise](THIRD_PARTY_NOTICES.md)

Eigener Quellcode unter der [MIT-Lizenz](LICENSE). Weitere lokale Projekte im [Mauswerk-AI-Portfolio](https://kmzentral-hash.github.io/portfolio-website/).
