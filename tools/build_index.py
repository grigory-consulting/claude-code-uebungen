"""Index der Codebasis für Agenten, durchsuchbar mit rg.

Aufruf (im Repo-Wurzelverzeichnis): python3 -I tools/build_index.py
Erzeugt:
  index/symbols.tsv  eine Zeile pro Typ, Konstruktor, Methode, Feld, Record-Komponente und Test
  index/config.tsv   jeder Schlüssel aus beiden billing.properties mit Wert, Zugriffsmethode und Lesern
  index/files.tsv    eine Zeile pro versionierter Datei mit Kurzbeschreibung
  index/INDEX.md     Übersicht: Spalten, Suchbeispiele, Einstiege
Nur Standardbibliothek. Der Java-Leser arbeitet mit regulären Ausdrücken und deckt den Stil
dieses Repos ab, keinen vollständigen Java-Parser.
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "index"
TYPE_RE = re.compile(r"\b(class|record|interface|enum)\s+(\w+)")
ANNOTATION_RE = re.compile(r"@\w+(?:\s*\([^)]*\))?")
TEST_RE = re.compile(r"@(?:Test|ParameterizedTest|RepeatedTest)\b")
KEYWORDS = {"if", "for", "while", "switch", "return", "new", "catch", "synchronized", "try", "else", "do"}


def git_files():
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return sorted(p for p in out.splitlines() if not p.startswith("index/") and (ROOT / p).is_file())


def first_sentence(javadoc):
    text = re.sub(r"^\s*/\*\*|\*/\s*$", "", javadoc)
    text = "\n".join(re.sub(r"^\s*\*\s?", "", line) for line in text.splitlines())
    text = text.split("\n@")[0]  # @param, @return usw. weglassen
    text = re.sub(r"\{@(?:code|link|linkplain|literal)\s+([^}]*)\}", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = " ".join(text.split())
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return (m.group(1) if m else text)[:200]


def tsv(value):
    return " ".join(str(value).split())


class JavaFile:
    """Liest Deklarationen aus einer Java-Datei: Typen und deren Member, ohne Methodenrümpfe."""

    def __init__(self, path):
        self.path = path
        self.rel = path.relative_to(ROOT).as_posix()
        self.src = path.read_text(encoding="utf-8")
        self.line_starts = [0] + [i + 1 for i, c in enumerate(self.src) if c == "\n"]
        self.rows = []

    def line_of(self, pos):
        lo, hi = 0, len(self.line_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.line_starts[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    def parse(self):
        src, n = self.src, len(self.src)
        i = depth = parens = 0
        types = []  # (name, kind, body_depth, enum_constants_pending)
        buf, pos_map, doc = [], [], ""

        def member_level():
            return depth == (types[-1][2] if types else 0)

        def flush(terminator):
            nonlocal buf, pos_map, doc
            chunk = "".join(buf)
            positions = pos_map
            buf, pos_map = [], []
            result = self.handle(chunk, positions, terminator, types, doc)
            doc = ""
            return result

        while i < n:
            c, start = src[i], i
            if src.startswith("/**", i) and not src.startswith("/**/", i):
                end = src.index("*/", i) + 2
                if member_level():
                    doc = first_sentence(src[i:end])
                i = end
                continue
            if src.startswith("/*", i):
                i = src.index("*/", i) + 2
                continue
            if src.startswith("//", i):
                i = src.find("\n", i)
                i = n if i < 0 else i
                continue
            if src.startswith('"""', i):
                i = src.index('"""', i + 3) + 3
                c = '""'
            elif c in "\"'":
                j = i + 1
                while src[j] != c:
                    j += 2 if src[j] == "\\" else 1
                i = j + 1
                c = c + c
            else:
                i += 1
            if not member_level():
                depth += c == "{"
                depth -= c == "}"
                continue
            if c == "(":
                parens += 1
            elif c == ")":
                parens -= 1
            if c == "{" and parens == 0:
                new_type = flush("{")
                depth += 1
                if new_type:
                    types.append(new_type)
                continue
            if c == "{":
                depth += 1
                continue
            if c == "}" and parens == 0:
                if buf and "".join(buf).strip():
                    flush("}")  # Enum-Konstanten ohne abschließendes Semikolon
                buf, pos_map, doc = [], [], ""
                if types:
                    types.pop()
                depth -= 1
                continue
            if c == ";" and parens == 0:
                flush(";")
                continue
            buf.append(c)
            pos_map.extend([start] if len(c) == 1 else [start, i - 1])
        self.rows.sort(key=lambda r: r[0])
        return self

    def add(self, pos, kind, type_name, member, signature, doc, tested=""):
        line = self.line_of(pos)
        module = self.rel.split("/")[0]
        self.rows.append((line, f"{self.rel}:{line}", kind, module, type_name, member,
                          tsv(signature), tsv(doc), tested))

    def handle(self, chunk, positions, terminator, types, doc):
        """Ordnet einen Abschnitt auf Member-Ebene ein; liefert einen neuen Typ oder None."""
        is_test = bool(TEST_RE.search(chunk))
        stripped = ANNOTATION_RE.sub(lambda m: " " * len(m.group(0)), chunk)
        text = stripped.strip()
        if not text:
            return None
        offset = len(stripped) - len(stripped.lstrip())
        owner = types[-1][0] if types else ""
        qualified = ".".join(t[0] for t in types)

        m = TYPE_RE.search(stripped)
        if m and terminator == "{" and "(" not in stripped[:m.start()] and "=" not in stripped[:m.start()]:
            kind, name = m.group(1), m.group(2)
            full = f"{qualified}.{name}" if qualified else name
            self.add(positions[m.start(2)], kind, full, "", text, doc)
            if kind == "record":
                header = re.search(r"\((.*)\)", stripped[m.end():], re.S)
                if header:
                    base = m.end() + header.start(1)
                    for comp in re.finditer(r"([\w.<>\[\], ?]+?)\s+(\w+)\s*(?:,|$)", header.group(1)):
                        self.add(positions[base + comp.start(2)], "component", full, comp.group(2),
                                 f"{comp.group(1).strip()} {comp.group(2)}", "")
            return (full, kind, len(types) and types[-1][2] + 1 or 1, kind == "enum")
        if not types:  # package und import
            return None

        if types[-1][3]:  # erster Abschnitt im Enum-Rumpf: Konstanten
            name, kind, body, _ = types[-1]
            types[-1] = (name, kind, body, False)
            if terminator in ";}" or "(" not in stripped.split("{")[0]:
                for const in re.finditer(r"(?:^|,)\s*(\w+)", stripped):
                    self.add(positions[const.start(1)], "const", name, const.group(1), const.group(1), "")
                return None

        paren = stripped.find("(")
        eq = stripped.find("=")
        if paren >= 0 and (eq < 0 or paren < eq):
            name_m = re.search(r"(\w+)\s*$", stripped[:paren])
            if not name_m or name_m.group(1) in KEYWORDS:
                return None
            name = name_m.group(1)
            kind = "ctor" if name == owner else ("test" if is_test else "method")
            close = stripped.find(")", paren)
            sig = stripped[:close + 1] + (stripped[close + 1:] if terminator == "{" else "")
            tested = ""
            if kind == "test" and owner.endswith("Test"):
                tested = owner[:-4]
            self.add(positions[name_m.start(1)], kind, qualified, name, sig.strip(), doc, tested)
            return None
        if terminator == "{":
            words = text.split()
            if words and words[-1] == owner:  # kompakter Record-Konstruktor
                self.add(positions[offset + text.rfind(owner)], "ctor", qualified, owner, text, doc)
            return None  # sonst static-Block oder Initialisierer
        decl = stripped[:eq] if eq >= 0 else stripped
        name_m = re.search(r"(\w+)\s*$", decl)
        if name_m:
            original = self.src[positions[offset]:positions[len(stripped.rstrip()) - 1] + 1]
            original = re.sub(r"//[^\n]*|/\*.*?\*/", "", original, flags=re.S)
            self.add(positions[name_m.start(1)], "field", qualified, name_m.group(1), original, doc)
        return None


