# Auftrag 01: Steuersatz 16 % ab 01.01.2027

## Ziel

Zum Stichtag 01.01.2027 sinkt der Steuersatz von 19 % auf 16 %. Rechnungen für Abrechnungsmonate ab Januar 2027 verwenden 16 %, Rechnungen für frühere Monate weiterhin 19 %.

Welcher Satz gilt, hängt vom ersten Tag des Abrechnungsmonats ab (`month.atDay(1)`). Das Fälligkeitsdatum ist immer der 15. desselben Monats und führt deshalb zum selben Ergebnis.

## Randbedingungen

- Satz und Stichtag stehen nur in der Konfiguration, nicht im Code. Neue, optionale Schlüssel in `billing/src/main/resources/billing.properties`:
  ```
  tax.rate.change.date=2027-01-01
  tax.rate.change.percent=16
  ```
  Ohne `tax.rate.change.date` gilt immer `tax.rate.percent`. Ist der Stichtag gesetzt, muss auch der neue Satz gesetzt sein, sonst kommt `Einstellung fehlt: tax.rate.change.percent`.
- `core/src/test/resources/billing.properties` (7 %) bleibt unverändert.
- `Configuration` (core) bekommt `public BigDecimal taxRatePercent(LocalDate date)`. Das bestehende `taxRatePercent()` bleibt erhalten.
- `InvoiceCalculator` speichert `Configuration` statt eines festen Satzes und fragt in `calculate` nach dem Satz für `month.atDay(1)`. Sonst ändert sich an der Berechnung nichts.
- Es gelten die Teamstandards: Geld nur als `Money`, Runden nur über `Rounding`, `java.time` für Datumswerte, Fehlermeldungen und Kommentare auf Deutsch. Keine neuen Abhängigkeiten.
- Die Tests kommen zuerst und müssen vor der Umsetzung scheitern. Nur JUnit 5, englische, sprechende Testnamen.
- Die Änderungen bleiben auf `Configuration`, `InvoiceCalculator`, die Produktiv-`billing.properties`, die zugehörigen Tests und den Index beschränkt.
- Danach den Index neu bauen: `python3 -I tools/build_index.py`.

## Akzeptanzkriterien

1. `InvoiceCalculatorTest`, Produktivkonfiguration:
   | Test | Vertrag | Monat | Netto | Steuer | Rabatt | Brutto |
   |---|---|---|---|---|---|---|
   | `decemberTwentyTwentySixStillUsesOldTaxRate` | Basis | 2026-12 | 20,00 | 3,80 | 0,00 | 23,80 |
   | `januaryTwentyTwentySevenUsesNewTaxRate` | Basis | 2027-01 | 20,00 | 3,20 | 0,00 | 23,20 |
   | `comfortTariffWithNewTaxRate` | Komfort | 2027-01 | 39,90 | 6,38 | 6,94 | 39,34 |

   Rechenweg Komfort: 39,90 × 16 % = 6,384 → 6,38; (39,90 + 6,38) × 15 % = 6,942 → 6,94; 46,28 − 6,94 = 39,34.
2. `ConfigurationTest` (über `Configuration.from(...)`):
   - Am Tag vor dem Stichtag liefert `taxRatePercent(date)` den alten Satz.
   - Am Stichtag und danach liefert `taxRatePercent(date)` den neuen Satz.
   - Ohne die neuen Schlüssel liefert es immer `tax.rate.percent`.
   - Ist der Stichtag gesetzt, der neue Satz aber nicht, kommt `IllegalStateException` mit der Meldung `Einstellung fehlt: tax.rate.change.percent`.
3. Alle bestehenden Tests bleiben unverändert grün: 19 % für 2026, `taxRateComesFromConfiguration` (7 %), Kerntests (7 %), Mahnungen.
4. Der Index unter `index/` passt zu den neuen Zeilennummern und Tests.
5. In den geänderten Dateien steht „Rechnung“ nur im Sinne der Faktura (`rg -n 'Rechnung' <Dateien>`).

## Prüfbefehl

```
./mvnw test
```

Vor der Umsetzung müssen die neuen Tests scheitern:

```
./mvnw -pl billing -am test -Dtest=InvoiceCalculatorTest -Dsurefire.failIfNoSpecifiedTests=false
./mvnw -pl core test -Dtest=ConfigurationTest
```
