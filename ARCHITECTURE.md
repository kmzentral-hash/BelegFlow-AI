# Architektur – Entwurf

## Module
- `api`: Loopback-HTTP, Sitzung, CSRF/Origin-Prüfung, Uploadlimits.
- `vault`: verschlüsselte Originale, SHA-256, atomare Ablage und Recovery.
- `db`: Migrationen, Transaktionen, verschlüsselte FTS-Suche.
- `ingest`: Jobqueue, Typprüfung, Deduplikation, Parser-Prozesse mit Limits.
- `extract`: OCR, strukturierte E-Rechnungen, Modelladapter, Validierung.
- `review`: Versionierung, manuelle Freigabe, Konfliktprüfung.
- `assistant`: Lesewerkzeuge, Fachquellen, Belegreferenzen, keine freie SQL-Ausführung.
- `export`: CSV/ZIP, später validierter DATEV-Adapter.
- `audit`: Ereignisse, Hashverkettung, externe Sicherung von Prüfpunkten.
- `backup`: konsistenter DB-/Vault-Snapshot und geprüfter Restore.

## Datenmodell (logisch, keine fertige SQL-Migration)
| Entität | Kernfelder |
|---|---|
| documents | UUID, SHA256, MIME, Originalname, Größe, Importzeit, Vault-Referenz, Status |
| document_versions | UUID, Dokument-ID, Vorgänger, Bearbeiter, Zeit, Grund |
| pages | Dokument-ID, Seitennummer, Text, Extraktionsmethode |
| invoices | Version-ID, Typ, Nummer, Aussteller, Datum, Fälligkeit, Währung, Netto/Steuer/Brutto, Zahlungsstatus |
| tax_lines | Rechnungs-ID, Satz, Bemessungsgrundlage, Steuerbetrag, Befreiungsgrund |
| field_evidence | Version-ID, Feld, Seite/XML-Pfad, Textspanne, Sicherheit, Prüfer |
| payments | UUID, Datum, Betrag, Währung, Quelle |
| payment_allocations | Zahlungs-ID, Rechnungs-ID, Teilbetrag |
| jobs | UUID, Dokument-ID, Zustand, Versuche, Fehlercode |
| audit_events | Sequenz, Akteur, Zeit, Aktion, Objekt-ID, vorheriger Hash, Hash |
| exports | UUID, Zeitraum, Formatversion, Manifesthash, Zeit |
| knowledge_sources | URL, Titel, Rechtsstand, Abrufdatum, Prüfsumme |

Geld als Integer in kleinster Währungseinheit plus Währung und definierter Rundung; Steuersätze als Dezimalwerte. Keine Summierung verschiedener Währungen ohne explizite Umrechnung. Unbekannt ist NULL, nicht null Euro. FTS und KI-Ableitungen bleiben verschlüsselt. Zahlungsstatus ohne Zahlungsnachweis als unbekannt kennzeichnen.

## Projektstruktur (geplant)
```
belegflow-app/
  backend/belegflow/{api,vault,db,ingest,extract,review,assistant,export,audit,backup}/
  frontend/src/
  tests/{unit,integration,e2e,fixtures}/
  scripts/{bootstrap.ps1,healthcheck.ps1}
  start.bat
  README.md
  LICENSE
  SECURITY.md
  .env.example
```

## Zustände
imported -> queued -> processing -> needs_review -> approved -> exported; failed mit Fehlercode und begrenztem Retry. Export ist ein eigenes Ereignis, keine irreversible Sperre. Korrekturen erzeugen neue Versionen. Originale bleiben unverändert; Lösch-/Aufbewahrungspolitik muss fachlich geprüft werden.
