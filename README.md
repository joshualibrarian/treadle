# treadle

**A data format like JSON, in which any value can also compute, constrain, or refer to another.** Units, schemas and facets (one value written several ways side by side, for each language, environment or screen size) are part of the language, and every document finishes inside its budgets, so one a stranger wrote is safe to load.

A treadle document is a tree of fields, lists and structs, as JSON is, but in treadle, every node of it is an expression, keys as well as values. Loading a document checks it and reduces it to plain data, which is what the program that embeds treadle — the *host* — receives.

Treadle is made for documents that people write and programs read — settings, recipes, the labels of an app — and it makes three promises about every one of them:

- **It means the same everywhere.** The language owns its arithmetic, its pattern matching and its text, so a document has one value, whichever implementation loads it; only the point at which a budget runs out can differ ([SPEC §14](SPEC.md#14-open-problems)).
- **It is safe to load, whoever wrote it.** Every document finishes, inside budgets, and a hostile one gets an error, never a crash or a hang.
- **It holds its variations.** A measure holds a quantity in any of its units; a facet holds a value's variants side by side — its translations, its settings for dev, stage and prod, its sizes for a phone and a desktop — and the host reads the one it needs.

## Try it

With Node 22.12 or later:

```sh
npm install --global treadle-js                                           # the treadle command
git clone https://github.com/joshualibrarian/treadle.git
cd treadle
treadle export --constants examples/recipes/guests.json examples/recipes  # the recipe book's value, as JSON
treadle check examples/recipes                                            # only what is wrong with it: here, nothing
```

`export` prints the value as JSON, and on a line of its own what it leaves out: here `treadle: 1 formula left out, waiting on $device at a run`. That formula is the time tonight's muffins are ready: it reads the clock, and a program that embeds treadle runs it ([SPEC §10.4](SPEC.md#104-formulas)). `check` prints each error the bundle has, and on a terminal says "no errors" where there are none.

Or, with nothing to install, write a bundle in the [playground](https://joshualibrarian.github.io/treadle-js/) and see what it means, or take [the tutorial](TUTORIAL.md), which builds a recipe book a step at a time.

## Introduction

A document can be several files — a *bundle* — that load as one value. Here is the start of a recipe book: a schema, a recipe written against it, the recipe's name in two languages, and the recipe scaled for tonight:

```
kitchen/
  recipe.treadle
  pancakes.treadle
  locale/en.treadle
  locale/es.treadle
  tonight.treadle
```

Four marks carry most of what follows.

- **`#` names a definition** — a shape, written to be checked against. `#recipe` below is one, and `#int` and `#text` are two the language gives.
- **`~` names an axis**, along which one value may be written several ways. An axis is either a *measure*, whose spellings convert — `~duration` admits any duration, `90s`, `1h` or `20min` — or a *facet*, whose variants stand side by side, as the recipe's name does in English and in Spanish below.
- **`&` is the meet**: `a & b` is both at once. It is how the recipe is checked against the schema, and how the five files join into one value.
- **`_` is anything**: as a field's name, every field a shape does not name, as in `ingredients` below; as a value, any value at all. It is the top of treadle's values, the one that admits all of them.

```treadle
// recipe.treadle
/// What a recipe says: its fields are required unless marked `?`, and a field it does not name is refused.
#recipe: {
  name:        #text                             // one string, or one per language
  serves:      #int & 1..12
  ingredients: [ _: ~mass | ~volume | #number ]  // any names: weights, volumes, counts
  prep:        ~duration                         // any spelling of a duration: 90s, 1h, 20min
  cook:        ~duration
  total:       prep + cook                       // each recipe's, from its own prep and cook

  /// The ingredients for any number of guests: each amount, scaled from this recipe's own.
  scaled(guests): [ for item, amount in ingredients { (item): amount * guests / serves } ]
}
```

```treadle
// pancakes.treadle
pancakes: #recipe & {
  serves:      4
  ingredients: [ flour: 200g, milk: 300ml, eggs: 2 ]
  prep:        10min
  cook:        15min
}
```

```treadle
// locale/en.treadle — the directory names the facet and the file its key: all it says is English
pancakes: { name: "Pancakes" }
```

```treadle
// locale/es.treadle
pancakes: { name: "Tortitas" }
```

```treadle
// tonight.treadle — three at the table
tonight: pancakes.scaled(3)
```

`#text`, `#number`, `~mass`, `~volume` and `~duration` come from treadle's standard library, which a host loads ahead of a document's own files. Loaded together, the five files are one value.

A host receives that value by *exporting* it ([SPEC §12.1](SPEC.md#121-export)). What describes data — definitions, and the shapes they write — stays behind, and so does what is not data, such as a function. The rest crosses as the host's own plain data, in JSON's shapes of object, list, string, number, boolean and `null`: objects and arrays in JavaScript, `Map`s and `List`s on the JVM. What JSON has no word for crosses by a convention that a host may replace with a function of its own: a quantity as its number and its unit, an instant as its milliseconds since the epoch, unless the host would rather have, say, a `java.time.Instant`.

Since every host's value has JSON's shapes, JSON is the format a value is written in outside any one host — the conformance suite records each case's value in it — and in JSON this bundle's value is:

```json
{
  "pancakes": {
    "name":        { "en": "Pancakes", "es": "Tortitas" },
    "serves":      4,
    "ingredients": {
      "flour": { "value": 200, "unit": "g" },
      "milk":  { "value": 300, "unit": "ml" },
      "eggs":  2
    },
    "prep":        { "value": 10, "unit": "min" },
    "cook":        { "value": 15, "unit": "min" },
    "total":       { "value": 25, "unit": "min" }
  },
  "tonight": {
    "flour": { "value": 150, "unit": "g" },
    "milk":  { "value": 225, "unit": "ml" },
    "eggs":  "3/2"
  }
}
```

`[ flour: 200g, … ]`, square brackets holding names, is a *sequence*: named fields whose order is part of what they say, exported as an object. `scaled(guests)` is a function: a field whose key lists its parameters. Written in the shape, it belongs to every recipe, and reads that recipe's own `ingredients` and `serves`; `(item)`, a key in parentheses, is computed. `scaled` itself stays behind, but what `tonight` computes with it crosses, and exactly: three-quarters of two eggs is `3/2`, which JSON can say only as a string.

The recipe is *met* with the schema, by the `&` it is written with — the same operation that joins the translations to the recipe — so a misspelt field is refused where it was written. Type `srves` for `serves` in pancakes.treadle, and `treadle check kitchen` shows what it finds, each with the line it points at:

```
error[missing-required]: pancakes.serves: has no value — its shape requires #int & 1..12
  --> pancakes:2:1
  |
2 | pancakes: #recipe & {
  | ^^^^^^^^^^^^^^^^^^^^^
  note: the demand (recipe:5:3)

error[field-not-allowed]: pancakes.srves: its shape has no such field — it admits only `name`, `serves`, `ingredients`, `prep`, `cook`, `total`, …
  --> pancakes:3:3
  |
3 |   srves:      4
  |   ^^^^^^^^^^^^^
  note: the shape (recipe:3:10)
```

Piped to another program, or written to a log, each error is one line, its code first:

```
missing-required: pancakes:2:1: pancakes.serves: has no value — its shape requires #int & 1..12
field-not-allowed: pancakes:3:3: pancakes.srves: its shape has no such field — it admits only `name`, `serves`, `ingredients`, `prep`, `cook`, `total`, …
```

A file that means to change a value, rather than add to it, says so at the field, with `=`:

```treadle
// party.treadle — its name sorts after pancakes.treadle, so it loads after it
pancakes: { cook = 20min }  // cook is 20min, and total, which reads it, is 30min
```

[The tutorial](TUTORIAL.md) builds this into a whole book.

## The ideas

**Types are values.** A type is written with `#`. The language has `#int`, `#rational`, `#float`, `#string`, `#pattern`, `#instant`, `#color` and `#function`, and its standard library builds `#number` and `#text` from them, and `#bool` from `true` and `false`. A *constraint* describes values rather than stating one — a type, a range such as `1..12`, a pattern, a measure such as `~duration` — and constraints combine with `&`: `#int & 1..12` is a value like any other, only a narrower one than `#int`. A *definition*, `#recipe: { … }`, names a *shape*, whose fields are required unless marked `?` and whose structs admit no field they do not name. So a schema is an ordinary document, and checking is evaluation. Each sigil names its own namespace — `#` types and definitions, `~` axes, `$` oracles, the names the host answers, `@` annotations — so `author: #author` is a field and its type, with no clash in any script ([SPEC §2.3](SPEC.md#23-keys-and-names)).

**Every node is an expression.** A value can compute (`total: prep + cook`), or constrain rather than state (`serves: #int & 1..12`). A key can be computed too, as in `(kind + "-time"): 20`, and in a schema a key that comes out as a pattern makes a rule for every other field whose name it matches. A reference reaches any field from any other — a sibling, a parent's field, an item of a list, a field in another file of the bundle — in any order, because nothing is evaluated until it is needed. What is refused is a value that needs its own value: a cycle.

**One operation.** Joining files, checking a document against a schema, and writing a constraint are one operation, the *meet*, written `&`: `a & b` is both `a` and `b` at once. What a meet asks depends on what it joins: a shape — what a definition such as `#recipe` writes, or an oracle's contract such as `$site` — refuses a field it does not name, as `#recipe` refused `srves`, while two values that are not shapes, such as two files' translations, are simply joined ([SPEC §3.2](SPEC.md#32-vocabulary-and-claims)).

**Co-author, or edit.** The files of a bundle meet, so what they say together does not depend on their order, beyond the order of fields and the unit a quantity is written in, and a conflict between two of them is an error. Files load in the order of their names, and an *edit* — `=` in place of `:` — replaces what earlier files said, field by field. The verb belongs to the field, so what a file means never depends on which bundle it is in; and the schema holds for what an edit changes too.

**Variation is one idea.** A value can vary along an *axis*. A *measure* is an axis whose variants convert: `90s` is `90_000ms`, `30min + 1h` is exactly `90min`, `90km/h * 2h` is `180km`, `100°C == 212°F` is true, and `30dBm` is exactly `1W` — compound, offset and logarithmic units included. A *facet* is one whose variants stand side by side, as the recipe's name does in English and in Spanish above, a label at three sizes, or a service's replicas in dev, stage and prod. The idea is the language's, and the axes are not: duration, locale and size are ordinary declarations in its standard library, and a document may declare its own.

**Exact where it can be.** Integers and fractions are exact, and a decimal point marks a number as approximate. `1/3` stays `1/3`, all the way to the host: in JSON as the text `"1/3"`, and as a numerator and a denominator to a host that asks for them, through export's `exact` option.

**The host answers what a document cannot know.** An *oracle* is a name answered from outside the document — the time now, the address a cluster gives a service, a password — read with `$`, as `$device.now` is, and checked against the `$` contract declared for it, if there is one. A value that reads an oracle answered only at a run is a *formula*, which the host evaluates whenever it likes (`deadline: $device.now + 10min`). As in a spreadsheet, nothing marks it as one: that is inferred from what it reads.

**Total, and budgeted.** There is no recursion and no unbounded loop, so every document finishes — but finishing is not the same as safe, when a document may come from anyone. So everything a document could exhaust — steps, fields, the length of a string, nesting, the size of a number, the work of a pattern match — has a budget, with defaults the language sets, and running out is an error, never a crash or a hang. Patterns run on treadle's own linear-time matcher rather than the host's regular-expression engine, so a pattern answers the same way wherever it is evaluated.

**Written in any script.** Beyond punctuation, treadle's grammar has a few ASCII words — `true`, `false` and `null`, the contextual keywords `for`, `in`, `if`, `each` and `use`, and the tags `pattern`, `instant` and `color` — and every name is Unicode, so a document written in Chinese names what it declares in Chinese. Here a measure of weight, `重量`, declares the jin and the liang in grams; flour, `面粉`, and sugar, `糖`, are weighed in them; and their sum, `共`, converts as any measure's units do:

```treadle
~重量: { 斤: 500g, 两: 50g }
面粉:  2斤
糖:    3两
共:    面粉 + 糖  // 23/10斤, exactly
```

## The rest, briefly

```treadle
sum:   2 + 1/3  // 7/3 — exact stays exact; 0.1 + 0.2 is a float
area:  (3m)²    // 9m² — powers, and their units, as mathematics writes them

rect(w, h): w * h           // a function: it computes, and never calls itself
room:  rect(3m, 4m)         // 12m²
wider: math.max(3m, 250cm)  // 3m — the library's functions live in `math`

#slug: pattern`[a-z][a-z0-9-]*`  // a pattern, matched the same way everywhere
id:    #slug & "pancakes"

batches: { for n in 1..3 { ("x${n}"): n * 4 } }  // { x1: 4, x2: 8, x3: 12 } — generated, and finite
```

## How it compares

Treadle's lineage: [CUE](https://cuelang.org), for types that are values and schemas that are met rather than applied; [CEL](https://cel.dev), for expressions; [Dhall](https://dhall-lang.org), for totality that keeps its functions; spreadsheets and Terraform, for formulas whose timing is inferred from what they read. Each format below is older, more widely used and better supported than treadle, and each does something better.

- **JSON** is read and written by every language and tool there is. Treadle adds comments, references, computation, schemas, units and facets, and hands the host JSON. A JSON file is nearly a treadle file: a treadle file is the inside of an object, with no braces around it, a number has no exponent, `${` in a string interpolates (write `\${` for the two characters), and a key written twice in one object is one field, whose values must agree.
- **YAML** is everywhere in configuration, with parsers in every language and very little punctuation. Treadle adds schemas, computation, units and facets; and where unquoted YAML text may become a string, a number or a boolean, unquoted treadle text is a name, and a name nothing defines is an error.
- **CUE** is where treadle's central idea comes from, and it is far more mature: a large standard library, a module system, and conversion to and from JSON and YAML, and from JSON Schema and OpenAPI. Treadle adds functions of a document's own, edits that let a later file change a value rather than only add to it, units and facets, and has two implementations held to one conformance suite.
- **Dhall** is total, as treadle is, with a real type system — functions over functions, folds over lists — imports by URL pinned by a hash of what they hold, bindings for several languages, and conversion to JSON and YAML. Treadle adds units and facets, and like CUE it checks a document by meeting it with its schema.
- **Pkl** has classes with typed, constrained properties, a large standard library, code generation for Java, Kotlin, Swift and Go, output as JSON, YAML, property lists and more, and editor support in IntelliJ, VS Code and Neovim. It has durations and data sizes, where treadle's measures cover any quantity — compound, offset and logarithmic units, and units a document declares itself; and treadle adds facets, and a schema that joins a document by the same operation that joins its files.
- **Jsonnet** reads any JSON file as Jsonnet, has recursion and a broad standard library, several implementations, and wide use for generating Kubernetes configuration. Treadle adds schemas that refuse a misspelt field where it is written, where Jsonnet checks with assertions you write, and units and facets; and where Jsonnet's recursion lets a program run as long as it likes, every treadle document finishes inside its budgets, so a stranger's is safe to load.

## What treadle does not do

- **No string functions, and few list functions**, and a document cannot write them, since no function calls itself. A list can be made from any source with `each`, summed with `math.sum` and folded with `math.fold`, but nothing sorts it, slices it or gives its length; a string can be joined, interpolated, compared and matched against a pattern, and nothing more ([SPEC §7.4](SPEC.md#74-operators), [§7.5](SPEC.md#75-sums-and-folds)).
- **No form for converting to a unit.** A document converts by arithmetic, as `speed / 1mph * 1mph` does ([SPEC §14](SPEC.md#14-open-problems)).
- **JSON only.** Export gives JSON, or plain data in the host's language; YAML, TOML and the rest are the host's to write.
- **Two implementations**, for JavaScript and the JVM. Another platform needs one of them, or an implementation of its own.
- **A command line that checks, exports and formats.** The `treadle` command needs Node 22.12 or later, and runs no formulas: that is a host's to do.

What else the language leaves undecided is listed in [SPEC §14](SPEC.md#14-open-problems).

## Repositories

treadle is four repositories:

- [treadle](https://github.com/joshualibrarian/treadle): the language, with its specification, tutorial and conformance suite.
- [treadle-js](https://github.com/joshualibrarian/treadle-js): the TypeScript implementation, on npm as `treadle-js`, with the [playground](https://joshualibrarian.github.io/treadle-js/).
- [treadle-jvm](https://github.com/joshualibrarian/treadle-jvm): the Kotlin implementation for the JVM, on Maven Central as `dev.everydaythings:treadle`.
- [heddle](https://github.com/joshualibrarian/heddle): the plugin for IntelliJ-based IDEs, listed in the IDE as **Treadle**.

Each implementation's README has a quick start: [treadle-js](https://github.com/joshualibrarian/treadle-js#quick-start), [treadle-jvm](https://github.com/joshualibrarian/treadle-jvm#quick-start).

Both pass the conformance suite: each loads the standard library without an error, and agrees with every case in `conformance/` — each pattern's verdict, and each document's value and errors. Every example on this page is one of those cases, in `conformance/documents/readme/`, so both implementations are held to what it says. A new implementation needs nothing from this repository but a tag of it; [the contributing guide](CONTRIBUTING.md#implementing-treadle) says how it pins one.

## In this repository

- **[The tutorial](TUTORIAL.md)** — a tour of treadle, a step at a time, for anyone who knows JSON or YAML, from fields and shapes to units, facets, formulas and a host.
- **[examples/](examples/)** — small bundles to read and run, from the recipe book the tutorial builds to a generated build matrix.
- **[The specification](SPEC.md)** — the syntax, what a document means, and what an implementation must do, with the complete grammar, the standard library and the error codes in its appendices.
- **[core/](core/)** — the standard library, four files, written in treadle itself: the definitions `#bool`, `#number`, `#text`, `#image`, `#label` and `#localeTag`; the `~size` and `~locale` facets; nineteen measures, from duration and length to power and pressure; the `math` struct of functions (`math.max`, `math.floor`, and the six built in — `math.ln`, `math.log10`, `math.exp`, `math.exact`, `math.sum` and `math.fold` — the only part not written in treadle); and `$device`, the contract of the one oracle every implementation answers itself: the time, the time zone, the locale, and the week and hours of the locale's region.
- **[conformance/](conformance/)** — what every implementation must agree on: some 180 verdicts of the pattern engine, each on a pattern and a subject, and over 1,900 whole documents, each with the value and the errors it must come to.

## Status

**Version 0.11.** Before 1.0, a new minor version may change what a document means. From 1.0, a document that loads without errors under 1.0 will mean the same under every 1.x, and anything that would change that will wait for 2.0. From 1.0 too, treadle-js and treadle-jvm each keep their public API compatible within a major version.

## Contributing

Found a bug? One in how an implementation behaves goes in that implementation's issues, and one in the IDE plugin in heddle's; a question about what a document should mean goes in this repository's; and a way to break the safety promise is reported privately, as [the security policy](SECURITY.md) says. [The contributing guide](CONTRIBUTING.md) says how the language is changed and what a new implementation needs.

## Licence

MIT — see [LICENSE](LICENSE).