def load_properties(path):
    rows = []
    for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip() and not line.lstrip().startswith(("#", "!")) and "=" in line:
            key, value = line.split("=", 1)
            rows.append((key.strip(), value.strip(), no))
    return rows


def config_rows(java_files):
    """Schlüssel -> Zugriffsmethode in Configuration -> Aufrufer im Hauptcode."""
    conf = next(f for f in java_files if f.rel.endswith("core/Configuration.java"))
    accessor = {}
    current = None
    for no, line in enumerate(conf.src.splitlines(), 1):
        m = re.search(r"public \S+ (\w+)\(\)", line)
        if m:
            current = (m.group(1), no)
        k = re.search(r'requiredValue\("([^"]+)"\)', line)
        if k and current:
            accessor[k.group(1)] = current
    rows = []
    props = sorted(ROOT.glob("*/src/*/resources/billing.properties"))
    for prop in props:
        rel = prop.relative_to(ROOT).as_posix()
        scope = "test" if "/src/test/" in rel else "main"
        for key, value, no in load_properties(prop):
            method, mline = accessor.get(key, ("", 0))
            readers = []
            if method:
                for f in java_files:
                    if "/src/main/" in f.rel and f is not conf:
                        for lno, line in enumerate(f.src.splitlines(), 1):
                            if re.search(rf"\.{method}\(\)", line):
                                readers.append(f"{f.rel}:{lno}")
            rows.append((key, scope, value, f"{rel}:{no}",
                         f"{conf.rel}:{mline} {method}()" if method else "", " ".join(readers)))
    return rows


