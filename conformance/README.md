# Conformance

The conformance suite: what every implementation of treadle must agree on, for the version it implements (SPEC §13). It is data: each implementation brings its own runner, and a new implementation needs nothing from this repository but a tag of it.

```
patterns.tsv   the pattern engine: some 180 verdicts, one per pattern and subject (SPEC §8.2)
documents/     over 1,900 whole documents, in a folder for each section of SPEC: what each must
               export, what it must report, and — where a case asks — what it must reflect
```

## `patterns.tsv`

Tab-separated, one case per line; a line starting `#` is a comment, a blank line is skipped, and the file's header gives the details.

```
match    <pattern>  <subject>     the pattern compiles, and matches the whole subject
reject   <pattern>  <subject>     the pattern compiles, and does not match
refuse   <pattern>  <substring>   the pattern does not compile, and the error's message
                                  contains <substring>
```

A pattern is taken exactly as written, so a backslash in one is a backslash. A subject may write a character as `\uXXXX` or `\u{X…}`, which the runner decodes, and nothing else in it is decoded. The runner matches with budgets generous enough that no verdict is a budget running out: the file states answers.

A `refuse` line's substring is the one part of a message the suite checks: a word or phrase naming what was refused (`backreference`, `group modifier`, `no pattern escape`), which every implementation's message must contain. The rest of the wording is the implementation's own.

## `documents/`

A case is one bundle in the directory form (SPEC §2.7), beside what it must come to. The cases are grouped in a folder for each section of SPEC, named for the section and numbered so that the folders sort in its order — `03.3-the-meet/`, and `09-editing/` for a chapter with no sections — each case in the folder of the section whose rule it pins; `readme/` holds the examples in the repository's README, and `tutorial/` the steps of the tutorial whose errors it shows.

A runner finds the cases from the top of `documents/` down: a directory that holds `expected.json` or a `.treadle` file is a case. Inside a case, a directory that is a bundle's own, where a fragment writes `@schema` at its root, is a case of its own, wherever it lies (SPEC §2.7), and no other directory is: the rest, which name facets (below), are the case's. A case with no `expected.json` is an error in the suite, and fails.

### Fragments

- Every `*.treadle` file under the case's directory is a fragment, the suffix matched exactly, so `notes.TREADLE` is none, but for those under a directory in it that is a bundle's own, a case of its own. A runner reads subdirectories at every depth. A file in the case's directory itself is named by its stem; one in a subdirectory, at any depth, by the name of the directory that holds it and its stem: `locale/es.treadle` is the fragment `locale/es`, which selects the facet key `es` (SPEC §2.7, §6.3). Two files that come to one name, as `one/part/x.treadle` and `two/part/x.treadle` do, are an error (`duplicate-name`) naming that fragment (SPEC §2.7).
- The fragments load in lexicographic order of their names, compared by UTF-16 code unit (SPEC §2.7), and the order matters where the language says it does. The first fragment to name a field that no shape names fixes its place in its struct, a listed facet's keys keep the facet's order, a quantity met across fragments keeps the first one's unit, and axes nest in the order they are declared (SPEC §3.7, §6.2, §6.3, §6.4) — so `value` is compared with its keys in order, its facets nested as declared, and its units as written. An edit replaces what earlier fragments said (SPEC §9), so a case that edits names its fragments to sort in that order, as `base` and `edit` do.
- The standard library (`core/`) is loaded ahead of the case's fragments, as a host that includes it would, unless the case's fragments are, by name, exactly the library's four: that bundle loads as it is, with nothing ahead of it (SPEC §12.5).

### `expected.json`

Beside the fragments, `expected.json` says what the bundle must come to: its value, or its errors, here each cut to its normative part:

```json
{ "value": { "title": { "en": "Title", "es": "Título" } }, "errors": [] }
```

```json
{ "errors": [ { "code": "field-not-allowed", "path": "author.nmae" } ] }
```

