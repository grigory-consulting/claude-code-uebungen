export const meta = {
  name: 'geldregeln-billing',
  description: 'Prüft jede Klasse in billing/src/main/java auf die Geldregeln, mit Gegenprüfung jedes Befunds (nur lesend, Haiku, max. 3 Agenten parallel)',
  phases: [
    { title: 'Prüfen', detail: 'ein Agent je Datei, max. 3 parallel', model: 'haiku' },
    { title: 'Gegenprüfen', detail: 'ein zweiter Agent je Datei mit Befunden', model: 'haiku' },
  ],
}

const MAX_PARALLEL = 3
const ROOT = '/Users/grigo/tmp/claude-code-uebungen'
const DIR = `${ROOT}/billing/src/main/java/de/exercise/billing`
const FILES = ['TariffCatalog', 'Tenant', 'Tariff', 'OpenItems', 'ReminderNotice', 'InvoiceExport',
  'Invoice', 'InvoiceCalculator', 'PaymentReminder', 'ContractService', 'InstallmentPlan', 'Contract']

const RULES = `Geldregeln (Quelle: ${ROOT}/docs/team-standards.md):
- money: Geldbeträge sind immer de.exercise.core.Money. Kein double, float oder rohes BigDecimal für Geld, auch nicht als Zwischenwert oder Parameter. Erlaubt: BigDecimal für Faktoren und Prozentsätze.
- rounding: Gerundet wird nur über de.exercise.core.Rounding (HALF_UP oder DOWN), nie über RoundingMode, Math.round oder ein anderes eigenes Runden bzw. Abschneiden von Beträgen.
- hardcoded: Keine fest verdrahteten Steuersätze, Fristen oder Gebühren im Fachcode, sondern nur über Configuration. Schlüsselnamen für Configuration sind kein Verstoß.
Das Hausframework liegt unter ${ROOT}/core/src/main/java/de/exercise/core (Money, Rounding, Configuration); dort nachsehen, was eine Methode wirklich tut.
Nur diese drei Regeln zählen: keine Befunde zu Logging, Stil, Tests oder fachlichen Fehlern. Ändere keine Dateien.`

const FINDINGS = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          line: { type: 'integer', description: 'Zeilennummer in der geprüften Datei' },
          rule: { type: 'string', enum: ['money', 'rounding', 'hardcoded'] },
          code: { type: 'string', description: 'wörtliches Zitat der Zeile' },
          reason: { type: 'string', description: 'ein Satz auf Deutsch, warum das die Regel verletzt' },
        },
        required: ['line', 'rule', 'code', 'reason'],
      },
    },
  },
  required: ['findings'],
}

const VERDICTS = {
  type: 'object',
  properties: {
    verdicts: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'integer' },
          confirmed: { type: 'boolean' },
          line: { type: 'integer', description: 'richtige Zeilennummer der Fundstelle' },
          reason: { type: 'string', description: 'ein Satz Begründung auf Deutsch' },
        },
        required: ['id', 'confirmed', 'line', 'reason'],
      },
    },
  },
  required: ['verdicts'],
}

async function checkFile(name) {
  const res = await agent(
    `Lies ${DIR}/${name}.java vollständig und prüfe jede Zeile gegen die Geldregeln.

${RULES}

Melde jeden Verstoß einzeln mit genauer Zeilennummer. Ist die Datei sauber, gib eine leere Liste zurück; das ist ein normales Ergebnis.`,
    { label: `pruefen:${name}`, phase: 'Prüfen', model: 'haiku', agentType: 'code-analyst', schema: FINDINGS })
  if (!res) return { file: name, status: 'nicht geprüft' }
  const findings = res.findings.map((f, id) => ({ id, ...f }))
  if (!findings.length) return { file: name, status: 'ok', findings: [] }

  const v = await agent(
    `Ein anderer Agent hat Verstöße in ${DIR}/${name}.java gemeldet. Versuche, jeden einzeln zu widerlegen: Lies die Datei selbst, dazu die verwendeten Klassen und bei Bedarf die Aufrufer.

${RULES}

Befunde:
${JSON.stringify(findings, null, 2)}

Bestätige einen Befund nur, wenn der Code an der Stelle wirklich steht und eine der drei Regeln verletzt. Gib je Befund genau ein Urteil mit derselben id und der richtigen Zeilennummer zurück.`,
    { label: `gegenpruefen:${name}`, phase: 'Gegenprüfen', model: 'haiku', agentType: 'code-analyst', schema: VERDICTS })
    .catch(() => null)
  return {
    file: name,
    status: v ? 'ok' : 'Gegenprüfung ausgefallen',
    findings: findings.map(f => ({ ...f, verdict: v?.verdicts.find(x => x.id === f.id) ?? 'ungeprüft' })),
  }
}

// Drei Bahnen ziehen aus einer gemeinsamen Warteschlange; je Bahn läuft immer nur ein Agent.
const results = []
let next = 0
await parallel(Array.from({ length: MAX_PARALLEL }, () => async () => {
  while (next < FILES.length) {
    const i = next++
    try {
      results[i] = await checkFile(FILES[i])
    } catch (e) {
      results[i] = { file: FILES[i], status: `abgebrochen: ${e.message}` }
    }
  }
}))

return FILES.map((file, i) => results[i] ?? { file, status: 'abgebrochen' })