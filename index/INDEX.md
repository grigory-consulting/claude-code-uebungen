# Index für Agenten

Erzeugt von `tools/build_index.py`, nicht von Hand ändern. Neu bauen nach jeder Änderung an
Typen, Signaturen, Tests, `billing.properties` oder Dateien: `python3 -I tools/build_index.py`

## Dateien

| Datei | Zeilen | Spalten |
|---|---|---|
| `index/symbols.tsv` | 307 | location (`Datei:Zeile`), kind, module, type, member, signature, doc (erster Javadoc-Satz), tested |
| `index/config.tsv` | 6 | key, scope (main/test), value, defined, accessor, read_by |
| `index/files.tsv` | 63 | path, kind (main/test/config/doc/data/build/other), summary |

kind in symbols.tsv: class, component, const, ctor, enum, field, interface, method, record, test.
Bei Tests steht in `tested` die geprüfte Klasse (`FooTest` -> `Foo`).

## Suchen

```
rg -i 'reminder' index/symbols.tsv                 # alles zu einem Begriff, mit Datei:Zeile
rg '\tmethod\tbilling\tContractService\t' index/symbols.tsv   # Methoden eines Typs
rg '\ttest\t.*\tInvoiceCalculator$' index/symbols.tsv          # Tests zu einer Klasse
rg '\tMoney\t' index/symbols.tsv                   # API von Money
rg -i 'tax' index/config.tsv                       # Einstellung: Wert, Zugriffsmethode, Leser
rg '\tdata\t|\tdoc\t' index/files.tsv              # Daten und Dokumentation
```

Treffer mit `Datei:Zeile` direkt per Read mit offset öffnen. Den Code selbst durchsucht weiter
`rg` im Quelltext; der Index ersetzt nur das Suchen nach Deklarationen.

## Einstiege

- `billing`: `ContractService` verdrahtet Ablagen, `InvoiceCalculator`, `PaymentReminder`, `InstallmentPlan`.
  Testfixtures in `TestData` (Mandanten, Tarife, Verträge `V-1001`, `V-1002`).
- `core`: `Money`, `Rounding`, `CoreLog`, `Configuration`, `Storage<T>`/`InMemoryStorage<T>`.
- `legacy`: `PaymentFileReader` (Satzformat im Javadoc), `PaymentReport`; ohne `core`, ohne Tests.

## Achtung Konfiguration

`config.tsv` führt jeden Schlüssel zweimal: `scope=main` aus `billing/src/main/resources`
(Produktivwerte) und `scope=test` aus `core/src/test/resources` (abweichende Testwerte).
Tests in `core` sehen die Testwerte, Tests in `billing` die Produktivwerte (Testressourcen von
`core` liegen nicht im Klassenpfad von `billing`; z. B. erwartet `PaymentReminderTest` die Gebühr 5,00).