- **`value`** is the bundle's export under the default rules of SPEC §12.1 — vocabulary left behind, defaults taken, formulas left out — written as JSON, with each struct's keys in order. So that it is one JSON document for every implementation:
  - an exact integer within ±(2^53 − 1) is a JSON number, and beyond that its decimal text;
  - a rational that is not an integer is its canonical text, `"n/d"` (SPEC §5.2);
  - a float is a JSON number, compared by value;
  - a quantity is `{ "value": …, "unit": … }`, its value following the same three rules (SPEC §12.1);
  - an instant is its POSIX milliseconds (SPEC §8.3);
  - a colour, or a value of a host's tag, is its canonical text, `"#ff8800"` (SPEC §8.1, §8.4);
  - a pattern given as data is its payload text (SPEC §8.2).

  Beside errors, a case may state `value`: what the load exports of the value its errors leave, every field that is ⊥ left out (SPEC §12.1, §12.2, §13). Where it states one, that value is normative, and a runner compares it as it compares the value of a load with no errors; a case that states none beside its errors is judged by its errors alone, since what a load with errors is worth is the host's decision.
- **`errors`**, always present and `[]` when the load reports nothing, lists every error the load reports, each by its normative part (SPEC §12.2): its `code` (SPEC Appendix C) and its `path`, the field it is about, its keys from the root as SPEC §12.2 writes them, or, for an error in a source text, which is about no field, the `fragment` it is in. An exhausted budget, a schema check and a host's call have neither. The root's path is `""`. Errors are sorted by path, then fragment, then code, an absent one first, text compared by UTF-16 code unit, and a fault is listed once.

  ```json
  { "errors": [ { "code": "conflict", "path": "x" }, { "code": "syntax", "fragment": "b" } ] }
  ```

  Where an error points, the notes it carries and how its message is worded are each implementation's own (SPEC §12.2), so the suite does not record them.

  A malformed entry counts once: it reports its first error and no other, and nothing reports it again — not what reads it, not a shape it meets, not another entry of its name (SPEC §2.2, §12.2). A load or a run that expects a budget exhausted during evaluation — a `budget-` code with no path — is judged by that error alone: it passes when it reports that one, whatever else it reports (SPEC §11, §13).

### `options.json`

A case may carry an `options.json`, when it needs one:

```json
{ "budgets": { "stringLength": 10 }, "self": "me", "constants": { "site": { "port": 8080 } },
  "runs": [ { "answers": { "device": { "now": 1767225600000 } },
              "value": { "ready": 1767227100000 } } ] }
```

- **`budgets`** sets budgets (SPEC §11), lower or higher than their defaults, by the names SPEC gives them; the rest keep their defaults. They bound the load, and each run on its own, as one budget for everything that run evaluates. `depth` bounds the parser too.
- **`self`** is the bundle's own name, for the cases about a bundle's `use` of itself (SPEC §2.8).
- **`imports`** are the bundles the case's `use` can bring in: each name, and the directory in the case that holds that bundle, `{ "house-style": "house-style" }`. Such a directory is a bundle's own (SPEC §2.7), so it is a case of its own too, which says what that bundle comes to alone. Every other `use` is unresolved.
- **`tags`** are the host's own tags (SPEC §8.1), given to the load, whose runs read them too: each tag's name, and its parser as a table of the payloads it reads, each beside the canonical text it gives, so `{ "sku": { "ab-12": "AB-12" } }` reads `` sku`ab-12` `` as the `#sku` whose text is `AB-12`. A payload the table does not list has no text (`tag-syntax`).
- **`constants`** are oracles that answer at load (SPEC §10.2): each oracle's name, without its `$`, and the constant the host hands over, checked against the `$` contract that names it, if one does. A constant for `device` answers the parts of the device it names, and the implementation answers the rest (SPEC §10.5), so a case whose value reads the device's settings names them there, and comes to the same on every machine. JSON cannot say whether a number is exact, and has no instant, colour or quantity, so a runner hands a constant over by the suite's four conventions (SPEC §13), each read from the contract that names it, and each object as a map whose fields keep its members' order, as `value` does:
  - a number written with a fraction or an exponent (`0.5`, `1e3`) is a float, the double nearest it, so `1e400` is infinity, which has no treadle meaning (SPEC §12.6); any other (`8080`) is an exact integer, as treadle writes one, but where its contract asks for `#float`, admitting a `#float` and no exact number, it is a float too (SPEC §12.6);
  - where its contract asks for `#instant`, admitting an instant and no number, a number is that instant's POSIX milliseconds, as an instant is written in `value`;
  - where its contract asks for a tag's type, `#color` or one of `tags`, admitting that tag's values and no string, a string is the value it writes, read as a payload of the tag is, as that value is written in `value`;
  - where its contract asks for a measure, admitting its quantities and no struct, `{ "value": n, "unit": "u" }` is the quantity `n` in the unit `u`, as a quantity is written in `value`.

  An integer must lie within ±(2^53 − 1), where every JSON reader agrees on it.

  Where a contract declares a function (SPEC §10.3), what the host hands over for it is the function's **calls**, a list of rows, each `{ "with": [arguments], "answer": a }` or `{ "with": [arguments], "fails": "why" }`:

  ```json
  { "fx": { "rate": [ { "with": ["EUR", "USD"], "answer": 1.08 },
                      { "with": ["EUR", "JPY"], "fails": "no rate today" } ] } }
  ```

  A runner hands over a function that answers each call from the first row whose arguments are the call's, written as `value` writes them, and that no call has taken: a row answers one call. It answers by the conventions above, read from the shape the contract's function gives with its parameters bound to the call's arguments. A call whose row `fails` is one the host cannot answer, for that row's reason; so is a call no row answers, for its arguments, written as treadle writes a list: `no call answers ["EUR", "GBP"]`. So a run never reads the second of two rows with the same arguments, and a constant function's answer, once given, is kept by the load for every run (SPEC §10.2).