def file_summary(rel, java_by_rel):
    p = ROOT / rel
    if rel.endswith(".java"):
        jf = java_by_rel[rel]
        top = next((r for r in jf.rows if r[2] in ("class", "record", "interface", "enum")), None)
        if top is None:
            return "java", ""
        if "/src/test/" in rel:
            tests = sum(1 for r in jf.rows if r[2] == "test")
            subject = top[4][:-4] if top[4].endswith("Test") else ""
            return "test", (f"{tests} Tests für {subject}" if subject else top[7] or "Testhilfe")
        return "main", f"{top[2]} {top[4]}: {top[7]}" if top[7] else f"{top[2]} {top[4]}"
    if rel.endswith(".md"):
        text = p.read_text(encoding="utf-8")
        front = re.match(r"---\n(.*?)\n---", text, re.S)
        if front:
            desc = re.search(r"^description:(.*?)(?=^\w+:|\Z)", front.group(1), re.S | re.M)
            return "doc", desc.group(1) if desc else ""
        heads = [l.lstrip("#").strip() for l in p.read_text(encoding="utf-8").splitlines() if l.startswith("#")]
        return "doc", " | ".join(heads)
    if rel.endswith(".properties"):
        if rel.endswith("billing.properties"):
            return "config", ", ".join(f"{k}={v}" for k, v, _ in load_properties(p))
        return "config", ""
    if rel.endswith("pom.xml"):
        pom = re.sub(r"<(parent|dependencies|dependencyManagement|build)>.*?</\1>", "",
                     p.read_text(encoding="utf-8"), flags=re.S)
        modules = re.findall(r"<module>([^<]+)</module>", pom)
        artifact = re.search(r"<artifactId>([^<]+)</artifactId>", pom).group(1)
        return "build", f"artifactId {artifact}" + (f", Module: {', '.join(modules)}" if modules else "")
    if rel.startswith("data/"):
        lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")]
        if rel.endswith(".csv"):
            return "data", f"CSV, Spalten: {lines[0]}; {len(lines) - 1} Datensätze"
        return "data", f"feste Satzlänge {len(lines[0])} Zeichen, {len(lines)} Sätze; Format im Javadoc von PaymentFileReader"
    return "other", ""


def write_tsv(name, header, rows):
    lines = ["\t".join(header)] + ["\t".join(tsv(v) for v in row) for row in rows]
    (OUT / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(rows)


OVERVIEW = r"""# Index für Agenten

Erzeugt von `tools/build_index.py`, nicht von Hand ändern. Neu bauen nach jeder Änderung an
Typen, Signaturen, Tests, `billing.properties` oder Dateien: `python3 -I tools/build_index.py`

## Dateien

| Datei | Zeilen | Spalten |
|---|---|---|
| `index/symbols.tsv` | {n_sym} | location (`Datei:Zeile`), kind, module, type, member, signature, doc (erster Javadoc-Satz), tested |
| `index/config.tsv` | {n_cfg} | key, scope (main/test), value, defined, accessor, read_by |
| `index/files.tsv` | {n_files} | path, kind (main/test/config/doc/data/build/other), summary |

kind in symbols.tsv: {kinds}.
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
"""


def write_overview(symbols, n_sym, n_cfg, n_files):
    kinds = sorted({r[1] for r in symbols})
    (OUT / "INDEX.md").write_text(OVERVIEW.format(
        n_sym=n_sym, n_cfg=n_cfg, n_files=n_files, kinds=", ".join(kinds)), encoding="utf-8")


def main():
    files = git_files()
    java = [JavaFile(ROOT / f).parse() for f in files if f.endswith(".java")]
    java_by_rel = {j.rel: j for j in java}
    OUT.mkdir(exist_ok=True)
    symbols = [r[1:] for j in java for r in j.rows]
    n_sym = write_tsv("symbols.tsv",
                      ["location", "kind", "module", "type", "member", "signature", "doc", "tested"], symbols)
    n_cfg = write_tsv("config.tsv", ["key", "scope", "value", "defined", "accessor", "read_by"], config_rows(java))
    n_files = write_tsv("files.tsv", ["path", "kind", "summary"],
                        [(f, *file_summary(f, java_by_rel)) for f in files])
    write_overview(symbols, n_sym, n_cfg, n_files)
    print(f"index/symbols.tsv {n_sym} Zeilen, index/config.tsv {n_cfg}, index/files.tsv {n_files}")


if __name__ == "__main__":
    main()
