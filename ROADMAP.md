# BelegFlow AI – Roadmap
Stand: 05.12.2026 · Planung v0.1 · MIT für eigenen Code

| ID | Priorität | Abhängigkeit | Arbeitspaket / Abnahmekriterium | Status / Nachweis |
|---|---|---|---|---|
| M1 | P0 | – | Masterkonzept, Architektur, Datenmodell und Risiken dokumentiert | Entwurf erstellt; Freigabe offen |
| M2a | P0 | M1 | Windows-Prototyp: verschlüsselte DB, Schlüsselverwaltung, FTS, Neustart und Restore | Offen; Integrationstest |
| M2b | P0 | M2a | Import PDF/Bild, Originalhash, atomare Ablage, Duplikate, Limits | Offen; synthetische Fixtures |
| M3a | P0 | M2b | PDF-Text, OCR DE/EN, sichere Office-/XML-Parser | Offen; Format- und Negativtests |
| M3b | P0 | M3a | Strukturierte Extraktion, Quellenpositionen, Betragsvalidierung, Review | Offen; Sollwertvergleich |
| M4 | P0 | M3b | Lokaler Fachchat, FTS, freigegebene Abfragen, Quellen, Offline-Modus | Offen; Abfrage- und Injectiontests |
| M5a | P0 | M3b | CSV/ZIP mit Originalen, Manifest, prüfbaren Summen | Offen; Export-Roundtrip |
| M5b | P1 | M5a | XRechnung/ZUGFeRD validieren, DATEV-Testimport, Fachprüfung | Offen; externe Abnahme |
| M6 | P0 | M2b,M4,M5a | Responsive UI, Review, Suche, Chat, Export und Einstellungen | Offen; E2E/Barrierefreiheit |
| M7 | P0 | M6 | Sicherheitsprüfung, Backup/Restore, Lizenzinventar, Windows-Neuinstallation | Offen; Testprotokoll |
| M8 | P0 | M7 | start.bat, Doku, ZIP, Hash, GitHub-Freigabe | Offen; Release-Gate |

P0 = MVP / Release-Gate; P1 = Erweiterung, keine Behauptung fertiger DATEV- oder GoBD-Konformität. Weitere Formate, Kamera/Scanner und semantische Suche werden nach M3/M4 anhand der Kompatibilität ergänzt. Kein produktiver Einsatz mit echten Finanzdaten vor bestandener Sicherheitsabnahme.
