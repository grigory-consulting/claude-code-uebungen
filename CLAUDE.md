# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Übungsprojekt für eine Claude-Code-Schulung: Vertragsabrechnung (Tarife, Rabatt, Steuer, Raten, Mahnungen) plus Leser für eine ältere Zahlungsdatei. Java 21, Maven (Multi-Modul), JUnit 5. Alle Daten sind erfunden, auch unter `data/real/`.

## Bauen und testen

Immer über den Maven Wrapper, Maven muss nicht installiert sein:

```
./mvnw test                                   # alle Module
./mvnw -pl billing -am test                   # ein Modul samt core
./mvnw -pl billing -am test -Dtest=InstallmentPlanTest -Dsurefire.failIfNoSpecifiedTests=false
./mvnw -pl billing -am test -Dtest='InvoiceCalculatorTest#methodName' -Dsurefire.failIfNoSpecifiedTests=false
```

`-am` ist nötig, weil `billing` von `core` abhängt; `failIfNoSpecifiedTests=false` verhindert den Abbruch in `core`, wo der Testfilter nichts findet. Unter Windows `mvnw.cmd` statt `./mvnw`. Kein Linter konfiguriert. Keine neuen Abhängigkeiten ohne Rückfrage.

## Architektur

```
billing  ──>  core
legacy       (steht allein, ohne core und ohne java.time; keine Tests)
```

- **core** ist das Hausframework, von dem Fachcode abhängen soll statt eigene Lösungen zu bauen: `Money` (unveränderlich, intern `long` Cent), `Rounding` (`HALF_UP`/`DOWN`; `mode()` ist package-private, damit Fachcode kein `RoundingMode` anfasst), `CoreLog` (stderr, `{}`-Platzhalter), `Configuration` (liest `billing.properties` aus dem Klassenpfad), `Storage<T>` mit `InMemoryStorage<T>`.
- **billing**: `ContractService` ist der Einstieg und verdrahtet `Storage<Contract>`, `Storage<Invoice>`, `InvoiceCalculator`, `PaymentReminder` und `InstallmentPlan`. Rechnungen werden unter dem Schlüssel `"<Vertragsnr>/<YearMonth>"` abgelegt; `bill` ist idempotent und liefert eine vorhandene Rechnung zurück. Testfixtures (Mandanten, Tarife, Verträge `V-1001`, `V-1002`) liegen in `billing/src/test/java/.../TestData.java`.
- **legacy**: `PaymentFileReader` liest die Bankdatei mit fester Satzlänge (Format im Javadoc), Beispiel `data/sample/payments-2026-09.txt`. Nachgestellte Leerzeichen dort sind Teil des Formats (`.editorconfig` schützt sie).
- Zwei verschiedene `billing.properties`: `billing/src/main/resources` (Produktivwerte, z. B. Steuer 19 %) und `core/src/test/resources` (abweichende Testwerte, Steuer 7 %). Erwartungswerte in Tests hängen davon ab, welche Datei im Klassenpfad liegt.

## Teamstandards (Kurzfassung von `docs/team-standards.md`)

Gilt für `billing` und für neuen Code in `legacy`:

- Geld nur als `Money`, nie `double`/`float`/rohes `BigDecimal`, auch nicht als Zwischenwert. Prozentsätze und Faktoren dürfen `BigDecimal` sein.
- Runden nur über `Rounding`, nie `RoundingMode` oder `Math.round`.
- Logging nur über `CoreLog.forClass(...)`, kein `System.out`/JUL/SLF4J. Keine personenbezogenen Daten ins Log (Namen, IBANs, Adressen); Vertragsnummern, Monate, Beträge sind erlaubt.
- Steuersätze, Fristen, Gebühren nur über `Configuration`, nie fest im Code. Persistenz nur über `Storage<T>`.
- Tests: nur JUnit 5, englische sprechende Testnamen (`firstNoticeOnDayAfterDeadline`), jeder Fehler bekommt zuerst einen Test, der ihn zeigt.
- Bezeichner englisch; Records für Datenklassen, `java.time` für Datumswerte, `Optional` statt `null` als Rückgabe. Kommentare, Javadoc und Fehlermeldungen sind deutsch.

## Index für Agenten

Deklarationen, Tests, Konfigurationsschlüssel und Dateien stehen als TSV unter `index/` (Spalten und Suchbeispiele in `index/INDEX.md`). Vor dem Durchsuchen des Quelltexts dort nachsehen: `rg -i 'begriff' index/symbols.tsv` liefert `Datei:Zeile`. Erzeugt von `python3 -I tools/build_index.py`; nach Änderungen an Typen, Signaturen, Tests oder `billing.properties` neu bauen, sonst sind die Zeilennummern veraltet.

## Sonstiges

- Projekt-Subagent `.claude/agents/code-analyst.md`: nur lesend, meldet Fundstellen als `Datei:Zeile`; vor Änderungen zur Analyse einsetzen.
- `CLAUDE.local.md`, `.claude/settings.local.json` und `.claude/worktrees/` sind per `.gitignore` ausgenommen.