- **`runs`** are runs of the loaded bundle (SPEC §3.6, §10.4), in order, each on its own. A run gives the `answers` of the oracles that answer at a run, in the same form as `constants` and handed over by the same conventions; it is answered by its own `answers` alone — and, for the device's `now` where they leave it, by the platform's clock (SPEC §10.5) — read afresh by each run, and reads the case's `constants` as the load handed them over. It says what the bundle comes to then: its `value`, the export with every formula evaluated, or its `errors`, written as the case's own are, and beside errors it may state its `value` as the case may. A run that exports nothing has no `value`, and gives its `errors` alone, `[]` where it reports nothing: so does every run of a load a budget made ⊥ (SPEC §11).

  A run may instead be a **call** the host makes (SPEC §10.4): `call`, the path of keys from the root to what it calls, and `with`, its arguments, each handed over by the first convention above — a number written with a fraction or an exponent a float, any other exact — with no contract to read it by. Its `value` or `errors` are then the call's, a call whose result exports nothing having no `value`, and what is wrong with the call itself has no path.

  ```json
  { "runs": [ { "call": ["tools", "half"], "with": [8], "value": 4 } ] }
  ```
- **`reflect`** asks for *reflection* (SPEC §12.3), which a case otherwise says nothing about: under each part, the names the case is about, and no others. The standard library declares twenty-one axes ahead of every bundle, and a case is about one thing, so a case names what it asks for; a name the bundle does not declare is an error in the case, not a disagreement.

  ```json
  { "reflect": { "axes": ["stack"], "contracts": ["site"],
                 "definitions": ["#recipe"], "annotations": ["#recipe"] } }
  ```

  What comes back goes in `expected.json` under `reflect`, with the parts in that order and each part's names in the order the case asked for them.
- **`schema`** is the schema the host has, its id and version, as `{ "id": "example.recipe", "version": 1 }`: the runner makes the schema check (SPEC §12.4) on the loaded bundle — against its `@schema` *annotation*, which describes the bundle and does not appear in `value` — and lists its errors with the load's.

### `reflect` in `expected.json`

A case that asks for reflection states what SPEC §12.3 says reflection owes a host, in the suite's own spelling; each implementation describes a type in a spelling of its own.

```json
{ "reflect": {
    "axes": [ { "axis": "stack", "kind": "measure", "dimension": { "stack": 1 },
                "derived": false, "base": "box",
                "units": [ { "unit": "box", "kind": "linear", "size": 1 },
                           { "unit": "crate", "kind": "linear", "size": 10 } ] } ],
    "definitions": { "#recipe": { "kind": "struct",
                                 "fields": { "name": "required", "notes": "optional" },
                                 "closed": true } } } }
```

