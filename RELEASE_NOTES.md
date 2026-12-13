# BelegFlow AI v1.0.0-rc4

Windows-Vorschau zum Testen mit synthetischen Daten.

- Lokale Fachquellen als Text mit URL, Datum und Nutzungsrechten in einen geschützten Arbeitsbereich importieren.
- Ungeprüfte Quellen werden nicht indexiert. Erst die bestätigte Freigabe indexiert den geprüften Textauszug mit dem lokal vorhandenen Ollama-Modell.
- Fachfragen verweisen auf passende freigegebene Auszüge oder melden, dass keine passende Quelle vorhanden ist. Es wird keine ungestützte Fachauskunft erzeugt.
- Kein automatischer Webseitenabruf, keine bestätigte Rechtsaktualität und keine Steuer- oder DATEV-Freigabe.

## BelegFlow AI v1.0.0-rc3

Windows-Vorschau als Quellcode zur Prüfung mit synthetischen Testdaten.

- start.bat unterstützt einen reinen Laufzeitcheck und einen Start ohne Browser.
- Belegte Standardports werden ohne Änderung am fremden Dienst umgangen; dieselbe laufende Instanz wird für den Arbeitsbereich erkannt.
- Host- und Origin-Prüfungen folgen dem tatsächlich gewählten Loopback-Port.
- Quellcode-ZIP ohne Belege, Datenbanken, Python-Binärpakete oder Modellgewichte.

Vor einer Produktivfreigabe sind weitere Abnahmen erforderlich. Exportdateien sind nicht automatisch verschlüsselt. Die DATEV-Vorbereitung ist kein nachgewiesener DATEV-Import.

## Historische Notizen

### BelegFlow AI v1.0.0-rc1

## Features

- Financial dashboard
- Document management and preview
- Local OCR and invoice analysis
- Local AI assistant and RAG
- Invoice review and approval
- Financial ledger and payments
- Account assignment
- PDF, Excel, CSV and ZIP exports
- System diagnostics
- Guided workflow navigation
- Windows launcher
- Experimental offline maintenance center

## Release status

Release candidate, not final production release.

## Pending acceptance

- Full browser workflow validation
- Secure recovery and password rotation
- Fresh-machine installation
- Dependency and license audit
- Final security review
