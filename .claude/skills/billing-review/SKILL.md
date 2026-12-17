---
name: billing-review
allowed-tools: Read, Grep, Glob, Bash(git diff *), Bash(git status *), Bash(git ls-files *), Bash(rg *)
description: Prüft die eigenen Änderungen (Branch und Arbeitsverzeichnis) gegen docs/team-standards.md und gibt die Befunde als Liste mit Datei und Zeile aus. Ändert nichts. Einsetzen bei "billing-review", "Änderungen gegen die Teamstandards prüfen", "Standards-Check" oder vor einem Commit in billing oder legacy.
---

# Änderungen gegen die Teamstandards prüfen

Nur lesen und berichten: keine Dateien ändern, nichts committen. Korrekturen erst, wenn der Nutzer sie danach verlangt.

## 1. Änderungen sammeln

- `git diff --merge-base main`: Commits des Branches, gestagte und ungestagte Änderungen. Auf `main` sind das die Änderungen seit dem letzten Commit.
- `git ls-files --others --exclude-standard`: neue, noch nicht versionierte Dateien. Relevante davon lesen; alle ihre Zeilen gelten als neu.

Gibt es keine Änderungen, das melden und aufhören.

## 2. Regeln lesen

`docs/team-standards.md` bei jedem Lauf vollständig lesen. Nur diese Datei ist der Maßstab, auch für den Geltungsbereich. Keine Regeln aus dem Gedächtnis oder aus anderen Quellen ergänzen.

## 3. Prüfen

Jede Regel des Dokuments gegen die hinzugefügten und geänderten Zeilen halten. Für das Urteil den umgebenden Code lesen, nicht nur den Diff.

- Verstöße in unveränderten Zeilen sind kein Befund.
- Geänderte Dateien außerhalb des Geltungsbereichs nicht bewerten, sondern im Bericht nennen. Die Regeln zu Tests und Build gelten für das ganze Projekt, also auch für Tests in `core` und jede `pom.xml`.
- Bei Typregeln zählt die Bedeutung des Werts, nicht der Typ allein: `BigDecimal` für einen Prozentsatz ist erlaubt, für einen Betrag nicht.
- Bei Logaufrufen jedes Argument bis zu seiner Herkunft verfolgen. Auch ein ganzes Objekt kann über `toString()` Namen oder IBANs ausgeben.
- Ob ein Test vor der Korrektur geschrieben wurde, zeigt der Diff nicht. Fehlt zu geändertem Verhalten jeder Test, ist das ein Befund; sonst gehört die Reihenfolge nur dann unter "Nicht prüfbar", wenn die Änderung einen Fehler behebt.

Jeden Befund vor der Ausgabe an der Datei nachprüfen: Zeilennummer aus der aktuellen Datei, nicht aus dem Diff geschätzt. Was sich nicht belegen lässt, weglassen oder unter "Nicht prüfbar" führen.

## 4. Ausgabe

Auf Deutsch, in dieser Form, Befunde nach Datei und Zeile sortiert:

```
## Befunde (<Anzahl>)

1. `<Datei>:<Zeile>` **<Abschnitt der Teamstandards>**: <was gegen welche Regel verstößt>. Vorschlag: <kurze Korrektur>.

## Nicht prüfbar

- <Regel>: <was der Nutzer selbst bestätigen muss>

## Umfang

Geprüft: <Dateien>. Außerhalb des Geltungsbereichs: <Dateien>.
```

Ohne Verstöße steht unter der ersten Überschrift nur "Keine Befunde." Den Abschnitt "Nicht prüfbar" weglassen, wenn er leer ist. Kein Lob, keine Zusammenfassung des Diffs, keine Stilhinweise ohne Regel im Dokument.