- **`axes`** lists each axis the case named, in that order (SPEC §6.1).
  - A **measure** gives its `dimension` — each base measure to its power — whether it is `derived`, its `base` unit (`null` where no unit is one: a derived measure, which declares none, one that names no unit of size 1, and one whose every unit is in error), and its `units` in declaration order, the base among them. Each unit gives its `kind`: `linear`, `offset` or `logarithmic`. `size` is how many of the measure's base unit one of it is, or, for a derived measure, of its dimension's base units, written as a number is in `value`; it is an offset unit's step and a logarithmic unit's reference. An offset unit adds `zero`, where its scale's zero lies; a logarithmic one adds `decade`, the `number` and `unit` one tenfold counts for (SPEC §6.2).
  - A **facet** gives `keys`, where it enumerates them, or else `pattern`, the one every key must match (SPEC §6.3) — one or the other, never both.
- **`contracts`** gives each oracle the case named (SPEC §10.3), as a shape below.
- **`definitions`** gives each definition the case named by its path (SPEC §12.2), `#recipe` or `menu.#course`, as a shape.
- **`annotations`** gives each named definition's own annotations as a *value*, written as `value` writes one — an annotation's value being a claim (SPEC §4.4) — or `null` where it has none.

A shape is stated by what SPEC §12.3 says reflection gives of it:

| key | what |
|---|---|
| `kind` | `struct`, or `sequence`, whose order is its meaning (SPEC §2.4) |
| `fields` | each field it declares, in order, `required` or `optional` (SPEC §4.3) |
| `closed` | whether a field it does not admit is ⊥ (SPEC §4.2) |
| `keyRules` | present when it has any: `_`, `` pattern`p` ``, `` !pattern`p` `` or `` (~f) ``, in written order, since the first a name passes decides (SPEC §4.2) |
| `conditionals` | present when it has any: each `?on` to the fields it then requires (SPEC §4.3) |
| `docs` | present when any field has a `///` comment: that field to its text (SPEC §2.1) |

A shape that is neither a struct nor a sequence states its `kind` — `scalar`, `function`, `tag` (the type of a host's tag, SPEC §8.1), `literal` (a quantity among them), `range`, `pattern`, `measure`, `union`, `all`, `list`, `formula`, `any` or `unknown` — and nothing more, since what a field admits is already what `value` states, case by case, but for a `union`, which states its `arms`, and an `all`, which states its `parts`, each as a shape, since either may hold a definition by its path (SPEC §12.3). A contract that names a definition, as `$menu: #recipe` does, is `{ "names": "#recipe" }`, since that is what it reflects as, and one that names `#dish: #recipe` is `{ "names": "#dish" }`; a definition that is another's name, `#dish: #recipe`, is stated as that definition is.

Provenance (SPEC §4.5) appears in neither `value` nor `reflect`, and the suite does not check it (SPEC §13).

### Running a case

A runner judges a case in these steps, and the case passes when every one agrees:

1. Read the fragments, name them, and put them in load order.
2. Load them, the standard library ahead unless the bundle's fragments are, by name, exactly the library's four (SPEC §12.5), with the case's `budgets`, `self` and `imports`, and with its `constants` handed over by the conventions above — which read the bundle's own contracts, so a runner reads those first.
3. Make the schema check, where the case gives a `schema`.
4. Compare the load's errors, the schema check's among them, with `errors`; where there are none, its export with `value`; and, where the case asks, its reflection with `reflect`.
5. For each of the case's `runs`, in turn: hand over its `answers`, evaluate every formula of the loaded bundle on one budget for the run, and compare what the run reports, or the export it gives, with the run's `errors` or `value`.

## Adding a case

A case is about one thing. It goes in the folder of the section whose rule it pins — not every section it touches — and is named for what it shows, as a statement: `09-editing/a-later-edit-replaces-an-earlier-one`. The folder carries the topic, so a name does not prefix it, but for `compound-`, `offset-` and `log-` in `06.2-measures-and-quantities/`, which name that section's own parts. A `//` comment in one of its fragments says what it shows and names the rule's section, `(SPEC §9)`; a case that pins several rules, a field each, names each one's section. A comment writes an error's code as SPEC does, "is ⊥ (`out-of-range`)", and names only a code the case expects, which CI checks. Its expected outcome is what SPEC says, whatever an implementation prints.

A case in `readme/` mirrors an example in the repository's [README](../README.md), and one in `tutorial/` a step of the [tutorial](../TUTORIAL.md), so a change to one is a change to the other.

An implementation's runner can write a candidate `expected.json` — in a treadle-js checkout, `npm run conformance -- --write <a case, a section's folder, or this directory>` — and a candidate is read against SPEC before it is committed. A case is settled when every implementation passes it.
