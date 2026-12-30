# The treadle language

This document specifies **treadle 0.13**: its syntax, what a document means, and what an implementation must do with one. Treadle is named for the pedal of a loom that lifts the warp so the shuttle can pass.

## 1. Overview

### 1.1 What treadle is

Treadle is a structured data format in which every value and every key is an expression. A document is a tree of fields, lists and structs, as JSON is, but each value and each key may compute, constrain, or refer to any other part of the document. Evaluating a document checks it and reduces it to plain data, which is what the program that embeds treadle — the **host** — receives.

```treadle
#recipe: {                            // a definition: the shape a recipe takes
  name:   #text                       // a string, or one per language (§6.3)
  serves: #int & 1..12                // a type is a value: here, an integer from 1 to 12
  prep:   ~duration                   // a duration, in any unit (§6.2)
  cook:   ~duration
  total:  prep + cook                 // worked out for every recipe: here, 25min
}

pancakes: #recipe & {                 // a recipe, checked against that shape
  name:   "Pancakes"
  serves: 4
  prep:   10min
  cook:   15min
}
```

The host receives `pancakes`, with its `total` computed; the definition describes, and is not data (§12.1). Had the recipe said `serves: 20`, loading it would report the mistake (`out-of-range`); had it said `srves: 4` for `serves: 4`, loading it would report `srves` (`field-not-allowed`), and verifying it (§12.2) would report `serves` missing too (`missing-required`).

Three requirements explain most of what follows:

- **A document must mean the same thing wherever it is evaluated.** So the language owns its arithmetic (§5), its pattern matching (§8.2) and its text, and leaves nothing to a host's defaults.
- **It must be safe to evaluate even when a stranger wrote it.** So the language is total — no recursion, no unbounded iteration — and every resource an evaluation could consume has a budget (§11).
- **It must read in the reader's terms**: in their language, at their screen size, in their units. So facets and measures (§6) are part of the language, not conventions layered on top.

Types are values (§3.1), and one operation — the **meet**, written `&` — joins the fragments of a bundle (the source texts a document is made of, §2.7), checks a document against its schema, and expresses a constraint (§3.3). The example uses it twice: `#int & 1..12` is a constraint, and `#recipe & { … }` checks a recipe against its shape. Every value has a role: it is a claim, something a document asserts, or vocabulary — a shape offered for claims to satisfy — and the meet asks a different question of each pairing of roles (§3.2, §3.3).

The rest of this document:

| § | covers |
|---|---|
| 2 Documents | the syntax, and how source texts make a document |
| 3 Evaluation | values, vocabulary and claims, the meet, disjunctions and defaults, names, load and run, order |
| 4 Shapes | definitions: what a shape admits and what it demands; annotations; provenance |
| 5 Numbers | exact and inexact numbers, their arithmetic, and the functions built in |
| 6 Axes: measures and facets | units that convert; variants, such as translations, that coexist |
| 7 Computation | functions, comprehensions, conditional entries, operators, sums and folds |
| 8 Tagged literals | patterns, instants and colours |
| 9 Editing | how an edit replaces a value, with `=` |
| 10 The host | oracles, their contracts, formulas, the device |
| 11 Safety: totality and budgets | why every evaluation finishes, and what bounds it |
| 12 Embedding | export, errors, reflection, the schema check and the container form, the standard library, and what the host hands in and meets |
| 13 Conformance | what conforming means, and the suite that checks it |
| 14 Open problems | what this version leaves undecided |
| Appendices A–C | the grammar, the standard library, the error codes |

### 1.2 Conventions

Every rule this document states is normative — what a text means, what is ⊥, what is an error — and **must**, **must not** and **may** state further requirements on documents and implementations; **best** says what an implementation is advised to do, and is not normative. Paragraphs marked *Why* give the reason for a rule and are not normative. Anything this document leaves undecided is marked **Open** where it arises and listed in §14.

Values are ordered by how much they admit (§3.1), from **top**, ⊤, which admits everything and is written `_`, down to **bottom**, `⊥`, which admits nothing, and is what a mistake in a value comes to. Every mistake in a source text is reported by an **error**, and every ⊥ traces to one, reported once, at the field where the ⊥ was introduced. An error is a **code** naming the kind of problem, from the list in Appendix C, the **path** of the field it is about, a message, and the place it points at (§12.2). Two phrases recur, each with an error's code in parentheses:

- a value that **is ⊥** (`code`) admits nothing, and the error reported for it has that code;
- text that **is an error** (`code`) is reported with that code, and then read as its rule says. It binds nothing unless the rule says what it binds: in a claim, `gift?: true` is an error (`vocabulary-in-claim`), and binds as `gift: true` (§4.3).

In examples, a `//` comment shows a result or says what a line means. A value **holds** when it is not ⊥, and **crosses** when it is in the export the host receives (§12.1).

Syntax is given in the EBNF of the Go and CUE specifications:

| notation | means |
|---|---|
| `Production = Term .` | a production |
| `{ x }` | zero or more of `x` |
| `[ x ]` | an optional `x` |
| `( x )` | grouping |
| `x \| y` | alternatives |
| `"…"` or `` `…` `` | literal text |
| `a … b` | a range of characters |
| `(* … *)` | a comment |

Inside `"…"`, `\n`, `\r`, `\t` and `\uXXXX` name those characters and any other `\` is itself; inside `` `…` `` all text is itself. Lexical productions are `lower_case`; syntactic productions are `CamelCase`. Appendix A collects the grammar of a document; text that the grammar does not produce is not treadle.

§13 states when an implementation conforms to this specification, and the conformance suite that checks it.

## 2. Documents

### 2.1 Source text

A treadle source text is UTF-8, and a byte-order mark at its very start is ignored. A line ends with `\n`, and a `\r` directly before the `\n` belongs to the line end, everywhere: a multiline string's text (§2.5) and a tagged literal's payload (§8.1) included.

**Names are normalized to Unicode NFC**: identifiers as they are read, and every key however it is written — quoted, computed, or used to index a value (`s["…"]`). A string value is kept as written. The same visible character can be encoded more than one way — `é` precomposed, or `e` followed by a combining accent — and fragments written on different systems must still name the same field.

NFKC is not used: it also folds compatibility characters, which changes meaning. One such fold is made: in a name, the micro sign `µ` (U+00B5) is read as the Greek `μ` (U+03BC), so that `5µs`, typed on one keyboard, and `5μs`, typed on another, are the same quantity.

**An identifier is any run of characters that are not treadle's own**, scanned by code point, that does not begin with an ASCII digit. Treadle's own characters are:

- the ASCII punctuation the grammar uses, which is every ASCII punctuation character but `_`, `'`, `;` and `\`;
- the superscripts of powers and units: the superscript digits `⁰¹²³⁴⁵⁶⁷⁸⁹` and `⁻` (§2.5);
- whitespace, line ends, and the other space characters: U+000B, U+000C, U+0085, U+1680, U+2000–U+200A, U+2028, U+2029, U+202F and U+205F (below);
- control characters (U+0000–U+001F, U+007F–U+009F), surrogates, private-use characters (U+E000–U+F8FF, U+F0000–U+FFFFD, U+100000–U+10FFFD), and noncharacters (U+FDD0–U+FDEF, and the last two code points of every plane);
- invisible characters: U+00AD, U+034F, U+061C, U+115F, U+1160, U+17B4, U+17B5, U+180B–U+180F, U+200B–U+200F, U+202A–U+202E, U+2060–U+206F, U+3164, U+FE00–U+FE0F, U+FEFF, U+FFA0, U+FFF0–U+FFF8, U+1BCA0–U+1BCA3, U+1D173–U+1D17A and U+E0000–U+E0FFF — but a variation selector (U+180B–U+180D, U+180F, U+FE00–U+FE0F, U+E0100–U+E01EF) directly after a character of an identifier is part of it, so `❤️` is one name.

Every other character may be part of a name: a letter or digit of any script, a symbol, an emoji, punctuation the grammar does not use — `斤: 2`, `€: 5`, `🍕: 3`, `°C: 1`, `don't: true`.

> *Why:* a name is written in its author's language, so treadle reserves only the characters it uses, and every other character is a name's. The set is fixed by this specification, not by a version of Unicode, so implementations agree on which characters a name holds, and a character Unicode adds later is already a name. Invisible characters are reserved because two names that differ only by one would be different fields that look identical.

Structural punctuation is ASCII, other than `·` and the superscripts of units and powers (§2.5), so the grammar and a name in any script use different characters: `年:` is always a name and a colon. Only `·` serves both: it is part of an identifier (`x·y` is one name), and joins the names of a unit (`5N·m`).

**Comments.** `//` begins a comment that runs to the end of the line. `///`, however many slashes follow, begins a **doc comment**, which attaches to the entry that follows it, of any kind (§2.2), and is kept for tools that read the document (§12.3):

```treadle
/// How many people one batch feeds.
serves: 4
```

A doc comment is written where an entry may begin, with nothing but newlines, comments and other doc comments between it and its entry. `a: 1 /// note` is an error (`syntax`), and so is a doc comment with no entry after it: at the end of its container, or before a list's item.

**A lookalike of treadle's punctuation is a character like any other.** A fullwidth or typographic character that resembles treadle's punctuation, typically typed by an input method or an autocorrecting editor, is part of a name or of a unit, as every character the grammar does not use is: `a：1` is one name, `5−3` is five of a unit `−3`, and `“hi”` is a name. Where text that holds one is in error, the error's message names the lookalike and the punctuation it resembles: `5−3` is ⊥ (`unknown-unit`), and its message says that `−` (U+2212) resembles `-` and is not it. These are the resemblances a message names:

| lookalike | resembles |
|---|---|
| `：` | `:` |
| `，` `、` | `,` |
| `．` `。` | `.` |
| `…` | `...` |
| `（` `）` `｛` `｝` `［` `］` | `(` `)` `{` `}` `[` `]` |
| `～` `〜` | `~` |
| `＃` `＠` `＄` `？` `！` `＝` `＆` `｜` | `#` `@` `$` `?` `!` `=` `&` `\|` |
| `＋` `＊` `／` `％` `＾` | `+` `*` `/` `%` `^` |
| `＜` `＞` | `<` `>` |
| `｀` | `` ` `` |
| `－` `−` `–` `—` | `-` |
| `⋅` `∙` | `·` |
| `º` `˚` | `°` |
| `“` `”` `‘` `’` `«` `»` `„` `＂` | `"` |

> *Why:* a lookalike can be told from the character it resembles only by how it looks, as a Cyrillic `а` can be told from a Latin `a`, and a name in any script is its author's. So treadle reserves no character for resembling another, and names the resemblance where the text is in error.

Three further rules keep Unicode text safe. None applies to the text of a string or a tagged literal's payload, where every character is the author's; an interpolation's expression is source like any other. Inside a comment, only the rule on bidirectional control characters applies.

- **Bidirectional control characters are an error** (`bidi-control`), comments included: the characters of Unicode's `Bidi_Control` property, U+061C, U+200E, U+200F, U+202A–U+202E and U+2066–U+2069. They can make source display in an order other than the one it is read in.
- **Whitespace is the space, the tab, NBSP (U+00A0), the ideographic space (U+3000), and a `\r` not directly before a `\n`.** The other space characters listed above — U+2003 EM SPACE, U+202F NARROW NO-BREAK SPACE, a form feed and a vertical tab among them — are each an error (`unexpected-character`), and so is a byte-order mark anywhere but the very start of a source text.
- **A character no name holds and the grammar does not use is an error** (`unexpected-character`): a control character such as U+0001, a surrogate, a private-use character, a noncharacter, or an invisible character that is no bidirectional control, such as U+200B ZERO WIDTH SPACE.

### 2.2 Fields

The text of a fragment (§2.7) is a list of **entries**, most of them **fields**. A field is a key, a colon, and a value:

```treadle
title:  "Pancakes"
serves: 4
```

Entries are separated by newlines or by commas; the two are the same separator, so a container can sit on one line or span several. Two entries, or two items of a list, must have a separator between them — `{ a: 1 b: 2 }` and `[1 2 3]` are errors (`syntax`) — and a separator may be repeated, and may come before the first entry or after the last.

```treadle
label: { full: "Pancakes", abbrev: "P" }
steps: [
  mix: 5
  fry: 15
]
```

**Entries.** A struct may hold these entries, and a sequence those of them §2.4 allows:

```
name:         value       a field (above)
name?:        value       an optional field, in a shape (§4.3)
name =        value       an edit (§9)
a.b.c:        value       a path: the nesting a: { b: { c: value } } (§2.3)
(key):        value       a field, or a key rule, by what the key yields (§2.3)
#name:        value       a definition (§4.1)
@name:        value       an annotation (§4.4)
@name?:       T           an annotation's declaration, in a shape (§4.4)
@name =       value       an annotation's edit (§9)
_:            T           a key rule, in a shape, for any other field (§4.2)
pattern`…`:   T           a key rule, in a shape, for other names a pattern matches (§4.2)
!pattern`…`:  T           a key rule, in a shape, for other names a pattern does not match (§4.2)
?name:        { … }       a conditional requirement, in a shape (§4.3)
name(a, b):   body        a function (§7.1)
name(a, b) =  body        a function's edit (§9)
for x in xs { … }         a comprehension (§7.2)
if condition { … }        a conditional entry (§7.3)
```

and, at the root of a fragment only — written anywhere else, each is an error (`syntax`):

```
~name:        value       an axis: a declaration or a selection, told apart by the value (§6)
$name:        T           an oracle's contract (§10.3)
use name                  an import (§2.8)
use "name"                the same, where the bundle's name is not an identifier (§2.8)
```

Every field is written with its colon — or with `?:` (an optional field, §4.3) or `=` (an edit, §9). A key followed by anything else is an error (`syntax`):

- a key followed by a value: `name value`;
- a key followed by a struct: `name { … }`;
- a key alone before a separator or the end of its container: `name` or `name?`.

Each is a malformed entry like any other: it writes the field its key names, as ⊥, and whatever reads that field says nothing more (§12.2). A quoted key names its field, so a refused quoted name, as in `#"a b": 1` or `"f g"(x): x` (§2.3, §7.1), writes that field ⊥ too. A reserved key (§2.3) and a computed key name nothing, since nothing of a malformed entry is evaluated: their entry writes nothing, and reading the name it would have written is ⊥ (`unknown-name`), as `x.a` is with `k: "a"` and `x: { (k) 5, b: 1 }`.

**A name written more than once in one literal is one field.** Each entry of it is a contribution, and the contributions meet as the values of several fragments do (§3.3), whatever entries write them and in whatever order: a field, an optional field, a function, a computed or a generated key (§2.3, §7.2), a definition, an annotation, a contract (§10.3) and a conditional requirement (§4.3) alike. So `mars: { colour: "red" }` beside `mars: { moons: 2 }` is one field `mars`, `{ colour: "red", moons: 2 }`, a read in one entry finds what another writes (§3.5), and two values that differ conflict (`conflict`), as they would in two fragments.

- Each entry is judged by its own form: in a claim, `a?: 2` beside `a: 1` is an error (`vocabulary-in-claim`, §4.3), and binds as `a: 2`, which meets `a: 1`.
- An edit replaces what lies beneath it, and nothing its own literal writes (§9): a claim of its field in the same literal, before or after it, in its own block or in another of the same name, meets the replacement. So `a: 1` beside `a = 2` conflicts, and `a: 2` beside `a = 2` is `2`, whatever earlier fragments wrote of `a`.
- Two edits of one field in one literal are an error (`duplicate-name`), whether one block writes both, two blocks of one name do or a path does (§2.3), said at the later and naming the earlier, and the field is ⊥: neither replaces the other, as order in a literal decides nothing. Edits of different fields, in blocks of one name, each replace their own.
- A malformed entry is never a contribution: beside a well-formed entry of its name, before or after it, it binds nothing, and the well-formed entry is kept; alone, it writes its field ⊥ (§12.2).

A literal's contributions are unordered; other contributions are in order:

- two literals met in one field are two contributions: their fields meet (§3.3), and an edit in the later replaces what the earlier wrote (§9);
- across fragments a name may recur, and the fragments' values meet (§3.3), contracts' included (§10.3), an edit in a later fragment replacing what an earlier wrote (§9). Only an axis is declared once in a whole bundle (§6.1).

```treadle
port:   80
port:   8080                                     // conflict: one field, written 80 and 8080
mars:   { colour: "red" }
mars:   { moons: 2 }                             // { colour: "red", moons: 2 }: one field
window: { width: 800 } & { height: 600 }         // { width: 800, height: 600 }: the fields meet
theme:  { font: "Georgia" } & { font = "Inter" } // { font: "Inter" }: the later literal edits
```

### 2.3 Keys and names

A key is an identifier, a string in double quotes, or a **computed key** — an expression in parentheses:

```treadle
kind:  "bake"
"a b": 1                              // any text, quoted
times: { (kind + "-time"): 20 }       // { "bake-time": 20 }
```

A multiline string is no key: `"""a""": 1` is an error (`syntax`). Nor does a quoted key interpolate: `"${kind}": 1` is an error (`syntax`), and a computed key, `("${kind}"): 1`, is how a key is built from a value. A name read after a dot is quoted as a key is, where it is no identifier — `times."bake-time"` (§7.4) — and does not interpolate either: `times."${kind}"` is an error (`syntax`), and `times[kind + "-time"]` reads a field by a key built from a value.

A computed key is evaluated at load (§3.6), and must yield a string or a pattern, or be an axis written alone, `(~tone)`; anything else, a formula (§10.4) included, is ⊥ (`type-mismatch`):

- a string names one field, and takes `:`, `?:` or `=` as any key does: `(k) = v` is an edit (§9);
- a pattern or an axis makes the entry a key rule (§4.2) for the other fields whose names it passes, and takes `:` only: written with `?:` or `=`, it is ⊥ (`type-mismatch`).

**A key may be a path.** `mars.presentation.bar: true` is its nesting written out, `mars: { presentation: { bar: true } }`, in every way: it meets the other entries of `mars` in its literal (§2.2) and in other fragments (§3.3), a name read in it is looked up as in that nesting (§3.5), and `mars.presentation.bar = true` replaces `bar` alone (§9). The `:`, `?:` or `=` belongs to the last key, and so do a function's parameters, `tools.double(x): x * 2`; a doc comment documents the last key's field. A path's first key is a field's, a definition's or an annotation's, with its sigil — `#theme.accent?: #string` is `#theme: { accent?: #string }` — and each key after a dot is a field's name, an identifier or quoted as a name read after a dot is: `"meteor-showers".presentation.bar: true`, `times."bake-time": 20`. So a computed key begins no path, `_` is in none, and no path reaches into a list: `(k).size: 1` and `steps[0].time: 3` are errors (`syntax`), as are `a.: 1` and `a."${k}": 1`, and `a._: 1` is an error (`reserved-name`), as a field named `_` is. An entry whose path is at fault is malformed (§12.2) and writes, as ⊥, the field its keys before the fault name — `steps`, and `a` in the others — and nothing where no name comes before it, as with `(k)`.

**Namespaces.** A name is looked up in the namespace its sigil names, so `int`, `#int`, `~int`, `@int` and `$int` are five different names:

| sigil | namespace | declared by | § |
|---|---|---|---|
| none | values | `name: …` | 2.2 |
| `#` | definitions, and the primitive types | `#name: …` | 4.1 |
| `~` | axes | `~name: …` | 6 |
| `@` | annotations | `@name: …` | 4.4 |
| `$` | oracles, the names the host answers | `$name: …`, a contract, or the host alone | 10 |

The sigil is written where the name is declared and wherever it is used (`#author: …`, then `author: #author`), so a field and its type never collide, in any script; nor do a field and an oracle of one name, `site` and `$site`. The name a sigil declares is an identifier, as a function's is (§7.1): `#"a b": …`, `#(k): …`, `@"a b": …`, `~"a b": …` and `$"a b": …` are errors (`syntax`).

> *Why:* many typed fields are named for their type, as `author: #author` is. Without the sigil those names would collide, and capitalization cannot tell them apart in the many scripts that have none.

**Treadle has no reserved keywords**, though it has a few reserved names (below). `for`, `in`, `if`, `each` and `use` are **contextual keywords**: they mean something only in the positions §2.2 lists, and `each` only where it begins a list's item and a variable and `in` follow it (§7.2). Any of them followed by `:`, `?` or `=` is an ordinary field name — `for: 1`, `if?: #int` and `use = 2` are fields — and `for`, `in`, `each` or `use` followed by `(` names a function, `for(x): x + 1`, while `if(` begins a conditional entry. `use` opens an import only where a *name* follows it, written bare or quoted (§2.8); nothing else may follow an identifier, so `use x` is always an import, and `use:` or `use(x)` never one. The only bare keys that are not field names are `_`, which makes a key rule and nothing else (§4.2), and `true`, `false` and `null` (below).

**Predeclared names.** The language predeclares exactly these names. Every other name a document can use comes from a fragment — the standard library's included (Appendix B) — or is an oracle, `$name`, answered by the host, or for `$device` by the implementation (§10.2, §10.5):

| name | what |
|---|---|
| `#int` `#rational` `#float` `#string` | the primitive scalar types (§5, §2.5) |
| `#pattern` `#instant` `#color` | the types of the three tagged literals (§8) |
| `#function` | the type of every function (§7.1) |
| `true` `false` `null` | the value literals |
| `_` | top: the value that admits everything (§3.1) |

None is a function or an oracle, and none can be rebound. The tags `pattern`, `instant` and `color`, and those a host gives (§8.1), are not names: a tag is read only directly before a backtick, so `pattern: 1` is an ordinary field. Each of these is an error (`reserved-name`):

- a key `true`, `false` or `null`, in every namespace: `true:`, `#true:`, `@null:`, `~false:` and `$true:` alike;
- `_` as any key but a key rule's, `_: T`: `#_:`, `@_:`, `~_:`, `$_:`, `_?:`, `_ =` and `_(x):`;
- a declaration of a predeclared type, `#int: …` or `#pattern: …`; a reference to one always reaches the language's own.

An entry whose key is reserved is malformed (§12.2), and writes nothing (§2.2): with `x: { true: 5, b: 2 }`, `x."true"` is ⊥ (`unknown-name`), and `true: 1` beside `true: 2` reports `reserved-name` twice, and nothing more. A field of such a name is written quoted, `"true": …`, and read with `a.true`.

A function's parameter, or a comprehension's or an `each`'s variable, named `true`, `false` or `null` is an error (`reserved-name`). One named `_` binds nothing, so `_` may be named more than once — `f(_, x): x` ignores its first argument, and `f(_, _)` and `for _, _ in xs` are allowed — and `_` in the body is still top.

### 2.4 Containers

There are three containers:

| container | written | holds | its order |
|---|---|---|---|
| struct | `{ mix: 5, fry: 15 }` | fields, by key | kept, but not read by the meet |
| sequence | `[ mix: 5, fry: 15 ]` | fields, by key | part of its meaning |
| list | `[5, 15]` | items, by position | its positions are its meaning |

A **struct**, `{ … }`, maps keys to values. It keeps its fields in order through evaluation and export: the order they were written in, and where structs meet, the order the meet gives (§3.7). The meet does not read that order: two structs that differ only in it meet as one value. Three things do read order: iteration — a comprehension, an `each`, `math.sum` and `math.fold` (§7.2, §7.5) — takes a struct's fields in it, a field takes the first of a literal's key rules, in written order, that its name passes (§4.2), and an error said once for several paths is said at the first of them in field order (§3.5, §12.2). A tool that rewrites a document must not reorder a struct.

> *Why:* a reader expects to find `id` and `name` where the author put them. The order is kept for the reader.

A **sequence**, `[ key: value, … ]`, is keyed and ordered, and its order is part of its meaning: `steps: [ mix: 5, fry: 15 ]` says that mixing comes first. Two sequences that order the same keys differently do not meet (`sequence-order`, §3.7).

A **list**, `[ a, b, … ]`, is positional. Lists meet position by position, so a list's length is part of what it says: `[#step]` is exactly one step. A **list tail**, `...T`, written last, stands for every further position: `[#title, ...#step]` is a title followed by any number of steps, and each of them is still met with `#step`. A list may have one tail, and a tail belongs to shapes (§4.2); a list that is only a tail, `[...#step]`, describes items without providing any (§4.3).

**Which container a bracket opens** is decided by its first entry, past any doc comments: `[` opens a sequence when that entry is keyed — a field (`name:`, `name?:` or `name =`), an annotation, a key rule, a comprehension, or a conditional entry — and a list otherwise. A sequence holds only those entries, written directly or by a template (§7.2). A definition, a function or a conditional requirement in `[ ]` is an error (`syntax`): after the first entry, a malformed entry of the sequence; as the first, a malformed item of the list it opens, whose later keyed entries are malformed items too. So `[ #t: #int, a: 1 ]` reports `syntax` twice.

`[]` is empty: a list, or an empty sequence where it meets a sequence, so with `#s: [ _: #int ]`, `x: #s & []` holds.

A struct or a sequence may carry annotations, `@name: …`, written among its entries; they describe the container, and are never among its fields (§4.4). Braces or brackets that hold only annotations describe what they are met into (§4.4).

A struct or a sequence written out in its braces or brackets is a **literal**, as a string or a number written out is (§2.5).

### 2.5 Literals

**Strings** are written in double quotes and may not cross a line. These are the escapes:

| escape | writes |
|---|---|
| `\n` `\t` `\r` | a newline, a tab, a carriage return |
| `\b` `\f` | a backspace, a form feed |
| `\"` `\\` `\$` `\/` | `"`, `\`, `$`, `/` |
| `\u{X…}`, one to six hex digits | a code point up to `10FFFF` that is not a surrogate |
| `\uXXXX`, four hex digits | JSON's form: a UTF-16 code unit, two writing a surrogate pair |

So `"\u{1F600}"` is `"😀"`, and so is JSON's `"\uD83D\uDE00"`; a formatter writes the second as the first. Any other escape is an error (`bad-escape`) — `"\q"`, `"\u{D800}"`, `"\u{110000}"` — and so is a `\uXXXX` that leaves a lone surrogate, `"\uD800"`. A string with no closing quote is an error (`unterminated-string`).

A string may **interpolate** an expression:

```treadle
name:   "Pancakes"
serves: 4
line:   "${name} serves ${serves}"    // "Pancakes serves 4"
```

Only `${` opens an interpolation — a lone `$` is itself — and `\${` writes `${` literally. An interpolation ends on the line it begins on, in a string and in a tagged literal's payload alike: a newline before its `}` ends the string or the payload there, unterminated (`unterminated-string`), and the next line is read afresh.

Interpolation writes a value's **text**:

| value | its text | for instance |
|---|---|---|
| a string | itself | |
| an exact number | its canonical form (§5.2) | `5/2`, `-3` |
| a float | the shortest plain digits that read back as the same number | `0.1`, and `2.0` as `2` |
| a quantity | its number, then its unit's text (§6.2) | `90s`, and `1.50s` as `1.5s` |
| a boolean | `true` or `false` | |
| an axis's key | its text (§6.1) | `mmHg`, `kPa` |

A float's text is never in exponent form, and a whole float's has no `.0`; a quantity's number is written as a number is. Any other value has no text — a struct, a sequence, a list, `null`, an instant, a colour, a pattern, a type, a function — and interpolating it is ⊥ (`type-mismatch`).

A **multiline string** is written between `"""` delimiters, and is raw: it has no escapes and no interpolation. Its text is what lies between the delimiters, less a newline directly after the opening one. When the closing delimiter is on a line of its own, after nothing but spaces and tabs, those are its **indentation**: the newline before the delimiter and the indentation are dropped, and the indentation is removed from every line that begins with it. A line that does not begin with it is kept whole. Lines end as §2.1 says, so a lone `\r` is text within its line, and no indentation is removed after it.

```treadle
note: """
  Mix, rest,
  then fry.
  """                                 // "Mix, rest,\nthen fry."
flat: """
  Mix, rest,
  then fry."""                        // "  Mix, rest,\n  then fry.": the delimiter shares a line
none: """
  """                                 // ""
```

**Numbers** are decimal, in ASCII digits. A number without a decimal point is an exact integer; one with a point is an inexact float (§5). A `_` may appear between two digits, as in `250_000`; anywhere else in a number it is an error (`syntax`). Two other notations are errors too (`syntax`):

- an exponent: a number directly followed by `e` or `E`, an optional sign and an ASCII digit, as in `1e6`, `1e-6` and `1.5E+3`;
- another base: a number written `0`, directly followed by `x` or `X`, by `b` or `B` and a binary digit, or by `o` or `O` and an octal digit, as in `0xFF`, `0x`, `0b101` and `0o17`.

So `0bit` and `0oz` are quantities, zero bits and zero ounces, and `10x` is ten of a unit `x`.

> *Why:* a unit may follow a number directly (below), so `1e6` would otherwise read as the number 1 in a unit named `e6`, and fail only later, as an unknown unit.

A **quantity** is a number followed by a unit. After a number, on its line, the grammar reads only what may follow a value there: an operator with an operand of its own after it, `..`, a bracket, a `.`, a `,`, a string or a payload, which open wherever they appear, the `if` of a guard (§7.2), and a comment. **Whatever else follows the number is its unit**: letters, symbols, or punctuation the grammar has no use for there, in any script.

```treadle
wait:  90s
flour: 2斤                       // a unit in any script, once a measure declares it
boil:  100°C
share: 40%                       // a % with no operand after it
cost:  5€
pace:  90 km/h                   // a unit may follow a space
area:  12m²
g:     9.81m/s²
twist: 5N·m
```

What a unit means comes from the measure that declares it (§6.2), and no character is a unit by itself: `%` is one because the standard library's `~ratio` declares it.

**An operator after a number is the grammar's where an operand of it follows**, as a bound follows `..` (§2.6): where the token after it can begin that operator's operand. Otherwise it belongs to the unit. So `%` is the remainder or a unit by what follows it, never by spacing:

| written | reads |
|---|---|
| `40 % 3`, `40%3`, `40 % n`, `40 % (n + 1)` | the remainder of 40 by 3, by `n`, by `n + 1` |
| `40%`, `40 %`, `(40%)`, `40% + 5%`, `50% - 10%`, `40% * 2`, `40%..60%`, `c ? 40% : 0%` | `%` as a unit: the sum is 45%, the difference 40% and the product 80% |
| `40%/s` | forty of the unit `%/s` |

A sign begins no operand of an arithmetic operator (§2.6), so `50% - 10%` is 40%, and `40 + -3` reads `+` as a unit, an error (`unknown-unit`) whose message says to write `40 + (-3)`.

**A unit is written as one word.** It follows its number directly or after spaces on the same line, and a space or a line end ends it, so `40 %` and `40%` are one quantity, and so are `90 km/h` and `90km/h`. Inside it:

- a `/` or a `·` directly followed by a unit name continues it, so dividing a quantity by a value needs a space: `90s / n` divides, and `90s/n` is a quantity in a unit called `s/n`. A `/` with no unit before it divides, so `90/h` is `90 / h`. Everything after the `/` is below the line, as in `9.81m/s²`, and a second `/` is an error (`syntax`): `9.81m/s/s`.
- a superscript directly after a unit name is its power: `90s²` is a quantity in `s²`, and `(90s)²` is `90s` squared (§6.2). A power in a unit is not zero: `5m⁰` is an error (`syntax`).
- `·` joins a unit's names and begins none, so `5·m` is an error (`syntax`).

A **tagged literal**, ``tag`payload` ``, is text in some other notation, read by the parser the tag names: `` pattern`[a-z]+` ``, `` instant`2026-01-01T00:00:00Z` ``, `` color`#f28c00` ``. §8 specifies them.

### 2.6 Expressions

A value is an expression. From loosest to tightest binding:

| operators | meaning |
|---|---|
| `c ? a : b` | the ternary: `c` must be a `#bool` (§7.4); right-associative |
| `\|` | disjunction: alternatives (§3.4) |
| `&` | the meet (§3.3) |
| `\|\|` | logical or |
| `&&` | logical and |
| `==` `!=` | equality |
| `<` `>` `<=` `>=` | comparison |
| `..` | range: `0..59`, and one open at either end, `0s..` and `..10` (§5.3, §7.2) |
| `+` `-` | addition, subtraction |
| `*` `/` `%` | multiplication, division, truncated remainder (§5) |
| `!` `-` (prefix); `*` (prefix, on a whole arm of a disjunction only) | not, negation; the default mark (§3.4) |
| `^` | power (§5.3): right-associative, and tighter than a prefix, so `-2^2` is `-4` |
| `a.b`, `f(x)`, `a[i]`, `a²` | member, call, index, and a power written in superscript |

`..` joins two operands, or takes one alone on either side, and does not chain: `1..2..3` and `0.. ..5` are errors (`syntax`). A bound follows `..` where the token after it can begin an operand, so `0..5` is closed and `0.. | 5` is open (§5.3). `^` groups to the right (above), and every other binary operator to the left. Parentheses group, and inside them an expression may cross lines (below).

**No operand begins with a sign right after `..` or an operator that binds more tightly** — `+`, `-`, `*`, `/`, `%`, `^`. A `-` there is an error (`syntax`) whose message says to bracket the negative: `x + (-3)`, `x^(-3)` or `x⁻³`, `0..(-1)`. After a number, such an operator has no operand, and is read as the number's unit (§2.5). A sign begins a value where no such operator comes before it: `-3`, `from: -1`, `[-1, 2]`, `(-3)`, `x < -1`, `c ? -1 : 1`.

> *Why:* after a number, an operator with no operand of its own after it is part of the unit (§2.5), so a `-` cannot begin both an operand and a subtraction: `50% - 10%` subtracts. Haskell has the same rule: a negation is no operand of an operator that binds as tightly as `+` or more.

```treadle
serves: 4
pans:   [20cm, 24cm, 28cm]
eggs:   serves * 2 + 1                  // 9: * binds tighter than +
pan:    serves > 2 ? pans[2] : pans[0]  // 28cm: an index counts from 0
```

**An expression ends at the end of its line**, unless a bracket is open; then the innermost open bracket decides what a newline is:

| innermost open bracket | a newline |
|---|---|
| `( )`, or an index's `[ ]` | is whitespace |
| `{ }`, or a list's or a sequence's `[ ]` | separates entries or items, as a comma does |

So a list written one item per line reads as it looks. Where a newline ends an expression, a binary operator, or the ternary's `?` or `:`, at the end of the line dangles: it is an error (`syntax`), not a continuation, and after a number it is part of the unit (§2.5). A `..` there ends a range open above (§5.3). Nor does a line that begins with the ternary's `?` or `:` continue the line before it (`syntax`). To continue an expression, wrap it in parentheses.

```treadle
prep:    10min
cook:    15min
offsets: [
  10
  -5                                  // two items: [10, -5]
]
total: (prep
  + cook)                             // 25min: inside ( ), a newline is whitespace
```

```treadle
total: prep +                         // syntax: the + dangles at the end of the line
  cook
```

A **reference** is a bare name — a value: a field in scope (§3.5), a function's parameter (§7.1) or a comprehension's variable (§7.2) — a `$name`, an oracle (§10.2), or a `#name`, a definition or predeclared type (§2.3). In a value position, `~name` is a measure used as a type, and must name one (§6.2), and `~name.key` is one of an axis's keys (§6.1). `a.b` reads a field; `a[i]` reads a list's item by position, or a struct's or sequence's field by key (§7.4); `f(x)` calls a function (§7.1). `.name` with nothing before it is reserved, and is an error (`syntax`).

**Open:** what `.name`, with nothing before it, means.

Comprehensions and conditional entries (§7) are entries, not expressions: they appear where fields do, and produce fields.

### 2.7 Fragments and bundles

A **fragment** is one source text; its root is the body of a struct. A **bundle** is an ordered list of named fragments that loads as one value. Both are **documents**.

The host names a bundle's fragments and gives their order; treadle itself has no filesystem, so an in-memory list, database rows and a network payload can all be bundles. A fragment's name is normalized to NFC (§2.1), and is otherwise used as the host gives it: no suffix is dropped from it, and a `µ` in it stays the micro sign. A name selects a facet key only by its directory, the part before its last `/` (§6.3), and the key it selects is read as every key is (§2.1), so a name a file system writes decomposed still selects its key, and `t/µx` selects the key `μx`. A fragment's name is unique within its bundle: two fragments of one name in one bundle are an error (`duplicate-name`), and the first in the host's order is the bundle's fragment of that name, while the later binds nothing.

One realization is standard, the **directory form**: a directory of `*.treadle` files is a bundle.

- The suffix is matched exactly: `notes.TREADLE` is no fragment.
- **A fragment's name is its file's stem, after the one directory that holds it**, when that is not the bundle's own: `recipe.treadle` is `recipe`, `locale/es.treadle` is `locale/es`, and a file at `extra/locale/es.treadle` comes to `locale/es` too. That directory's name is read as a facet's, and the file's stem as a key of that facet, when one of that name is declared (§6.3), so there is nothing deeper for a name to carry, and two files that come to one name are two fragments of one name.
- The fragments come in lexicographic order of their names, compared as strings are ordered (§7.4): by UTF-16 code unit. Two of one name come in the order of their paths within the bundle's directory, compared the same way, with a `\` in a host's path read as `/`, so of `locale/es.treadle` and `extra/locale/es.treadle`, the second, whose path sorts first, is the bundle's `locale/es`.
- **A directory is a bundle's own where a fragment in it writes `@schema` at its root** (§12.4), wherever the directory lies, a malformed entry that writes it as ⊥ included (§12.2). A file is a fragment of the bundle of the nearest such directory above it, its own directory included, and, where no directory above it is one, of the directory the host names; so a bundle's fragments leave out every file under a directory below it that is a bundle's own.

```
kitchen/
  pancakes.treadle          the fragment pancakes
  recipe.treadle            recipe
  locale/es.treadle         locale/es, which selects the key es of ~locale (§6.3)
  pantry/stock.treadle      writes @schema, so pantry/ is a bundle of its own, and this its fragment stock
```

This bundle's fragments load in the order `locale/es`, `pancakes`, `recipe`.

Ahead of a bundle's own fragments come the bundles it imports (§2.8), and ahead of those, the standard library (§12.5).

**The order of a bundle's fragments matters** in these places:

- of two fragments of one name, the first is the bundle's (above);
- the first fragment to name a field fixes its place in a struct, where no shape names it (§3.7);
- a value's spelling — a quantity's unit, a struct's provenance — follows the first fragment (§3.3, §4.5, §6.2);
- an edit replaces what earlier fragments said (§9);
- the bundles a fragment imports come in the order of their `use` entries (§2.8);
- axes nest in the order they are declared (§6.4);
- of two declarations of one axis, the first declares it, and the later is `duplicate-name` (§6.1).

Otherwise a bundle's meaning does not depend on the order of its fragments.

**A bundle has one root scope.** Definitions, functions and named values resolve across its fragments, in any order; a root name that several fragments write meets across them. A **schema** is no special kind of file: it is the fragments that hold a document's definitions.

### 2.8 Imports

A bundle may bring in another bundle with `use`, at the root of a fragment:

```treadle
use house_style                    // house_style's fragments join this bundle
heading: { font = "Georgia" }      // and this fragment edits what they said
```

`use B` **adds B's fragments to this bundle**, ahead of its own. The result loads like any bundle: B's fields meet this bundle's, and this bundle's edits (§9) come after the fields they replace. B's fragments keep the names B gives them, unique within B alone (§2.7), so B's `main` and this bundle's `main` are two fragments, not two of one name. Where a place is told, an imported fragment is named by the name `use` wrote and its own, joined by `:`: an error in B's `main` is said at `B:main`, line and column after it, as in `B:main:2:8`, and an error's fragment (§12.2) is `B:main`. Two fragments B gives one name are an error as in any bundle (§2.7): where B holds two named `m`, the later is `duplicate-name`, said at `B:m`, and binds nothing. Extending a bundle — "this style is that one, with another font" — and sharing one — "both read the same table" — are both a matter of adding its fragments.

**B's root annotations are B's own.** An annotation describes what it is written on (§4.4), and one at B's root describes B, not the bundle that uses it. So `use B` adds B's fields and definitions, with what describes them, and not the annotations at B's root, which this bundle's root does not meet: a bundle and one it uses each say what they are, `@schema` among them (§12.4), and saying different things is no conflict. Where B loads alone, its root annotations are read as any bundle's are.

A bundle that imports several takes them in the order of its `use` entries: the fragments that write them in load order, and within a fragment, in written order. Each imported bundle comes after the bundles it imports itself.

**A bundle's name may be quoted.** `use "house-style"` imports the bundle of that name. The two forms name the same bundle — `use B` and `use "B"` are one import — and the quoted one exists because a bundle's name is the *host's*, not a treadle name: a host may name one with a hyphen, a dot or a slash, none of which an identifier admits. The quoted form is a key string (§2.3): it does not interpolate, since the name must be known before anything is evaluated, and `use "${…}"` is an error (`syntax`).

The host resolves the name, against whatever collection of bundles it keeps. Resolution happens at load, and is recursive, so an imported bundle may import another. Each bundle is added once, where it is first reached, so a cycle of imports adds nothing twice and is not an error — but a bundle's `use` of itself, which can only be a mistake, is an error (`self-import`). So is a `use` the host cannot resolve (`unresolved-import`).

`use` is the one way a document names another bundle.

**Open:** importing only some of a bundle's declarations. The form `use B (a, b)` is reserved for it: it parses, and is an error (`syntax`).

## 3. Evaluation

Evaluating a bundle meets everything it says into one value. In brief, as the sections below state in full:

1. **Values form a lattice**, ordered by how much they admit, from top, `_`, which admits everything, down to bottom, ⊥, which admits nothing (§3.1).
2. **Each value is vocabulary or a claim**, by where it is written: a shape, offered for things to satisfy, or something a document asserts (§3.2).
3. **A field is the meet of everything that reaches it**: every fragment's literals for it, the values met into it by name, and the shapes its containers' shapes give it, by name, or by key rule where no shape names it. They are one chain, however it is written, grouped, ordered or split across fragments (§3.3).
4. **The meet's rule is chosen by the roles it meets** (§3.3). Shapes compose: the result admits every field either admits, demands every field either demands, and meets their constraints. Claims co-author: equal data is one, and different data conflicts. A claim conforms to every shape it meets, together. So a field holds data, what its claims write and its shapes give, and the constraints written for it; its data is what is exported (§12.1).
5. **A disjunction is one of its arms** (§3.4): a meet with it meets each arm, and an arm the meet makes ⊥ drops.
6. **Demands are judged when the load is whole** (§4.3), against everything the field has met, and so are the arms a meet leaves (§3.4).
7. **A name is found in the bundle's combined value** (§3.5). A shape's fields are read anew in each claim it meets, and a claim's where the claim is written.
8. **An edit replaces what the claims before it wrote**, in load order, and the data the shapes before them give, and keeps what those shapes constrain (§9).
9. **Only spelling and edits read operand order**: a struct's field order, its provenance and a quantity's unit follow the first operand to write them, and an edit replaces what the operands before it wrote (§3.7, §4.5, §6.2, §9).

### 3.1 Values

**Types are values**, so a schema is an ordinary document, a type can be passed around like any value, and a schema for schemas is an ordinary schema. Values are ordered by how much they admit, and so form a lattice. At the top, ⊤ admits everything, and is written `_`; a constraint such as `#int & 0..59` admits some values; a concrete value such as `31` admits only itself; and at the bottom, `⊥` admits nothing. Read as the sets of values they admit, each holds the next:

```
_   ⊇   #int   ⊇   #int & 0..59   ⊇   31   ⊇   ⊥
```

The meet, `&`, is the most that satisfies both its sides (§3.3), and a disjunction, `|`, holds alternatives (§3.4). Top and bottom act on them as in any lattice:

```
x & _    is   x       top constrains nothing
x & ⊥    is   ⊥       nothing satisfies both
x | ⊥    is   x       an alternative that fails drops out
```

`_` is top in every position: as a key rule's test, `_: T`, it is the test every name passes (§4.2), so `{ _: _ }` admits any field holding anything. ⊥ is never written: a value comes to ⊥ when something is wrong, and an error says what (§1.2).

> *Why:* top, bottom and meet are lattice theory's names, as the algebra is lattice theory's, so a reader who knows them knows the rules.

The kinds of value are:

- **scalars** — strings, numbers (`#int`, `#rational`, `#float`; §5), booleans, `null`, and an axis's keys (`~pressure.mmHg`, §6.1);
- **quantities** — a number with a unit (§6.2);
- **instants**, **colours** and **patterns**, written as tagged literals (§8);
- **structs**, **sequences** and **lists** (§2.4);
- **constraints** — top (`_`), the primitive types, ranges (`0..59`), a pattern constraining a string, a measure used as a type (`~duration`), and any key of an axis (`~pressure._`, §6.1);
- **disjunctions** — alternatives, `a | b` (§3.4);
- **functions** (§7.1);
- **formulas** — values that wait for a run (§10.4).

### 3.2 Vocabulary and claims

Every value has a **role**: it is **vocabulary** — a shape, offered for things to satisfy — or a **claim**, something a document asserts. The role is not a type; it tells the meet which question it is being asked (§3.3). It is decided by where a value is written:

- a value written in a definition, or in an oracle's contract (§10.3), is vocabulary, except the value an annotation gives, `@name: …`, which is a claim (§4.4);
- a reference to a definition takes the role of where it is written. In a definition or a contract, an annotation's value there included, it is vocabulary, as everything written there is. Anywhere else it is a claim, unless the definition only describes (below): it takes what the definition gives (§12.1) and answers what it demands (§4.3), and a claim's disjunction of definitions is decided as any claim's is (§3.4). So with `#pt: { x: 0, y: 0 }`, `q: #pt` is `{ x: 0, y: 0 }`, and with `#salad: { dish: "salad", vegan: #bool }`, `menu: [{ starter: #salad }]` leaves `vegan` missing (`missing-required`). A reference that reaches a field holding vocabulary, as `#o.#i` does, takes its role the same way;
- **a definition that only describes waits where a claim names it.** A definition gives a claim data where a value it fixes crosses as the claim's (§12.1): its own value, where it answers (§4.3), or a field's or an item's that answers, or an arm's, holding data at any depth, a function holding none. One that gives none — constraints, optional fields with no value, a list's tail, functions, containers that answer nothing — is held where a claim names it as a type is: unanswered (§4.3), as `n: #int` is, and data met with it, `{}` included, makes it a claim. So with `#time: { hour: #int & 0..23, minute: #int & 0..59 }`, `at: #time` waits for its answer and exports nothing, `at: #time & { hour: 7 }` leaves `minute` missing, and `at: #time & {}` leaves both missing. It waits so as an arm of a claim's disjunction and an item of a claim's list too, written there or given by a definition the claim names: with `#a: { x: #int }`, `v: #a | { x: 2 }` is undecided, as `v: #int | 2` is (§3.4);
- any other value a document writes is a claim;
- vocabulary met with vocabulary is vocabulary, and anything met with a claim is a claim — once a document has asserted something, the result is that assertion;
- what a shape gives a claim — a value it fixes that the claim does not restate (§12.1) — is the claim's, wherever a claim reads it: with `#s: { a: [1, 2] }` and `x: #s & {}`, `y: x.a` is a claim, as `x.a` is where it is exported and where it is edited (§9). The shape's own fields still read one another as the shape wrote them.

```treadle
#recipe:  { name: #text, serves: #int & 1..12 }       // vocabulary: written in a definition
pancakes: #recipe & { name: "Pancakes", serves: 4 }   // a claim, written against #recipe
```

**A claim is finite.** A claim that contains itself — `x: { q: x }`, or `x: { q: y }` beside `y: { r: x }` — is ⊥ (`reference-cycle`), reported once, at the reference that returns to the ring's member that comes first in field order (§3.7), or, where the ring runs through an edit's own value, at the path §3.5 gives that cycle. Every claim on the ring is ⊥, and whatever reads one is ⊥ with no error of its own: with `x: { q: x, r: 1 }`, `y: x.r + "s"` reports nothing more.

**Only vocabulary may refer to itself**, and only inside a container, where a shape describes its parts: as a field's value, a key rule's, a list's item or tail, or what an annotation holds. An annotation's value is a claim (§4.4), so `b: { x: 1, @n: b }` contains itself, and is ⊥. A reference to a definition written in a definition is vocabulary, in an annotation's value too, and brings the definition's shape without its annotations (§4.4), so a definition's annotation may hold the definition: `#a: { @name: #a, k?: #int }` is no cycle, and its `@name` holds `#a`'s shape. A claim of a definition holding itself holds no ring either, since a shape gives nothing through itself (§12.1): with `#c: { n: #c }`, `z: #c & {}` leaves `n` missing (`missing-required`).

```treadle
#node: { value: #int, next?: #node }     // a shape may describe itself
#tree: #int | [...#tree]                 // an integer, or a list of trees
```

A definition whose value needs its own, `#a: #a` or `#a: #a & { x: 1 }`, is ⊥ (`reference-cycle`, §3.5).

> *Why:* a description may mention itself, but an assertion cannot contain itself. Exported, a self-containing claim would have to be cut somewhere, silently losing a field.

### 3.3 The meet

`&` is the **meet**: both at once. Met with a constraint, a value narrows — `#int & 1..12` is a narrower value than `#int` — and a claim met with a shape must satisfy it. Two shapes compose into one: it keeps every constraint of both, admits every field either admits, and demands every field either demands. A struct's fields accumulate under a meet, because each side constrains fields the other leaves open. A conflict is ⊥: never silent, and reported once, at the field where it was introduced (§12.2).

```treadle
a: #int & 1..12 & 4                       // 4
b: { name: "Pancakes" } & { serves: 4 }   // { name: "Pancakes", serves: 4 }
c: 4 & 5                                  // ⊥ (conflict)
```

The meet is commutative, associative and idempotent: however a chain of meets is grouped or ordered, it comes to the same value, a disjunction of shapes included (§3.4), and the fragments that write one field are one such chain (§2.7). An edit is no meet: it replaces what was said before it (§9). Only the value's spelling follows the left operand — a struct's field order where no shape orders it (§3.7), its provenance (§4.5), and a quantity's unit (§6.2), so `90s & 90_000ms` is `90s` and `90_000ms & 90s` is `90_000ms` — though an arm of a disjunction keeps its own unit (§3.4).

It is one operation with **three rules**, chosen by the roles of the operands:

| operands | the rule | the question | a field only one side names |
|---|---|---|---|
| vocabulary & vocabulary | **compose** | what is the combined shape? | admitted: it is the other shape's contribution, and the other's key rules do not judge it |
| claim & vocabulary | **conform** | does this claim satisfy the shape? | the claim's: ⊥ (`field-not-allowed`), unless the shape admits it (§4.2); the shape's: a demand, unless optional (§4.3) |
| claim & claim | **co-author** | what do the two say together? | admitted: neither side is a shape |

```treadle
#info:   { name: #string }
#author: #info & { email?: #string }               // compose: name and email
author:  #author & { name: "Ada", nmae: "Ada" }    // conform: nmae is ⊥ (field-not-allowed)
title:   { en: "Pancakes" } & { es: "Tortitas" }   // co-author: { en: …, es: … }
```

So composing `#author` admits the fields `#info` names, and conforming `author` refuses `nmae`, because there an unknown field is a typo. Two fragments that each write a translation of `title` co-author it, as the two literals above do, and closedness (§4.2) never arises.

**A claim is checked against every shape it meets, together.** In `{ a: 1, b: 2 } & #A & #B`, the claim is conformed to `#A & #B`, the composition of both shapes — not to `#A` and then to `#B`, which would refuse `b` before `#B` could admit it:

```treadle
#A: { a: #int }
#B: { b: #int }
x:  { a: 1, b: 2 } & #A & #B           // { a: 1, b: 2 }: #A & #B admits both fields
```

So neither the order nor the grouping of a chain changes what a claim is allowed to say. The shapes key rules give a field are among the shapes a claim meets (§4.2). A disjunction is among a chain's shapes where each of its arms is a shape, a scalar or `_` (§3.4), and among its claims otherwise.

**Where the two sides disagree**, the meet is ⊥, and the code names the disagreement:

| the two sides | for example | ⊥ |
|---|---|---|
| two different scalars, quantities of one dimension, instants, colours or values of one host's tag, or patterns given as data with different texts | `4 & 5` | `conflict` |
| a quantity against a string, a boolean, `null` or an instant | `90s & "90s"` | `conflict` |
| a scalar, quantity, instant, colour or value of a host's tag against a container, or containers of different kinds | `1 & [1]`, `90s & [1]`, `{ a: 1 } & [1]` | `conflict` |
| two lists of different lengths (§2.4), unless a tail covers the extra positions | `[1, 2] & [1]` | `conflict` |
| a value against a type it is not an instance of, or a value that is no string against a pattern | `"4" & #int`, ``5 & pattern`[a-z]+` `` | `type-mismatch` |
| a number, quantity or instant outside a range | `13 & 1..12` | `out-of-range` |
| a string a pattern does not match | ``"Ab" & pattern`[a-z]+` `` | `pattern-mismatch` |
| two types that share no value, or constraints on different kinds of value | `#int & #float`, `#string & 0..5` | `type-mismatch` |
| a measure used as a type against anything but its quantities (§6.2) | `5 & ~duration`, `#int & ~duration`, `0s..5s & ~length` | `unit-mismatch` |
| two ranges that share no value | `0..5 & 10..20` | `out-of-range` |
| a quantity against a bare number, or quantities of two dimensions (§6.2) | `90s & 90`, `1m & 1s` | `unit-mismatch` |
| two sequences that order the keys they share differently (§3.7) | `[a: 1, b: 2] & [b: 2, a: 1]` | `sequence-order` |
| a function against anything but `_` and itself (§7.1) | `f & 1`, with `f(x): x` | `conflict` |

Three things the table does not show:

- An exact number and a float are always different, though they may compare equal: `1 & 1.0` is ⊥ (`conflict`, §5.3, §6.2).
- A shape's item at a position the claim lacks does not fill it, as a shape's field would (§12.1), so with `#l: [1, 2, ...#int]`, `#l & [1]` is ⊥.
- Two constraints that no value can satisfy are ⊥ where their kinds decide it, as in the table. A pair only a value can refute, `#int & 1.5..1.7`, is ⊥ when a value meets it.

### 3.4 Disjunctions and defaults

`a | b` is a **disjunction**: the value is one of its **arms**. A prefix `*` marks one arm as the **default**:

```treadle
mode: *"light" | "dark" | "auto"     // "light", unless something chooses
```

The `*` marks a whole arm, so an arm that is a meet is bracketed: `*(1 & #int) | 2`. A disjunction used as an arm of another, written or through a reference, contributes its arms, and its default marks the arm it marked: with `#size: *"m" | "s" | "l"`, `#size | "xl"` is `*"m" | "s" | "l" | "xl"`. A `*` on such an arm marks every arm it contributes, so `*(1 | 2) | 3` marks two. Marking two is an error (`ambiguous-default`), and so is a `*` on anything but a whole arm of a disjunction (`syntax`): `x: *1`, `*1 & #int | 2`, `[*1]`, `f(*1)`, `-*1`. A disjunction marked twice keeps its arms and its marks, and has no default while two arms it marks remain: reading it is ⊥, said where the marks were written and nowhere else (§12.2).

**A meet with a disjunction meets each arm**, as "and" meets "or": `(a | b) & c` is `(a & c) | (b & c)`, each arm met with the other side by the rule their roles choose (§3.3), and an arm whose meet is ⊥ drops. So a meet narrows a disjunction: a claim is conformed to each arm of a disjunction of shapes, and selects the arm it satisfies, since each arm is closed (§4.2) and judged by its demands when the load is whole (below); and a shape composed with a disjunction of shapes composes with each arm, and each arm admits every field either names, as any composition does (§3.3). A literal holding only annotations describes a field in the arms that declare it, and drops no arm (§4.4). Each arm's meet orders its fields as any meet does, its left operand first (§3.7), and an arm that survives keeps its own unit, whichever side of the meet it is on. When no arm survives, the meet is ⊥ (below).

```treadle
#circle: { radius: #int }
#square: { side: #int }
#shape:  #circle | #square
#tagged: #shape & { label?: #string }               // both arms, each with label
#sized:  #shape & { radius?: 1..9 }                 // both arms: the square admits a radius too
#round:  (#circle & { radius: 1..9 }) | #square     // narrowed: the arm meant, written as that arm
logo:    #shape & { side: 4 }                       // { side: 4 }: the circle refuses side
wait:    90_000ms & (90s | 2min)                    // 90s: the arm keeps its unit
count:   (1 | 2) & 3                                // ⊥ (conflict): each arm refuses 3
```

> *Why:* one rule, the one logic gives "and" over "or", holds however a chain is grouped or split, and a shape reflects as exactly its arms. To narrow one arm, write that arm.

**Where no arm survives, the meet says what its arms agree on**, judged at the meet that left none, in the meet's order (§12.2). Each choice there of an arm of each disjunction, met with the values beside them, is refused by the code of each term of its arms — the values an arm joins with `&` — that refuses the value itself rather than a field of it, and a code every choice gives is the meet's, the first of them the first choice gives. Otherwise, where the choices are refused for different reasons, the meet is ⊥ (`no-disjunct`). So `#number & 0.25..2 & 3` is ⊥ (`out-of-range`), each arm's range refusing 3, though `#float` refuses it too; `#number & "x"` is ⊥ (`type-mismatch`); `("s" | "m") & "xl"` and `(1 | 2) & (3 | 4)` are ⊥ (`conflict`); and `(#int | "auto") & 3.5` is ⊥ (`no-disjunct`), one arm refusing its type and the other its value.

A chain split across fragments is one chain too: with `logo: (#circle | #square) & { side: 4 }` in one fragment and `logo: { colour: "red" }` in another, in either order, `logo` is ⊥ (`no-disjunct`), as `(#circle | #square) & { side: 4 } & { colour: "red" }` is, since no arm admits both `side` and `colour`.

**An arm a meet leaves is judged by its demands when the load is whole**, as every demand is (§4.3): an arm of a disjunction still undecided then that leaves a demand unanswered which another arm does not is ⊥, and drops; where none survives, the field is ⊥ (`no-disjunct`). With `#dot: { radius: #int, label?: #string }` and `#tag: { label?: #string }`, `x: (#dot | #tag) & { label: "a" }` is the tag's `{ label: "a" }`, unless another fragment gives `x` a radius. A default decides nothing here, since it chooses only where a value is needed (below): `x: (*#dot | #tag) & {}` is the tag's `{}`, its default arm dropping for the radius it lacks. A demand every arm leaves unanswered tells no arm from another, so it drops none: the arms are decided as below, and the field lacks it whichever arm it is, as with one shape (`missing-required`). With `#ring: { radius: #int, width?: #int }`, `y: (#dot | #ring) & {}` lacks its radius, and `(#dot & { label: "a" }) | (#ring & { width: 2 })` is undecided, its arms holding different data.

One disjunction met with another meets each arm of one with each arm of the other: the meets that are not ⊥ are the result's arms, in the left's order, and equal ones are one (below). So `(1 | 2 | 3) & (2 | 3 | 4)` is `2 | 3`, and `(#int | 0..2) & (#int | 0..2)` is `#int | #int & 0..2 | 0..2`, the values of either in three arms.

**A meet decides the default from the marks its arms were met from**, each operand's marks its own even where two operands hold one disjunction: the default is the arm met from every mark that some arm still carries. So a default one side marks stays if its arm survives — `(1 | 2 | 3) & (*2 | 3 | 4)` is `*2 | 3`, in either order — and where each side marks one, the default is where the two meet: `(*#int | #string) & (*1 | "a")` is `*1 | "a"`. Where no arm is met from every surviving mark, each arm met from one stays marked, as in a disjunction marked twice: `(*1 | 2) & (1 | *2)` has no default while both remain, and reading it is ⊥ (`ambiguous-default`), said once, where a conflict of that meet would be (§12.2). A later meet that leaves one chooses it, so `(*1 | 2 | 3) & (1 | *2 | 3) & (1 | 3)` is `*1 | 3`, however it is grouped. A side already marked twice keeps every mark that survives, so `(*1 | *2) & 1` is `1`, and one still marked twice is that side's ambiguity, said already.

**A disjunction of one value is that value.** Equal arms are one arm, spelt as the first of them, whether written so or left so by a meet, and a disjunction with one arm is that arm's value. Two arms are equal when they have the same role — a shape arm never merges with a claim arm, but a scalar, a quantity, an instant or a pattern is compared as data whoever wrote it, as export reads one (§12.1) — and are structurally identical: numbers or quantities that meet (§5.3, §6.2); equal strings, booleans, instants or `null`; the same constraint, as in `#int | #int`; or containers of one kind with the same fields, a sequence's in one order, or the same items and tail, holding equal values, with the same `?` marks, the same key rules giving equal shapes, the same definitions holding equal shapes, the same conditional requirements, and the same closedness. Annotations do not count. A field that holds no value yet is equal only to the same: `_` to `_`, and a value a shape computes from fields it leaves open to one computed by the same written expression, in the same container, as a function is equal only to itself (§7.1). Containers compare by the fields they give, however written, and where comparing two arms meets again a pair it is already comparing, as shapes that describe each other make it do, that pair is equal. So `x: 1 | 1` is `1`, `90s | 90_000ms` is `90s`, `4 | #four` with `#four: 4` is `4`, and `{ a: 1 } | { a: 1 }` and `{ for i in [1] { a: i } } | { a: 1 }` are each `{ a: 1 }`, while `1 | 1.0` has two arms, and so do `{ #k: 1, v: 1 } | { #k: 2, v: 1 }`, and `{ a?: 1 } | { a: 1 }` in a definition, or in a claim met from such shapes: with `#v: { a: #int } | { a: #int, b?: 2 }`, `#v & { a: 1 }` keeps both arms. A default on a merged arm stays with it, and marks that land on one merged arm are one default: with `#ports: *8080 | 443`, `*8080 | #ports` is `*8080 | 443`.

**A default is taken when a value is needed and nothing has chosen**:

- when an operator reads the disjunction — arithmetic, a power, equality, comparison, a range's bounds, logic, `!` or `-`;
- when it is a condition: of an `if`, a comprehension's guard (§7.2) or a ternary;
- when it is interpolated, iterated, or called (`h(1)` with `h: *f | g`);
- when it is read into (`a.b`, `a[i]`), or used as a key (`a[k]`, `(k): …`) or as a unit's size;
- and when it is exported (§12.1).

Passing it to a function or naming it in another field does not choose: the disjunction travels until something needs a value.

```treadle
count: *1 | 2
next:  count + 1                      // 2: arithmetic takes the default
same:  count                          // *1 | 2: naming it does not choose
two:   same & 2                       // 2
mode:  (*"light" | "dark") & "dark"   // "dark": the meet has chosen
```

Where a value is needed and there is no default, the reading is ⊥: `(1 | 2) + 1` is ⊥ (`type-mismatch`), and so is a field read from it (`unknown-name`). But inside a shape, an operator that reads it, like one that reads a constraint, has no value and is no error (§3.5). A disjunction narrowed to arms that exclude its default has no default: `(*1 | 2 | 3) & (2 | 3)` is `2 | 3`, and adding 1 to it is ⊥ (`type-mismatch`).

**A claim is decided.** A claim's disjunction — one with a claim among its arms — that still has more than one arm and no default when the load is whole is decided where its arms agree on its data: what each holds as data — what the claim writes, the definitions it holds, and what its shapes give it, but not the shapes it met — is one value, and the claim is that value, spelt as the first arm. Arms that hold different data are ⊥ (`undecided`), said once at its field: `port: 80 | 443` that nothing narrows is ⊥, and so is `c: #colour` with `#colour: "red" | "blue"`, while with `#link: #text | { url: #string }`, `x: #link & { url: "https://a" }` is `{ url: "https://a" }`. One disjunction handed on by name is undecided once, at the first of its fields in field order. Vocabulary is exempt, since a shape may leave its choices open (§4.3), and so, at load, is a disjunction an arm of which holds a formula, which a run decides: it is a formula itself (§10.4), and at a run an arm drops where a formula it holds is ⊥, and the arms left are decided as above, so arms that hold different data at that run are ⊥ (`undecided`), and where no arm is left the field is ⊥ (`no-disjunct`). With `$site: { n: #int }`, `#low: { x?: 1..5 }` and `#high: { x?: 6..9 }`, `v: (#low | #high) & { x: $site.n }` is `{ x: 3 }` at a run that answers `3`, and `{ x: 7 }` at one that answers `7`.

A definition's field with a default, optional or not, gives its default to a claim that leaves the field out:

```treadle
#shirt: { size: *"m" | "s" | "l" }
mine:   #shirt & {}                   // { size: "m" }
```

A field a claim leaves out, or writes as a definition it names (§3.2), takes as its data what its shapes give, and a disjunction of shapes gives each arm's: the claim judges those arms as it judges its own, so an arm that leaves a demand unanswered which another arm does not drops, and the arms left are decided as above. With `#media: (#stored | #file)`, `#stored: { hash: #string }` and `#file: { file: #string }`, `#kind: { m: #media } & { m: { file: "f" } }` gives `#kind & {}` the value `{ m: { file: "f" } }`, as it gives `k: #kind`. Where every arm drops the field is ⊥ (`no-disjunct`), and a demand every arm leaves unanswered is the field's, as when the claim writes it; where no arm gives data, the field has none (§4.3).

### 3.5 Names and references

A bare name resolves **lexically**: in the container where it is written, then in each enclosing container out to the root of the bundle. A `#name` is a predeclared type (§2.3), or resolves the same way among definitions. A `$name` is an oracle (§10.2), whatever the document binds: no field, parameter or variable hides it. A name that nothing binds is ⊥ (`unknown-name`). A unit's size and an oracle's contract read fewer names: no claim's, nor, in a size, a host's (§6.2, §10.3).

```treadle
serves:   4
pancakes: { serves: 2, flour: serves * 100 }   // flour: 200, from the nearer serves
eggs:     serves * 2                           // 8
```

A function's parameters and a comprehension's variables are found after the fields of its body and before the container around it, so a field of the body hides them: in `a: { for v in [7] { v: v } }`, `a.v` is ⊥ (`reference-cycle`).

**References are order-free.** A field may refer to a field written after it, in an enclosing container, or in another fragment of the bundle: `total: prep + cook` may come before `prep` and `cook`, or in another file. A path reaches into a value: `recipe.serves`, `scores[0]`.

**Evaluation is lazy**: a field is evaluated when something first needs it, which is what lets references ignore order, and a load goes on to evaluate every field, so what nothing reads is still checked (§12.2). A value whose evaluation needs its own value is ⊥ (`reference-cycle`), reported once — as distinct from a shape that refers to itself inside a container, which is allowed (§3.2):

```treadle
a: b
b: a                                  // reference-cycle
```

**A value's cycle is reported at its member that comes first in the bundle's field order** (§3.7), a container's own fields before the fields that follow it, wherever evaluation enters the cycle (§12.2), and a claim's ring at the path §3.2 gives it: with `a: { c: b }` followed by `b: a.c`, the cycle is reported at `a.c`, and with the two written the other way round, at `b`. A cycle through an edit's own value is reported at the path of its member in the edit's value, wherever its other members are written (§12.2): with `a: b` and `b: a` in one fragment and `a = b` in a later one, at `a`. A definition's own cycle is reported once, as the definition alone reports it, whatever reads the definition first.

**A container is searched as the bundle has it**, not as one fragment wrote it. The container is the field's whole value: its operands (§12.2) — what every fragment writes for that field, and every shape and value met into it — met into one, with every edit applied (§9). A field is found there whichever of them wrote it, and a field a shape declares and nothing fills is found holding its constraint. So in `p: { b: a + 1 }`, `a` may come from any of these, and `b` is `2`:

- another fragment's `p: { a: 1 }`;
- the same field's other literal, `p: { a: 1 } & { b: a + 1 }`;
- a shape, `p: #q & { b: a + 1 }` with `#q: { a: 1, b?: _ }`;
- a value met in, `p: base & { b: a + 1 }` with `base: { a: 1 }`.

After an edit `p: { a = 5 }`, `b` is `6`. Where the field is ⊥, each of its operands is read by itself, and a name only another operand binds is ⊥ there, with no error of its own (§12.2). What the container holds hides what lies outside it:

```treadle
k:    100
base: { k: 3 }
x:    base & { a: k + 1 }             // a: 4, from base's k, not the root's
```

So a name resolves to the nearest field that declares it, filled or not. A field a shape declares, optional or required, is in every container the shape is met into, so it hides a field of its name outside that container, and where nothing fills it, a read of it finds the shape's constraint:

```treadle
serves:   4
#recipe:  { name: #string, serves?: #int, flour?: #int }
pancakes: #recipe & { name: "Pancakes", flour: serves * 100 }   // flour is ⊥ (type-mismatch): serves is #recipe's
```

A shape's field that reads such a name has no value in the claim, and is ⊥ (`missing-required`) where it is required (below). The error such a read leads to best says which declaration the name found — "`serves` here is `#recipe`'s `serves`, which nothing fills" — though its wording is each implementation's own (§12.2).

A list's item is a container as a field's value is: the literals met in one item, and the items at one position across fragments, are one. A claim's literal written as an arm of a disjunction is read at its field's place too, in the container its arm makes there: in `x: (*{ a: 1, b: c } | { z: 1 }) & { c: 5 }`, `c` is found in `x`. Read by name from elsewhere, it is the value it has at its place, as any claim is.

**A shape's fields are read in each claim it is met into**, however it is reached. A composition of shapes carries its shapes' fields, read where it meets a claim:

```treadle
#d: { k: #int, v: k * 2 }
x:  #d & { k: 5 }                     // { k: 5, v: 10 }
#s: #d
y:  #s & { k: 5 }                     // { k: 5, v: 10 }
#e: #d & { k: 5 }                     // a shape: #e.v has no value
z:  #e & {}                           // { k: 5, v: 10 }
```

In `#d` itself, where `k` is only `#int`, `v` has no value and is no error: an operator that reads a constraint, or a disjunction with no default (§3.4), has no value in vocabulary (§3.2) — inside a shape, or as a definition's own value, `#next: #int + 1` — and in a claim is ⊥ (`type-mismatch`), as `x: #int + 1` is. A read into a constraint or a disjunction with no default, or by a key that is a constraint, has none either — `({ radius: 1 } | { side: 2 }).radius`, `items[weapon]` with `weapon: #string` — and in a claim is ⊥: `unknown-name` for a field read from it (§3.4, §7.4), `type-mismatch` for a key that is one. The rule holds wherever the operator is written: in a range's bound, `0..top / 2`, or in an argument, `f(k + 1)`. A call is judged where it is written: called inside a shape, its body has no value where it reads a constraint, and is no error.

**A field a claim leaves missing is ⊥ wherever it is read**, and `missing-required` (§4.3) is its one error: what reads it is ⊥ too, with no error of its own. With `w: #d & {}`, `k` is reported missing, and `v` beside it, `w.k + 1` and `"${w.k}"` elsewhere, and a call of a function of `w` that reads `k` are ⊥. With `#d2: { k?: #int, v: k * 2 }`, `#d2 & {}` leaves `v` with no value, and reports `v` missing. A claim that no field holds is judged where it is read — by name or by key, passed to a function, read through a literal's member, held in a list item or iterated, whether it writes its literal, names a definition or meets a claim by reference: every field it refuses and every demand it leaves is said there, once for each read. So `(#d & {}).k + 1` reports `k` missing there, and with `#info: { name: #string }`, `(#info & { name: "Ada", nmae: "Ada" }).name` is `"Ada"` and reports `nmae` (`field-not-allowed`), as `(#info & src).name` does with `src: { name: "Ada", nmae: "Ada" }`.

What a claim writes is read where the claim is written, so a claim met in by reference is not read anew: in `q: { b: a }`, `a` is looked up in `q`, whatever `q` is met into elsewhere. But with `#p: { k?: #int, v?: k * 2 }` and `c: #p & {}`, `c & { k: 5 }` has `v` 10.

```treadle
a: 1
q: { b: a }
r: q & { a: 2 }                       // { b: 1, a: 2 }: q's b reads a where q is written
```

**What decides which fields a container has** — an `if`'s condition, a comprehension's source and guard, a computed key — reads the bundle this way too, with one difference. In its own container it sees only the fields that everything met into that container writes under a written name; every enclosing container it sees whole. A name that only an `if`, a comprehension or a computed key provides is looked up outward, as any name the container lacks. In a definition, what decides is read where it is written, not in each container the definition is met into (§7.2, §7.3). Any other lookup does see generated fields, so it first decides the entries that could generate the name: a computed key, and an `if` or a comprehension whose body writes the name or computes a key:

```treadle
x: 0
p: {
  if true { x: 1 }
  if x == 1 { y: 2 }                  // no y: deciding p's fields, x is the root's 0
  z: x                                // 1: any other lookup sees the generated x
}
```

Where deciding such an entry needs the value that is looking, the lookup is ⊥ (`reference-cycle`), reported once, as what is wrong in the operand whose evaluation needs its own value (§12.2): in `p: { x: y, if x == 1 { y: 1 } }`, looking up `y` decides the `if`, whose condition reads `x`, which is `y`. Deciding a container never sees what it generates, however it reaches it: while it decides, a lookup that reaches it for a name one of its entries could generate is that cycle, whichever entry would give the name, so in `x: { if true { q: 1 }, if x.q > 0 { r: 2 } }` the second condition is ⊥.

### 3.6 Load and run

A document is evaluated at **load**. Checking is evaluation: a document is checked by meeting its claims with the shapes its definitions write (§3.3). The axes are read before the claims, since they decide how each fragment's values are stamped (§6.3), so a unit's size reads no claim (§6.2). Otherwise evaluation is lazy (§3.5). Loading performs no input or output and has no side effects.

A value that reads an oracle answered only later — the time now, a sensor's reading — cannot be evaluated at load. It is kept as a formula, and the host evaluates it at a **run**, as often as it likes (§10.4). Load and run are the only two moments at which a document is evaluated.

```treadle
$sensor: { reading: #float }          // an oracle's contract (§10.3)
port:    8080                         // evaluated at load
alert:   $sensor.reading > 30.0       // a formula, unless the host answers $sensor at load
```

### 3.7 Order

A struct keeps the order of its fields, and a sequence's order is its meaning (§2.4). Where containers meet, these rules give the result its order. Only for sequences does the meet read it: two that order their keys differently do not meet (`sequence-order`).

**Field order.** In a struct a shape judges, the fields its shapes name come first, in the order their composition gives them; the other fields follow, in the order they were first named. The fields of `a & b` are named in `a`'s order, then `b`'s that `a` does not name, and across the fragments of a bundle the first fragment to name a field fixes the place of a field no shape names (§2.7). So a claim written against a shape takes the shape's order for what the shape names, and the author's for the rest, whichever side of `&` the shape is on and whichever fragment names a field first:

```treadle
#p: { a?: _, b?: _, _: _ }
x:  #p & { z: 3, b: 2, a: 1 }          // { a: 1, b: 2, z: 3 }
y:  { z: 3, b: 2, a: 1 } & #p          // { a: 1, b: 2, z: 3 }
```

A field a key rule admits is judged by the rule's shape, so with `#q: { _: { d?: *false | #bool, _: _ } }`, both `#q & { b: { x: 2 } }` and `{ b: { x: 2 } } & #q` give `b` the fields `d, x`. The rule's shape is part of the operand that wrote the rule, and orders the fields it composes first, as any shape does: with `#plain: { note?: #string, time?: #int }` and `#step: { _: #plain }`, `#step & { mix: { time: 5 } } & { mix: { note: "gently" } }` gives `mix` the fields `note, time`.

A literal that holds only annotations, which describes a field (§4.4), fixes no place for it: a field so described takes its place from whatever else names it, so with `#recipe: { name: #string, prep?: ~duration }` in `recipe.treadle`, a `locale/en.treadle` that loads first and writes `#recipe: { prep?: { @name: { full: "Preparation" } } }` leaves a recipe's fields in the order `name`, `prep`.

**Facet keys.** The keys of a facet that lists its keys come in the order it lists them, wherever its stamps or a key rule `(~f)` place them in a struct (§6.3): with `~difficulty: ["easy", "normal", "hard"]`, a value that `difficulty/normal.treadle` and `difficulty/hard.treadle` each write reads `{ normal: …, hard: … }`, though `hard` loads first. They follow the fields a shape names, and come before the rest. A facet given by a pattern lists no order: its keys are among the rest, in the order they were first named.

**Sequence order.** A sequence met with one that holds more of its keys takes that one's order: `[b: 1] & [a: 1, b: 1]` is `[a: 1, b: 1]`. A sequence's **keys** are its entries that hold a value, a claim's or one a shape gives or defaults; an entry that is ⊥, whatever made it so, holds none. An entry a shape declares and nothing has filled, optional or required, neither adds a key nor disagrees about order, through any number of meets, and the claim that fills it places it. A key a closed shape does not admit is refused first (`field-not-allowed`, §4.2), before any question of order, and orders nothing: with `#s: [a: #int]`, `#s & [z: 1, a: 1] & [a: 1, z: 1]` is `[a: 1]`, its `z` refused once, in one chain or across fragments; and with `#t: [a: #int, b: #int]`, `#t & [b: 2, z: 1, a: 1]` reports `z` and then `sequence-order`, since the claim orders `b` before `a`.

**A shape's entries come first.** Where neither side holds the other's keys, the entries a shape declares — given, defaulted, computed, or filled by a claim — keep the order it declares them in, and the keys a claim adds that no shape declares follow them, in the claim's order; but where a claim writes one of its own keys before a shape's, that order is kept. So with `#k: [k: #int, v: k * 2, _: #int]`, `#k & [k: 5, rest: 1]` is `[k: 5, v: 10, rest: 1]`, and `#k & [rest: 1, k: 5]` is `[rest: 1, k: 5, v: 10]`. A claim that orders a shape's keys differently from the shape does not meet it (`sequence-order`).

**Two keys are ordered** by the operands of the chain of `&` that writes the sequence, the fragments that write its field among them (§3.3). An operand orders the keys it holds — a shape the entries it declares, a claim the keys it writes — and orders compose: where one operand orders `x` before `m` and another orders `m` before `y`, `x` comes before `y`.

The chain's operands decide the order together, so a later one orders the sequences before it, and the sequence comes out in the one order these orders and a shape's coming first allow. It is ⊥ (`sequence-order`) where two orders disagree or nothing orders two keys, and nothing after that meet in the chain is said. So `[x: 1] & [y: 1] & [x: 1, y: 1]` is `[x: 1, y: 1]` however it is written, and `[x: 1, m: 1] & [m: 1, y: 1]` is `[x: 1, m: 1, y: 1]`, while `[x: 1] & [y: 1]` is ⊥, and so is `[x: 1, m: 1] & [y: 1, m: 1]`, which puts both `x` and `y` before `m` and orders them no further. The order a shape declares its entries in may be the one that holds both sides' keys: with `#t: [a?: #int, b?: #int]`, `([b: 1] & [a: 2]) & #t` is `[a: 2, b: 1]`, as three fragments that write `[b: 1]`, `[a: 2]` and `#t` for one field are; with `#cfg: [theme: #string, port?: *80 | #int]`, `#cfg & [theme: "dark"]` is `[theme: "dark", port: 80]`; and with `#m: [mix?: #int, _: #int]`, `#m & [rest: 1]` is `[rest: 1]`, and meets `[mix: 2, rest: 1]`. A value bound to a name is its own: `v: [b: 1] & [a: 2]` is ⊥, whatever meets `v` later.

## 4. Shapes

A **shape** is vocabulary: a value offered for claims to satisfy. It says two independent things — what it **admits** (§4.2) and what it **demands** (§4.3):

```treadle
#recipe: { name: #string, notes?: #string }   // admits name and notes, and demands name
a: #recipe & { name: "Pancakes" }             // satisfies it
b: #recipe & { name: "Crêpes", srves: 4 }     // srves is not admitted: ⊥ (field-not-allowed)
c: #recipe & { notes: "thin" }                // name is demanded, and missing (missing-required)
```

### 4.1 Definitions

A **definition**, `#name: value`, binds a shape to a name in the `#` namespace (§2.3). Its own value is vocabulary, and is never exported. A claim is written against a definition by meeting it, or by naming it, which claims what it gives (§3.2):

```treadle
#recipe: { name: #text, serves: #int & 1..12 }
pancakes: #recipe & { name: "Pancakes", serves: 4 }
```

A definition written inside a struct is visible throughout the container that struct is met into, as the bundle has it (§3.5), and nowhere outside it:

```treadle
#o: { #i: 1..9, a?: #int }
x:  #o & { a: #i & 5 }                // holds: #i is visible where #o is met
y:  #i                                // ⊥ (unknown-name)
```

Definitions may refer to themselves and to each other where a shape describes its parts (§3.2). Several fragments may write the same definition; their values compose (§3.3). A definition is never optional: `#recipe?: …` is an error (`syntax`).

### 4.2 What a shape admits

**The structs and sequences written in a definition are closed.** Conformed with a claim, a closed container admits the fields it names and those its key rules admit (below), and nothing else: another field is ⊥ (`field-not-allowed`), left out of the export (§12.1), and whatever reads it is ⊥ with no error of its own. Structs and sequences written in a claim are not closed.

```treadle
#info: { name: #string }
a: #info & { name: "Ada", nmae: "Ada" }    // nmae is ⊥ (field-not-allowed): #info names no nmae
b: { name: "Ada" } & { nmae: "Ada" }       // two claims, neither closed: both fields are kept
```

> *Why:* closedness is what turns a misspelt field into an error where it was written, and what makes a disjunction of shapes discriminate (§3.4). A host that generates types from a schema gets unions it can narrow for the same reason.

**Key rules** admit fields a closed container does not name. A key rule pairs a test on a field's *name* with a shape for its *value*, and a field the container does not name is admitted when a key rule's test passes its name:

```
{ …, _: _ }               any other field, with any value: the struct is open
{ …, _: T }               any other field, whose value is a T
{ …, pattern`p`: T }      any other field whose name matches p, whose value is a T
{ …, !pattern`p`: T }     any other field whose name does not match p, whose value is a T
{ …, (~f): T }            any other field whose name is a key of the axis f, whose value is a T
[ k: V, _: T ]            a sequence whose other entries are T
[ _: T ]                  a sequence of T, with any keys
```

A list has no key rules; its tail plays their part (§2.4):

```
[ …, ...T ]               a list whose further positions are T
```

A key rule's test is a pattern — written literally with the `pattern` tag, which `!` complements, or as a computed key, `(#slug): T` (§2.3) — an axis's keys, `(~tone): T` (§6.3), or the bare key `_`, which every name passes:

```treadle
#recipe: { name: #string }
#slug:   pattern`[a-z][a-z0-9-]*`
#menu:   { courses: [ (#slug): #recipe ] }   // a sequence of recipes, keyed by slugs
```

**The first rule a name passes decides.** Each literal applies its key rules to every field no shape of its composition names (below): the first whose test the name passes, in written order, gives the shape the field must satisfy. A key rule may be written anywhere among its literal's entries; only its order among that literal's other key rules counts.

```treadle
#counts: { pattern`n.*`: #int, _: #string }
c: #counts & { n1: 3, label: "x" }    // n1 passes the first rule, label only the second
d: #counts & { n1: "3" }              // n1 is ⊥ (type-mismatch): its rule is the first, #int
```

**Where literals meet** — two shapes, or two literals composed into one definition, whether `#d: { … } & { … }` or `#d` written in two fragments — the container names every field any of them names (§3.3), and their key rules judge only the rest. A field one of them names takes the shapes that name it, and no rule's. A field none of them names satisfies the rule each literal gives it:

```treadle
#a: { _: #int }
#b: { k: _ }
x:  #a & #b & { k: "s", n: "s" }      // k is "s", #b's; n is ⊥ (type-mismatch): #a's rule judges it

#group: { name?: #string, _: #group }
#node:  #group & { when?: #int }      // when is #node's own: #group's rule does not judge it
```

> *Why:* a shape extends another by naming fields, and it knows what it extends, while the shape it extends cannot know what will be built on it. So a field a shape names is that shape's, as closedness has it, and a key rule is the rule for the rest. A field meant to keep a rule's shape names that shape: in `#node & { part?: #group & { size?: #int } }`, `part` is a group still.

**A rule's shape is a shape like any.** Where a claim holds a field no shape names, the shape each key rule gives the field composes with the other rules' shapes, and the claim's value is conformed to that composition once, as a claim is to all its shapes (§3.3). Where they share no value, the field is ⊥ whatever the claim holds there: with `#count: { _: #int }` and `#named: #count & { _: #string }`, `#named & { n: 1 }` is ⊥ at `n` (`type-mismatch`), as `#int & #string` is. In vocabulary alone a rule judges nothing, since no claim holds the field.

A field a key rule admits holds the rule's shape met with what the claim holds wherever it is read — a member, a guard, the export alike — so a default the shape gives is there to read (§3.4):

```treadle
#opts: { _: { on?: *false | #bool, _: _ } }
o:     #opts & { a: { x: 1 } }
v:     o.a.on                         // false: the rule's default
```

**Key rules and list tails belong to shapes**, as `?` does (§4.3): one written in a claim — `_: 1` at a fragment's root, or `x: [1, ...#int]` — is an error (`vocabulary-in-claim`), and admits nothing.

**`_: _` is a key rule like any other.** A struct is closed in the sense that every field must be named or admitted by a rule, and `_: _` is the rule that admits everything, so `#article: #info & { …, _: _ }` may compose a closed `#info` into an open shape.

The cost of openness is typos: once a shape writes `_: _`, a misspelt field is admitted, because it is a field and the shape welcomes fields.

Composing, too, admits a field the other shape does not name (§3.3), because that is how one shape extends another. So a misspelt field in a definition that composes another — `#author: #info & { emial?: #string }` — declares a new field. Catching such a typo is a tool's work, not the language's.

### 4.3 What a shape demands

**A definition's fields are required**, unless marked optional with `?`:

```treadle
#recipe: {
  name:   #text      // required
  notes?: #string    // optional
}
```

Closedness says "no fields beyond these"; requiredness says "no fewer". The two are independent: a `_: _` rule relaxes the first, `?` the second, and neither excuses the other.

> *Why:* this is TypeScript's reading, and the only one under which a list of fields is a requirement rather than a suggestion.

**A demand is judged when the load is whole, and reported by the load's verification** (§12.2). A claim carries its unanswered demands, and any meet that supplies a field answers the demand for it; a demand unanswered when the load is whole is ⊥ (`missing-required`), reported once for its field. This is what lets a document be assembled from fragments: `pancakes.treadle` writes a recipe, `locale/en.treadle` supplies its `name`, and neither is complete alone.

```treadle
// pancakes.treadle
#recipe:  { name: #text, serves: #int }
pancakes: #recipe & { serves: 4 }     // name is demanded, and not answered here

// locale/en.treadle
pancakes: { name: "Pancakes" }        // answered here, so the bundle reports nothing
```

**A value answers**, wherever it comes from. A shape that writes `kind: "circle"` has answered its own demand for `kind`; one that writes `count: #int` has not.

- A scalar, a quantity, an instant, a colour, a value of a host's tag, a function and a formula answer, and so does a disjunction with a default. A constraint does not, even one a claim writes or an edit leaves, as `name = _` does (§9); nor does a disjunction still undecided (§3.4), nor a definition a claim names that only describes (§3.2).
- A container a claim writes answers, even empty, whatever it holds: `[1, #int]` in a claim answers. One a shape writes answers when it holds a field or an item that answers, or when it is **written empty**, `{}` or `[]`, and only when every field or item it requires answers too.
- A pattern given to a field typed `#pattern` is a value for that field, and answers it (§8.2).

Written empty, a container is the empty value — the one value it admits — and stays that value when a shape adds only optional fields to it, so `steps: [{}]` met with items `{ note?: #string }` crosses as `[{}]` (§12.1). What only describes answers nothing: in a shape, `{ a?: #int }`, and a key rule or a list tail — `{ _: #recipe }`, `[...#step]` — which describes fields or items without providing any. Nor does a shape answer through itself (§3.2): with `#chain: { next: #chain }`, `next` holds no answer, so `#chain & { next: {} }` is missing the `next` inside it, as every finite claim of `#chain` is (`missing-required`).

```treadle
#dish: {
  extras: {}                          // answers, and crosses as {}
  notes:  { text?: #string }          // answers nothing: it only describes
  steps:  ["mix", ...#string]         // answers, and crosses as ["mix"]
  tags:   [...#string]                // answers nothing: a tail provides no item
}
pancakes: #dish & { notes: {}, tags: [] }   // { extras: {}, notes: {}, steps: ["mix"], tags: [] }
crepes:   #dish & {}                        // notes and tags are missing (missing-required)
```

> *Why:* `{}` is written to say something — a step with no note, a choice with no settings of its own — and a shape that writes it means it as surely as a claim does. A description names what a value may hold and holds nothing, so it never answers its own demand.

**Vocabulary is exempt.** Demands attach to what satisfies a shape, never to the shape itself, so a shape may be partial. A definition carries a shape, and a claim that names the definition claims it (§3.2):

```treadle
#diet: { vegan: #bool }
#menu: [ { diet: #diet } ]            // a shape, carried in a definition
asked: [ { diet: #diet } ]            // waits for its answer, as { diet: #bool } does
menu:  [ { diet: #diet & {} } ]       // a claim: vegan is missing (missing-required)
dish:  #diet & { vegan: true }        // a claim, and checked
```

It is a claim, meeting a shape or naming one that gives data, that turns the shape into something that must be satisfied.

**A conditional requirement**, `?name: { … }`, makes fields required when the field `name` is **present** in the same container:

```treadle
#order: {
  gift?:     #bool
  message?:  #string
  wrapping?: "paper" | "box"
  ?gift: { message: #string, wrapping: _ }   // wherever gift is present, these are required
}
a: #order & { gift: true, message: "Enjoy", wrapping: "box" }   // holds
b: #order & { gift: false }           // message and wrapping are missing (missing-required)
c: #order & {}                        // holds: with no gift, neither is required
```

The field it names is one the shape declares — `?name` for any other is ⊥ (`unknown-name`) — and each field it requires is declared in the shape too, as an optional field, as `message?` and `wrapping?` are, since a required one needs no rule. The rule requires, and admits nothing, so a rule that requires a field its shape does not declare is ⊥ (`unknown-name`) where it is written, since no claim could ever satisfy it. A rule that is ⊥ arms nothing. Rules for one field compose, in one literal as in several (§2.2).

Its body is a shape, so it can constrain as well as require, and a value written there is supplied when the rule applies, as a value a shape fixes is (§12.1), and is the claim's to edit as that one is (§9): with `#order: { gift?: #bool, label?: #string, ?gift: { label: "Gift" } }`, `#order & { gift: true, label = "Grace" }` is `{ gift: true, label: "Grace" }`. It is armed by presence, not by truth: `gift: false` is present, so the rule applies, and so is a field a default fills (§3.4). The implication runs one way — an order with no `gift` needs neither field — which no plain shape can say. §7.3 contrasts presence with truth. The body reads the container it arms in, where it is armed, and is judged where it is written, armed or not, as any shape nothing uses is (§12.2): with `#large: { gift?: #bool, message?: #string, ?gift: { message: #nope } }`, `#nope` is ⊥ (`unknown-name`) though no claim arms the rule. The bodies two literals write for one field compose into one shape, judged so where the definition is written: with `#gift: { g?: #bool, m?: #string, ?g: { m: "hi" } }` in one fragment and `#gift: { ?g: { m: "yo" } }` in another, `#gift.m` is ⊥ (`conflict`), armed or not, and a claim that arms the rule says nothing more of it.

**`?` belongs to shapes.** A claim demands nothing, so `gift?: true` in a claim releases no demand; it is an error (`vocabulary-in-claim`), and binds as `gift: true`. A conditional requirement in a claim, `?gift: { … }`, is an error (`vocabulary-in-claim`) too, as a key rule there is (§4.2), and is dropped. An oracle's contract is a shape (§10.3), so `?` means optional there as in a definition.

### 4.4 Annotations

A shape's fields apply to everything that satisfies it, so what describes the shape itself — "what a recipe is called", the heading over a list of them — cannot be one of its fields: it would collide with each recipe's own `name`. It is written as an **annotation**, `@name: value`, beside the fields:

```treadle
#recipe: {
  @name:    { full: "Recipe" }
  @summary: "A dish, and how to make it"
  name:     #text
  serves:   #int & 1..12
}
```

An annotation's value is a claim, even in a definition (§3.2), so several fragments may each add or translate one, and they co-author it. Annotations are dropped when a shape meets a claim — a recipe is not called "Recipe" — and never exported: a host reads them by reflection (§12.3). An annotation is content for a reader, unlike a `///` comment, which documents the source for its author.

**Annotation names are open**: an annotation no definition declares is not refused. A definition may declare what one holds, as it declares an optional field, `@name?: #label` — in any fragment, since a declaration is shape, and no locale stamps it (§6.3) — and every fragment's `@name` for that definition, and for every definition that composes it, is checked against it: in `@name: { fulll: "Recipe" }`, `fulll` is ⊥ (`field-not-allowed`), and so is the `#dessert` below's. So is the `@name` of every claim that meets one of them, as a claim's field is checked against an optional field's declaration: with `#d: { @label?: #string }`, the `@label` of `#d & { @label: 5 }` is ⊥ (`type-mismatch`). In one literal, `@name?: #label` beside `@name: { … }` is one annotation's two entries, which meet as those of two literals do (§2.2): the value is checked against the declaration. `@name?:` in a claim is an error (`vocabulary-in-claim`), and binds as `@name:`, as `gift?:` binds as `gift:` (§4.3).

```treadle
#recipe:  { @name?: #label, name: #text }             // declares what @name holds
#dessert: #recipe & { @name: { fulll: "Dessert" } }   // fulll is ⊥ (field-not-allowed)
```

**Annotations translate.** They follow the facet rules (§6.3), so a name meant for translation is written in locale fragments: `locale/en.treadle` writes `#recipe: { @name: { full: "Recipe" } }`, `locale/es.treadle` writes `#recipe: { @name: { full: "Receta" } }`, and the two meet. The shape does not translate, and its annotations do. Text written in no locale is one value for every locale (§6.4), and a translation of it conflicts with it (`conflict`).

**An annotation describes what it is written on.** A reference to a definition brings the definition's shape into a meet, without the values of its own annotations: `#dessert: #recipe & { @name: { full: "Dessert" } }` names `#dessert` without contesting `#recipe`'s name, and a definition that says nothing about itself inherits no name. What describes each of the shape's *fields* is part of the shape, and comes with it; a derived definition that describes an inherited field differently conflicts, as two fragments that name one field differently do. A shape's field read through its path, `#n.inner`, brings what describes its value where that value is a struct or a sequence, so braces that describe it differently conflict; a scalar field's description stays with its container.

**To describe a field, meet its value with a literal that holds only annotations**, in braces or in brackets alike. Such a literal constrains nothing, so it meets any value; it describes what it is met into — the struct or sequence, when the field's value is one, and otherwise the field itself. So an edit that replaces the struct takes its description with it, while the description of a field that holds a scalar outlives an edit of its value (§9). Met with a disjunction of shapes, a literal that describes one of its fields describes it in the arms that declare it, and drops and extends no arm (§3.4):

```treadle
#recipe: {
  title?:  #label & { @name: { full: "Title" } }
  prep?:   ~duration & { @name: { full: "Preparation" } }
  diet?:   ("vegan" | "vegetarian") & { @name: { full: "Suitable for" } }
}
```

What describes a field is its role in its container — a recipe's `prep` reads "Preparation" — which is neither the name of its type nor anything a measure or an enumeration could carry. To translate it, each locale fragment writes the name, restating the field but not its type, which fixes no place for the field (§3.7): `locale/en.treadle` writes `#recipe: { prep?: { @name: { full: "Preparation" } } }`, and `locale/es.treadle` writes `#recipe: { prep?: { @name: { full: "Preparación" } } }`.

A literal holding only annotations, for a field that no fragment declares, is ⊥ (`unknown-name`), and a key rule that would admit the field declares none. So a field misspelt in a locale file is caught at load, and `s: { @name: { full: "S" } }` alone, with no fragment giving `s` a value, is ⊥, and so is `s: [ @name: { full: "S" } ]` alone; with `t: 5` in one fragment, `t: [ @name: { full: "T" } ]` in another describes `t`, which is `5`. A literal holding only annotations may only be a field's or a definition's value: anywhere else — a list item, an annotation's value, an arm of a disjunction, an argument — it has nothing to describe, and is ⊥ (`type-mismatch`), as in `[{ @name: "c" }]` and `@x: { @name: "c" }`.

A definition is described as a field is, whatever its value: `#colour: ("red" | "blue") & { @name: { full: "Colour" } }` names an enumeration. A definition of annotations alone, `#vegan: { @name: { full: "Vegan" } }`, is `_` carrying a name: a **mixin** that constrains nothing but the annotations it declares, written into a claim to say what the claim is (§4.5). So with `#d: { @label?: #string }` and `#r: { k: #int }`, the `@label` is ⊥ (`type-mismatch`) in `#d & { @label: 5, k: 1 }`, `#r & #d & { @label: 5, k: 1 }` and `5 & #d & { @label: 6 }`, as in `#d & { @label: 5 }`.

**A container may describe itself**, in claims as in shapes: `steps: [ @name: { full: "Steps" }, mix: 5, fry: 15 ]` names the sequence it opens, in every locale. To translate the name instead, its fields stay where they are and each locale fragment writes the name, in a literal that holds only it: `locale/en.treadle` writes `steps: [ @name: { full: "Steps" } ]`, and `locale/es.treadle` `steps: [ @name: { full: "Pasos" } ]`.

### 4.5 Provenance

A struct remembers the definitions named where it was written. `pancakes: #recipe & { … }` has the **provenance** `[#recipe]`. It is the link from a value to what describes its kind: a host reads what a recipe is called from `#recipe`'s `@name`, reached through the recipes that name it.

- **It is direct.** A value records the definitions its own expression names, and brings the provenance of a value it meets: with `base: #x & { … }`, `p: #recipe & base` has `[#recipe, #x]`. A definition it names brings only itself: `#dessert: #recipe & { … }` gives `#dessert` the provenance `[#recipe]`, and a dessert's provenance is `[#dessert]`. The chain is followed one step at a time.
- **The meet unites it**: the left side's definitions, then those of the right side the left lacks. Co-authoring fragments each contribute theirs; an edit keeps the original's and adds its own; a narrowed disjunction keeps the surviving arm's.
- **It is inert.** Provenance is kept through evaluation, as a struct's order is, and no rule of the language reads it: two values that differ only in provenance are the same value. It is not exported (§12.1): a host reads it from the loaded value, each definition by its path (§12.3), and so does a tool that writes a document back out as `#recipe & { … }`.
- **Only structs carry it.** A definition whose value is a scalar constraint or a disjunction records nothing, and neither do the primitive types; a struct arm of a disjunction carries what its own expression named. A mixin (§4.4) is recorded on the struct it meets: `tofu: #recipe & #vegan & { … }` has the provenance `[#recipe, #vegan]`, whichever fragment meets it in.

## 5. Numbers

A document must mean the same thing on every machine, so treadle's numbers are exact wherever they can be, and say so when they are not.

### 5.1 The number tower

There are three numeric types, and the first two are **exact**:

- **`#int`** — an integer of any size. Its size is bounded only by the `numberBits` budget (§11): a number too large to hold is an error (`budget-number-bits`), never a wrap and never a crash.
- **`#rational`** — a ratio of integers, kept in lowest terms, the sign on the numerator. Every `#int` is a `#rational` whose denominator is 1.
- **`#float`** — an IEEE 754 double, and **inexact**.

`#number`, meaning any of the three, is `#int | #rational | #float`, defined in the standard library (Appendix B). `#rational` is a primitive because reducing a ratio needs a greatest common divisor, which treadle, having no recursion and no unbounded iteration, cannot compute.

### 5.2 Notation

**The notation says whether a number is exact:**

```treadle
a: 29           // an exact #int
b: 250_000      // an exact #int
c: 1/3          // an exact #rational: the integer 1 divided by the integer 3
d: 0.5          // an inexact #float: the decimal point marks it
```

A fraction means "exactly this"; a decimal means "approximately this". `157/50` is the exact value that `3.14` approximates. There is no rational literal: `1/3` is a division, evaluated at load.

A number's **canonical form** is how it is written back out:

- an exact number as `n`, or as `n/d` in lowest terms, with its sign on the numerator (`-5/8`);
- a float in the shortest decimal digits that read back as the same double, always with a decimal point, and never in exponent form (`10000000000000000000000.0`, not `1e22`).

§2.5 gives the text interpolation writes, and §12.1 how numbers cross to the host.

**Open:** whether a float may be written in scientific notation, such as `6.02e23`. §2.5 refuses every exponent.

### 5.3 Arithmetic

- `+`, `-` and `*` on two exact numbers are exact.
- `/` on two exact numbers is exact: an `#int` when it divides evenly (`6/3` is `2`), otherwise a `#rational` (`10/4` is `5/2`).
- Any arithmetic with a float operand is a float, its exact operand first converted to the nearest double (below): `2 + 1/3` is `7/3`, and `2.0 + 1/3` is a float.
- `%` is the **truncated** remainder — it takes the sign of the left operand — on exact numbers and floats alike: `7 % 3` is `1`, `-7 % 3` is `-1` and `7/2 % 1` is `1/2`, so `x % 1` is the fractional part of `x`, with `x`'s sign.
- Division and remainder by zero are ⊥ (`out-of-range`), for floats as for exact numbers.
- Prefix `-` negates.

**A power** is written as mathematics writes it: `a^b`, or with the exponent in superscript directly after its base — `x²`, `10⁻³`, `(a + b)³` — where a superscript is a whole number, its digits after an optional `⁻`. Both bind as §2.6 gives: `2^3^2` is `512`, `-2^2` is `-4`, and `-x²` is `-(x²)`.

- An exact base to a whole exact exponent is exact: `2^10` is `1024`, `10⁻³` is `1/1000`, `(2/3)²` is `4/9`, and `0^0` is `1`. Zero to a negative power is ⊥ (`out-of-range`), and a result past the `numberBits` budget exhausts it (`budget-number-bits`), which stops the evaluation (§11); a power far past it is refused before it is built.
- Any other power is a float: exactly the double fdlibm 5.3's `__ieee754_pow` returns (§5.4). So `2^0.5` is `1.4142135623730951`, and `1.1^10` is one call of `pow`, not ten rounded products. A power with no real value — a negative base to a fractional exponent — is ⊥ (`out-of-range`).

**Floats are finite, and have one zero.**

- An exact number converts to the nearest double as IEEE 754 rounds, ties to even. One too large for any double converts to the infinity of its sign — as an operand, never as a value.
- A float result that is not finite — of an operator, a power or a primitive (§5.4) — is ⊥ (`out-of-range`), so no value is ever an infinity or a NaN: `10.0^200 * 10.0^200`, `10^400 + 1.0` and `math.ln(10^400)` are ⊥, while `10^400 > 1.0` is true and `1.0 / 10^400` is `0.0`.
- A float result of `-0.0` is `0.0`, so `-0.0` exports and interpolates as `0.0` does.

Numbers are **compared** across the tower: exactly when both are exact, and as doubles when either is a float, the exact one first converted to the nearest double. So `1 == 1.0`, `1/2 == 0.5` and `1/3 == 0.3333333333333333` are true, and `<`, `>`, `<=` and `>=` order numbers of any type.

The meet does not cross the tower: **two numbers meet only when both are exact or both are floats, and they are equal**. `1 & 1.0` is ⊥ (`conflict`), and so is `1/3 & 0.3333333333333333`, though the two compare equal.

> *Why:* a meet keeps one value, so `1 & 1.0` would keep either the exact `1` or the float, and which one would depend on the order of the operands.

**A range**, `lo..hi`, is the constraint that admits every value from `lo` to `hi`, both included: `2 & 1.5..2.5` is `2`, and `7 & 1..5` is ⊥ (`out-of-range`).

- Its bounds are numbers, of any type; quantities of one dimension (§6.2); or instants (§8.3). Any other bounds are ⊥: `"a".."z"` and `true..false` (`type-mismatch`), and `0s..1` (`unit-mismatch`, §6.2).
- A range may leave out either bound, never both: `lo..` admits every value from `lo` up, and `..hi` every value up to `hi`, of the kind its bound is. So `0..` is any number that is not negative, `-1 & 0..` is ⊥ (`out-of-range`), and `0.. & ..10` is `0..10`. `..` with no bound is an error (`syntax`).
- Two ranges meet as the range they share: `1..5 & 3..7` admits `3` to `5`.
- A range that admits nothing is ⊥ (`out-of-range`) — `5..3`, and `1..2 & 3..4` — though a comprehension iterates `5..3` as empty (§7.2). A range open at either end is not iterated: iterating one is ⊥ (`type-mismatch`, §7.2).
- A bound that waits for a run makes the range a formula, which meets a value as any range does, at the run, and refuses at load what the load knows it excludes (§10.4). With `$site: { n: #int }`, `3 & 0..$site.n` is `3` at a run that answers `5`, and ⊥ at one that answers `2`; so too is `c.n`, with `#p: { n: 0..$site.n }` and `c: #p & { n: 3 }`.

### 5.4 Built-in functions

These functions are **primitives**, as `#rational` is (§5.1): they cannot be written in treadle, since computing each takes iteration. Every implementation builds them into the standard library's `math` (§12.5), as it builds the sum and the fold (§7.5), and each answers from its argument alone, by an algorithm this specification fixes, so none is an oracle (§10.2).

**Logarithms and exponentials.**

- `math.ln(x)` — the natural logarithm;
- `math.log10(x)` — the logarithm in base ten;
- `math.exp(x)` — e raised to the power `x`.

Each takes a number, which it reads as an operator does (§3.4), and returns a float; an exact argument is first converted to the nearest double (§5.3). **Each returns exactly the double that fdlibm 5.3 returns** — `__ieee754_log`, `__ieee754_log10` and `__ieee754_exp`, the published algorithms Java's `StrictMath` is defined by — so the same argument gives the same result, to the last bit, on every implementation.

These are ⊥:

- `ln` and `log10` of an argument that is not positive once converted (`out-of-range`), as `1/10^400` is, which converts to `0.0`;
- any result that is not finite (`out-of-range`, §5.3): `math.exp(710)`, `math.ln(10^400)`;
- a quantity as an argument (`type-mismatch`): take its ratio to a unit first, as in `math.log10(p / 1mW)`.

> *Why:* a platform's own logarithm may differ from another's in the last bit, and a document must mean the same everywhere. So the algorithm is fixed, as the pattern matcher's is (§8.2).

**`math.exact(x)` gives a float as the exact number it is.** Every finite double is one, a ratio whose denominator is a power of two, so nothing is lost and every implementation gives the same answer: `math.exact(0.5)` is `1/2`, `math.exact(250.0)` is the `#int` `250`, and `math.exact(0.1)` is `3602879701896397/36028797018963968`, the double nearest a tenth, not `1/10`. So `math.exact(1.0) & 1` is `1`, and `math.floor(math.exact(x))` is an `#int`.

- An exact argument is itself, and a quantity keeps its unit: `math.exact(2.5W)` is `math.exact(2.5) * 1W`.
- Any other argument is ⊥ (`type-mismatch`), and a result past the `numberBits` budget exhausts it (`budget-number-bits`, §11).

> *Why:* arithmetic converts an exact number to a float wherever one meets the other, and without a way back, a count computed from a host's float could never be an `#int`. The conversion is a call, so the notation still says where a number became exact.

## 6. Axes: measures and facets

### 6.1 Axes and stamps

An **axis** is a named set of keys, and a value can be **stamped** with a key on an axis. `90s` is the number 90 stamped with the key `s` on the axis `~duration`; `{ en: "Title" }` is the text `"Title"` stamped with the key `en` on the axis `~locale`. What an axis does with several stamps decides its **kind**:

| kind | its keys | several stamps | a stamped value | example |
|---|---|---|---|---|
| **measure** | units, each with a size | **convert**: one quantity, many spellings | a number | `~duration: { ms: 1, s: 1000, min: 60s, h: 60min }` |
| **facet** | variants | **coexist**: many values, one read | any value | `~locale: #localeTag`, `~size: ["full", "abbrev", "icon"]` |

A number can be either: `gap` stamped on the `~size` facet, `{ full: 16, icon: 4 }`, varies by size and never converts.

The same stamp is written at three scales:

- a quantity stamps one number: `90s`;
- a struct of keys stamps one value per key: `{ en: "Title", es: "Título" }`;
- a fragment that selects a key stamps everything it says: `~locale: "es"`, or `locale/es.treadle` (§6.3).

**An axis entry**, `~name: value` at a fragment's root, is told apart by its value:

| its value | the entry |
|---|---|
| a string literal, uninterpolated | selects a key (§6.3) |
| a struct | declares a measure (§6.2) |
| a list of keys, or a pattern | declares a facet (§6.3) |
| anything else | is an error (`bad-axis`), and not a second declaration of its axis |

A selection is only ever a string literal, so `~locale: key`, `~locale: "e" + "s"`, `~locale: "${k}"` and `~locale: *"es" | "en"` are each `bad-axis`; and a disjunction declares nothing, so `~m: *{ u: 1 } | { v: 1 }` is `bad-axis` too.

**An axis's key as a value.** In a value position, `~name.key` is the key `key` of the axis `~name`, read from it as a field is read from a struct and quoted where it is no identifier: `~pressure.mmHg`, `~temperature.°F`, `~ratio."%"`, `~size.abbrev`. A measure's keys are its units and every unit of its dimension, a compound one included (§6.2), so `~speed.mph` and `~speed."km/h"` are both keys of `~speed`; a facet's keys are those it lists or its pattern matches (§6.3). A key is a datum: it meets only an equal key — a unit of the same spelling, or the same facet's same key — so `~pressure.kPa & ~pressure.Pa` is ⊥ (`conflict`); `==` and `!=` compare keys so; and a key interpolates and exports as its text, `"mmHg"` (§2.5, §12.1). `~name._` is any key of the axis, as `_` is every key in a key rule's test: a constraint that admits the axis's keys — for a measure, any key of its dimension — and refuses any other value (`type-mismatch`):

```treadle
#settings: { pressure?: ~pressure._, temperature?: ~temperature._ }
settings:  #settings & { pressure: ~pressure.kPa, temperature: ~temperature.°F }
asked:     { unit: ~pressure.mmHg }    // the key says its measure: a host reads it
wrong:     #settings & { temperature: ~pressure.kPa }   // ⊥ (type-mismatch)
```

A unit no measure declares is ⊥ (`unknown-unit`), a unit of another dimension is ⊥ (`unit-mismatch`), as in `~pressure.km`, and a key a facet lacks is ⊥ (`unknown-axis`), as an axis no fragment declares is.

An axis's name lives in its own namespace (§2.3), and an axis is declared once in a bundle: a second declaration, in the same fragment or another, is an error (`duplicate-name`), and its value is not evaluated, so `~tone: []` after `~tone: ["a"]` reports `duplicate-name` alone. An axis is never optional: `~locale?: …` is an error (`syntax`).

No axis is built into the language: the standard library declares nineteen measures, ten of them derived (§6.2), and the facets `~size` and `~locale` (Appendix B). The measures §6 shows by the library's names — `~length`, `~temperature` and the rest — are its own, or parts of them; a document declares axes and units of other names.

### 6.2 Measures and quantities

A **measure** is declared with a struct of its **units**, and each unit's value says how big it is:

```treadle
~length: {
  m:  1                          // the base: the unit whose size is 1
  km: 1000
  cm: 1/100
  in: 127/5000                   // 2.54 cm, exactly
  ft: 12in                       // a size may also be a quantity of the same measure
}
```

A quantity (§2.5) — `90s`, `2.5km`, `20°C` — is written in a unit of one of three kinds, and the unit's kind decides what the quantity is:

| a unit | declared as | a quantity in it is | for example |
|---|---|---|---|
| **linear**: neither offset nor logarithmic | a size, as above | an amount | `2.5km`, `90km/h` |
| **offset** | `{ step, zero }` | a point on a scale | `20°C` |
| **logarithmic** | `{ ref, decade }` | a level above a reference | `30dBm` |

**Units and their sizes.** A measure has at least one unit — `~x: {}` is an error (`bad-axis`) — and its struct holds only units, each a plain field `name: size`: an optional field, an edit, a key rule, a definition, a conditional requirement or any other entry there is an error (`bad-axis`), and so is any such entry among the parts of a unit written as a struct (below). An entry in error declares nothing, and the measure is still declared, with its other units: with `~m: { u: 1, v?: 2 }`, `3u` holds. The struct is judged so whatever writes it, a literal or a definition: with `#d: { u: 1, v?: 2 }`, `~m: #d` declares `u` and reports `v` (`bad-axis`). A unit's size is either:

- a positive number: its size in the measure's **base**, the unit of size 1 (the first, if several are; a measure may name none, and its base is then the size 1 that no unit names); or
- a positive quantity of the measure's dimension (below) that is neither a point nor a level: `ft: 12in` above, or, in a derived measure, `mph: 1mi/h`.

Any other size is an error (`bad-axis`), and so is a unit two measures both declare. A unit whose size is ⊥, or an error, is still declared: a quantity written in it is ⊥ with no error of its own, since the size's explains it (§12.2). So is a measure every entry of which, or every unit's size, is in error: it is not derived (below), and its dimension is its own, so with `~m: { u: -1 }`, `3s & ~m` is ⊥ (`unit-mismatch`), and a later `~m: { v: 1 }` declares `~m` a second time (`duplicate-name`, §6.1).

A size may name units declared anywhere, before it or after; units whose sizes depend on each other in a circle are ⊥ (`reference-cycle`). A size reads units and definitions, but nothing a claim binds or a host answers, even through a definition, since axes are read before claims (§3.6) and before the root is assembled: beside `k: 1000`, the size `k` in `~x: { u: 1, v: k }` is ⊥ (`unknown-name`), and so are `$site.n` in `v: $site.n`, with `$site` a constant, and a size that calls `math.max`, since the standard library's `math` is a claim (§3.2, §12.5). A size reads a definition as the axes see it, without the claims and the stamps; the bundle reads the same definition with both.

**A unit's name** is one a number can be followed by, as a single unit (§2.5): `1` followed by it reads as one quantity in that one unit. It is quoted as a key when it is not an identifier (`"%": 1/100`), and any other key — `"a b"`, `"m/s"`, `a·b`, `_u`, `e6`, or `"%3"`, which reads as a remainder — is an error (`bad-axis`).

A bare number is **dimensionless**: `5` meets no quantity, adds to none and compares with none (`unit-mismatch`).

**A quantity's number follows the number tower** (§5): `90s` is exact, `1.5min` is a float. Converting a quantity from one unit to another multiplies it by the ratio of their sizes, and the result, like a value in the base (below), is exact when the number and every size it uses are exact, and a float otherwise: `1rad + 0°` is `1.0rad`.

**A conversion is computed exactly**: a float is taken at its exact binary value, and a float result is rounded once, to the nearest double, at the end. So no conversion depends on the order an implementation multiplies sizes in.

**Compound units.** A **compound unit** is a product and a quotient of units, each with a power: `12m²`, `90km/h`, `9.81m/s²`, `5N·m` (§2.5). It is written from declared units, and is not itself declared.

Every quantity, in a compound unit or a single one, has a **dimension** and a **value in the base**:

- Its dimension is the measures its units belong to, each to a power: `s` is duration, `km/h` is length per duration, `m²` is length squared, `s⁻¹` is per duration, and `N` is mass times length per duration squared, so `1N == 1kg·m/s²`.
- Its value in the base is its number times each unit's size in its measure's base, to the unit's power, and so lies in the bases of measures that are not derived: `90s` is `90_000`, in milliseconds; `90km/h` is `1/40`, in metres per millisecond; and `1W` is `1/1_000_000`, in g·m²/ms³.

In both, a unit of a derived measure (below) counts as the quantity that defines it. A point's and a level's value in the base are given with offset and logarithmic units, below.

A **derived measure** gives a dimension a name, and units of its own, each defined by a quantity of that dimension:

```treadle
~speed:  { mph: 1mi/h, kn: 1nmi/h }
~volume: { ml: 1cm³, l: 1000ml }
```

A measure is derived when none of its units is sized by a number. In one that is not, a unit sized by a quantity of another measure is an error (`bad-axis`): `~x: { a: 1, b: 1m }`. A derived measure's units must all have one dimension, or that is an error too (`bad-axis`). It adds a name and units, not a new dimension: `1l & 1000cm³` holds, and `90km/h` is a speed whether or not it is written in a unit of `~speed`.

**Operations on quantities.** Quantities combine by these rules; points and levels combine by rules of their own (below), which replace these wherever the two differ:

- `+`, `-` and `%`, comparison and the meet need quantities of one dimension; quantities of different dimensions are ⊥ (`unit-mismatch`).
- `+`, `-` and `%` convert the right operand into the left's unit: `30min + 1h` is exactly `90min`, and `1h + 30min` exactly `3/2h`.
- A quantity times or divided by a number keeps its unit: `90s * 2` is `180s`.
- `*` and `/` multiply and divide units, and their dimensions: `90km/h * 2h` is `180km`, the hours cancelling; `3m * 4m` is `12m²`; `1 / 1s` is `1s⁻¹`. Where a product or a quotient holds two units of one measure, the right one is converted to the left one's: `2km * 500m` is `1km²`. When the dimensions cancel, the result is a plain number: `90km / 30km` is `3`, `1h / 30min` is `2`, and `1l / 1cm³` is `1000`.
- A quantity to a whole power — an integer, or a float with no fraction — raises its unit to it too: `(3m)²` is `9m²`, `(2km/h)^2` is `4km²/h²`, `(1s)⁻¹` is `1s⁻¹`, and `(3m)^2.0` is `9.0m²`. A power of zero is a plain number, `1`, or `1.0` when the quantity or the exponent is a float. Any other power of a quantity, and a quantity as an exponent, is ⊥ (`type-mismatch`), and a unit's power past the `numberBits` budget exhausts it (`budget-number-bits`, §11).
- A range may run between two quantities of one dimension: `0s..1h` admits any duration up to an hour, `0s..` any duration that is not negative, and `2h & 0s..1h` and `-5min & 0s..` are ⊥ (`out-of-range`). Where a range is written or met, a quantity against a bare number, or against a quantity of another dimension, is ⊥ (`unit-mismatch`): `0s..1`, `0s..1m`, `5s & 0..1`, `1 & 0s..1h` and `1..5 & 0s..1h` all are.

**Comparison** — `==`, `!=`, `<`, `>`, `<=`, `>=`, and a range's bounds — compares the two values in the base as numbers are compared (§5.3): exactly when both are exact, and otherwise as doubles, each value rounded once. So the order of the operands never matters: `1km/h < 1m/s` and `1m/s > 1km/h` are both true.

**The meet** of two quantities holds when their numbers are both exact or both floats, and their values in the base are exactly equal, with no rounding. It keeps the left one's unit (§3.3). So two quantities that compare equal may still not meet:

| `a` | `b` | `a == b` | `a & b` |
|---|---|---|---|
| `90s` | `90_000ms` | true | `90s` |
| `1.5min` | `90.0s` | true | `1.5min` |
| `0.3km` | `300.0m` | true | ⊥ (`conflict`) |
| `2.5W` | `2500mW` | true | ⊥ (`conflict`) |
| `2.5W` | `2500.0mW` | true | `2.5W` |
| `0.0013W` | `1.3mW` | false | ⊥ (`conflict`) |

The double nearest 0.3 is not three tenths, so `0.3km` is not exactly 300 m, though its value in the base rounds to the same double as `300.0m`'s. `2.5W` and `2500mW` are a float and an exact number, which never meet: write `2500.0mW`. And `0.0013W` and `1.3mW` are unequal both ways: the double nearest 0.0013 is not a thousandth of the double nearest 1.3, and in g·m²/ms³ their values in the base round to neighbouring doubles.

**Offset units.** Some scales count from a zero of their own. An **offset unit** is declared as `{ step, zero }`, two numbers in the measure's base: `step`, the size of one step, which is positive, and `zero`, where the scale's zero lies:

```treadle
~temperature: {
  K:  1                                    // kelvin counts from absolute zero
  °C: { step: 1,   zero: 27315/100 }       // steps of 1 K, from 273.15 K
  °F: { step: 5/9, zero: 45967/180 }       // steps of 5/9 K, from 255.37… K
}
```

These are errors (`bad-axis`):

- an offset unit whose `step` or `zero` is not a number, or whose `step` is not positive, reported once for the unit;
- a measure that has an offset unit but no base unit, of size 1 (so such a measure is never derived);
- a unit written as a struct that is neither `{ step, zero }` nor `{ ref, decade }` (below), each part a plain field, reported once for the unit and alone: `{ step?: 2, zero: 0 }` and `{ ref = 1W, decade: 10dB }` are each that one error.

A quantity in an offset unit is a **point** on the scale, as an instant is a point in time (§8.3); a quantity in a linear unit of the measure is an **amount**. A point's value in the base is `zero + number × step`:

| operation | result |
|---|---|
| a point plus or minus an amount, or an amount plus a point | a point, in the point's unit: `70°F - 5K` is `61°F`, and `5K + 20°C` is `25°C` |
| a point minus a point | an amount, in the base unit: `25°C - 20°C` is `5K` |
| a point negated | the point whose number is negated, so `-40°C` reads as written |
| two points added; an amount minus a point; a point multiplied, divided, on either side of `%`, raised to a power or used in a compound unit | ⊥ (`unit-mismatch`) |
| comparison and the meet | by place on the scale: `100°C & 212°F` holds, and an amount, in any unit, counts from the base's zero, so `20°C < 300K` |

> *Why:* 20 °C and 20 °C are not 40 °C of anything. A temperature on these scales is a place, and its rules have the shape of the instants' (§8.3): the difference of two is an amount, an amount moves one, and two do not add. An instant is no quantity, so its refusals are `type-mismatch`, and a point's `unit-mismatch`.

**Logarithmic units.** A **level** says how many tenfolds a quantity lies above a reference, on a logarithmic scale — a power in decibel-milliwatts, a voltage in decibel-volts. A logarithmic unit is declared as `{ ref, decade }`: the quantity its levels count from, and what one **decade**, one tenfold, counts for:

```treadle
~gain:    { dB: 1 }
~power:   { W: 1J/s, mW: 1W / 1000
            dBm: { ref: 1mW, decade: 10dB }, dBW: { ref: 1W, decade: 10dB } }
~voltage: { V: 1W/A, dBV: { ref: 1V, decade: 20dB } }
```

A level's number counts in its decade's unit: `30dBm` is 30 dB above 1 mW, which at 10 dB a decade is three tenfolds, so 1 W. A power's decade is 10 dB and an amplitude's 20 dB, since power goes as the square of amplitude.

A logarithmic unit may be declared in any measure, a derived one included. Its `ref` must be a positive quantity of the measure, and its `decade` a positive quantity of another dimension, each in a linear unit; anything else is an error (`bad-axis`).

Like a point, a level is a place on its scale, not an amount. A quantity of the decade's dimension — a **gain** — is what moves one:

| operation | result |
|---|---|
| a level plus or minus a gain, or a gain plus a level | a level, in the level's unit: `30dBm + 3dB` is `33dBm` |
| a level minus a level | a gain, in the left level's decade's unit: `30dBm - 27dBm` is `3dB`, and `30dBm - 0dBW` is `0dB` |
| a level negated | the level whose number is negated, so `-10dBm` reads as written |
| two levels added; a gain minus a level; a level and a quantity of its own dimension added or subtracted, in either order; a level multiplied, divided, on either side of `%`, raised to a power or used in a compound unit | ⊥ (`unit-mismatch`) |
| comparison and the meet | by value (below): `30dBm & 1W` and `0dBW & 30dBm` hold, and `30dBm > 0W` and `0W < 30dBm` are both true |

A gain is an ordinary quantity: `3dB * 2` is `6dB`. Power and voltage share one: 20 dB is a hundredfold in power and a tenfold in voltage, the same change.

**Converting.** A level `L` in the unit `{ ref: r, decade: d }` lies `e = L / n` decades above `r`, where `n` is the decade's number (`33dBm` is `33/10` decades above 1 mW). So:

- its value in the base is `r × 10^e`, with `r` in the base, and by that value a level is compared, and met, with a quantity that is not a level;
- in another logarithmic unit of the measure, `{ ref: r₂, decade: d₂ }`, it is `n₂ × (e + log₁₀(r / r₂))`, where `n₂` is `d₂`'s number; and two levels are compared, and met, by the decades between them, `e₁ − e₂ + log₁₀(r₁ / r₂)`, against zero.

`10^e` is exact when `e` is a whole number, and `log₁₀ R` when `R` is a whole power of ten, such as `1000` or `1/100`, each a float if its argument is one; otherwise they are the float power of §5.3 and `math.log10`, each argument rounded once, to a double. Every other step is exact, as in any conversion, and the result is rounded once, at the end. So `30dBm & 1W` and `30.0dBm & 1.0W` hold, `0dBW` is exactly `30dBm`, and `33dBm`'s value in the base is the same double everywhere (§5.4).

**A measure as a type.** In a value position, `~name` is the measure as a type: it admits any quantity of the measure's dimension, in any unit, keeping its spelling, and any other value — a bare number, a string, a quantity of another dimension — is ⊥ against it (`unit-mismatch`). `~speed` admits `25mph` and `90km/h` alike; `~temperature` admits points and amounts. There, a name that no fragment declares as an axis is ⊥ (`unknown-axis`), and a facet is no type (§6.3).

```treadle
#server: { timeout: ~duration }
server:  #server & { timeout: 90s }    // 90s, which compares equal to 1.5min and 90_000ms
```

**A unit's text** — in interpolation (§2.5) and export (§12.1) — is its spelling, its units in the order they arose:

- the units with positive powers, joined by `·`;
- then, if any have negative powers, `/` and those units, joined by `·`, each with its power's magnitude;
- or, with no positive power, the units joined by `·` with their negative superscripts.

A power other than 1 is written in superscript. So: `km/h`, `m²`, `kg·m/s²`, `kg/m·s²`, `s⁻¹`, `m⁻¹·s⁻¹`, `°C`, `μs`. A quantity's text is for people, not for reading back: `"${1h + 30min}"` is `"3/2h"`, which treadle would read as `3 / 2h`.

**Open:** a document converts a quantity to a unit of its choosing only by arithmetic — `speed / 1mph * 1mph`, `0°F + (t - 0°F)`, `0dBW + (x - 0dBW)` — and a level to a linear unit not at all; a form for it is undecided. A host converts through reflection, which gives it every unit's size (§12.3).

### 6.3 Facets

A **facet** is declared with its keys — a list of strings, at least one and none twice, or a pattern every key must match:

```treadle
~size:   ["full", "abbrev", "icon"]
~locale: #localeTag            // canonical BCP 47 tags: en, en-US, zh-Hant-TW, es-419
~env:    ["dev", "stage", "prod"]
```

The keys are string literals, uninterpolated, as a selection is (§6.1): any other list — `[]`, `["a", "a"]`, `["a", 1]`, `[k]` — is an error (`bad-axis`). The facet is still declared, with the keys that are valid, and a fragment that selects one of them reports nothing further; nor does a quantity in a unit whose size is an error (§6.2). A facet's keys, and the key a selection or a directory names, are read as every key is (§2.1): in NFC, with the micro sign read as `μ`. So `~t: ["µx"]` lists the key `{ µx: 1 }` writes, a key selected in one encoding selects the key listed in another, and a key listed once in each is listed twice.

**Selecting a key.** A fragment speaks for one key of a facet by **selecting** it: at its root, as `~locale: "es"` (the value a string literal), or by its place in the directory form, `locale/es` (§2.7). A fragment may select one key of each of several facets. These are errors:

- two selections of one facet in a fragment, even of the same key, and a selection its directory disagrees with, though not one it agrees with (`conflicting-stamp`); where its directory disagrees, its selection stamps it;
- selecting a key the facet does not have, a key of a measure (`~duration: "s"`), or an axis no fragment declares (`unknown-axis`).

A bare stem selects nothing: `es.treadle` is the fragment `es`, and stamps nothing. Nor does a directory that names no facet: `notes/es.treadle` is the fragment `notes/es`, and nothing more.

> *Why:* guessing a key from a file's name would make `doc.treadle`, three lowercase letters like a language tag, a document in a language called `doc`.

**Everything a selecting fragment says is stamped with its keys.** The rule is structural and needs no schema: structs and sequences are structure, and the stamp passes through them to their fields; every other value is a **leaf**, and becomes `{ key: value }` for each selected facet, outermost first (§6.4).

```treadle
// locale/es.treadle
title:    "Tortitas"                  // becomes title: { es: "Tortitas" }
decimals: 2                           // becomes decimals: { es: 2 } — any value, not only text
```

In particular:

- A meet whose every operand is a struct or sequence written in place, or a `#reference`, is structure too: `s: #step & { label: { full: "Plancha" } }` stamps `s.label.full`, exactly as the bare struct would, and the reference is never stamped: a definition does not translate, and what it gives a claim is every key's. A meet with any other operand — a reference to a field's value included — is a leaf, stamped whole.
- A function is a leaf: `eggs(n): "${n} huevos"` becomes `eggs: { es(n): "${n} huevos" }`, and closes over the container it is written in (§7.1). So each key writes its own, and whatever calls it — the host, or the fragment's own text — reads it at its key: `eggs.es(2)`. A function every key shares belongs in a fragment that selects nothing.
- A definition's shape is never stamped — shapes do not translate — but the values of its annotations are content, and are stamped like any other (§4.4). An annotation's declaration, `@name?: #label`, is shape, and is not stamped: it says what every locale's value holds, so text that translates is declared `#text` or `#label`.
- An edit is stamped at its own key: `greeting = "buenas"` in `locale/es.treadle` becomes `greeting: { es = "buenas" }`, so it replaces the Spanish greeting and every other language's survives. So is a function an edit declares (§9): `eggs(n) = …` becomes `eggs: { es(n) = … }`.

> *Why:* a function written in one language's fragment says something in that language, as its strings do. Left unstamped, it would be every language's, and two languages could not each write one (`conflict`, §7.1).

**A facet does not type a field**: a field whose value varies is typed with a map from keys to values. An axis written as a key rule's test, `(~tone): T`, passes exactly the axis's keys (§6.1) — a facet's, the strings it lists or the names its pattern matches, and a measure's, the names that spell a unit of its dimension — so a map is checked against the axis itself (§4.2):

```treadle
~tone:     ["formal", "casual"]
#greeting: { (~tone): #string }
hello:     #greeting & { formal: "Good day", casul: "Hi" }   // casul is ⊥ (field-not-allowed): ~tone has no such key
#swap:     { (~length): ~length._, (~mass): ~mass._ }
swap:      #swap & { km: ~length.mi, kg: ~mass.lb, mm: ~mass.oz }  // mm is ⊥ (type-mismatch): an ounce is no length
```

Anywhere else a facet is no type and no value, and only a read of its keys, `~tone.formal` or `~tone._`, is one (§6.1): `x: ~tone` is ⊥ (`type-mismatch`), and so is a facet in any other expression, `(~tone | ~size)`; an axis no fragment declares is ⊥ there (`unknown-axis`). The standard library's `#text` is such a map, keyed by `#localeTag`, the pattern `~locale` is declared with, and `#label` holds one at each size, its icon text or a picture, an `#image` (Appendix B):

```treadle
#text:  #string | { (#localeTag): #string }
#label: { full?: #text, abbrev?: #text, icon?: #text | #image }
```

A whole number that may vary by locale is typed in the same form, `#int | { (#localeTag): #int }`.

**Open:** one form for every such type — "a map from locale to numbers", `#faceted<#number>`.

### 6.4 Nesting and reading

When a fragment selects keys of several facets, its leaves are stamped outermost first **in the order the facets are declared**. The standard library declares `~size` before `~locale`, so a label reads `label.full.en`.

**Reading a faceted value is the host's to ask for.** Which language, which size: that is a fact about the reader, and the host supplies it when it reads the value. A value that no key of a facet stamps applies to every key of that facet: `label.icon`, written once in no language, serves every locale as it is. Treadle owns what the data means; the host owns who is asking. So a label's size is the host's to choose, and a host that draws no pictures reads a label whose icon is an `#image` at another of its sizes.

An implementation must provide the **lookup** of RFC 4647 §3.4, and read a `~locale`-stamped value by it, so that every host reads one document alike. The lookup tries the reader's tag, then that tag with its last subtag removed, repeatedly — a single-character subtag that a removal leaves last goes with it — each matched without regard to case. A reader of `en-GB` gets `en-GB`, else `en`. A host may also name a last-resort tag, tried the same way once the reader's chain finds nothing; a `~locale`-stamped value with no key in either chain gives that reader nothing.

**Open:** a key that has no value — "this label has no abbreviation" — and a key whose value no one has written yet — "no one has translated this into Welsh" — look the same: an absent field. An explicit empty value, a facet that declares which keys a value must have, or an oracle are the candidates.

## 7. Computation

Treadle computes with expressions, functions and comprehensions, and every computation finishes (§11).

### 7.1 Functions

A **function** is declared as a field whose key lists its parameters, as mathematics writes f(x) to define a function and f(2) to apply it: `f(a, b):` in key position binds `a` and `b` for the value, and the same text in a value is a call. It is the one key that binds names, and `f(a, b) = body` is its edit (§9). Its name and its parameters are identifiers: `"f g"(x): x + 1` is an error (`syntax`).

```treadle
celsius(f): (f - 32) * 5/9
boiling:    celsius(212)              // 100
```

A function closes over the container it is declared in, as the bundle has it (§3.5). One declared in a definition closes over each container the definition is met into:

```treadle
#recipe:  { serves: #int, batches(guests): guests / serves }
pancakes: #recipe & { serves: 4 }
needed:   pancakes.batches(10)        // 5/2, from pancakes.serves
```

A call that passes another number of arguments than the function takes is ⊥ (`arity`), and its arguments are not read; otherwise they are read in order before the call, until one is ⊥, which makes the call ⊥, so `f(nope, gone)` with `f(a, b): a + b` reports `nope` alone. Every call is judged in this order, a host's function a contract declares included (§10.3). A call of a value that is not a function is ⊥ (`type-mismatch`). A parameter named twice, `f(x, x)`, is an error (`duplicate-name`), though `_` may be named more than once (§2.3); the error leaves the function declared, and its body reads the later parameter of that name.

**No function may reach itself**, even by a call that would end:

- **By name, at load.** A function that calls itself by its declared name, directly or through the functions it calls by theirs, is an error (`recursion`), whether or not it is ever called, reported once for each cycle, at its function declared first in load order. The error leaves the function declared, and a call of it is ⊥, with no error of the call's own.
- **By any other route, at the call.** A call that re-enters a function already being called — through an argument, as `w(w)` with `w(f): f(f)`, a field that holds a function, or a path such as `s.g` — is ⊥ (`recursion`).

```treadle
fact(n): n == 0 ? 1 : n * fact(n - 1)   // recursion, though nothing calls fact
```

> *Why:* totality forbids recursion, not functions.

**Functions are values, but not data.** A function may be passed as an argument. Its type is `#function`, which every function meets and no other value does, so a shape names it where it admits a function: with `#tools: { _: #function }`, `#tools & { twice(x): x * 2 }` holds `twice`, and in `#tools & { n: 1 }`, `n` is ⊥ (`type-mismatch`). Every other constraint judges a function as it judges any value of another kind: `f & #int` is ⊥ (`type-mismatch`). Otherwise a function meets only `_` and itself — the same declaration closing over the same container, however it is reached, or the same function of the host's, however often the host hands it in — and anything else is ⊥ (`conflict`), even another function written alike, or one declaration read from two containers, as `a.batches & b.batches` is with two recipes `a` and `b` of the `#recipe` above. A function a contract declares is the shape of the host's answers, and composes as the rest of the contract does (§10.3). A function does not appear in the export (§12.1).

### 7.2 Comprehensions and `each`

A **comprehension** generates entries. It is written where fields are written, and its body is a **template**: once for each element the comprehension iterates, the template's fields are added to the enclosing container, in order, at the comprehension's own position.

```treadle
batches: { for n in 1..3 { ("x${n}"): n * 4 } }      // { x1: 4, x2: 8, x3: 12 }
```

A template holds fields, functions, comprehensions and conditional entries (§7.3), but one written in `[ ]` holds no function, as a sequence does not (§2.4): `[for k in ["x"] { f(y): y * 2, (k): 1 }]` is an error (`syntax`), as `[x: 1, f(y): y * 2]` is. Anything else in a template — a definition, an annotation, a key rule, a conditional requirement — is an error (`syntax`), and a computed key there that would make a key rule — a pattern, or an axis — is ⊥ (`type-mismatch`).

**What it iterates.** `for v in xs` binds each element's value, and `for k, v in xs` its key too:

| `xs` | `v` | `k` |
|---|---|---|
| a struct or a sequence | each field's value | the field's name |
| a list | each item | its position, from 0 |
| a range of integers, `lo..hi` (§5.3) | each integer from `lo` to `hi`, both included | its position, from 0 |

A definition is iterated as the data it gives (§12.1): with `#sizes: { small: 8, large: 12 }`, `[each k, v in #sizes: k]` is `["small", "large"]`. A struct's definitions, and a struct's or a sequence's annotations and key rules, are not iterated, and neither is an entry a shape declares and nothing fills, which is no entry of the value (§3.7), nor a field a closed shape refuses, which is ⊥ (§4.2): each is skipped, with no error of its own. So with `#s: { a: #int, b?: #string }`, `[each k, v in #s & { a: 1 }: k]` is `["a"]`, and with `#info: { name: #string }`, `{ for k, v in #info & { name: "Ada", nmae: "Ada" } { (k): v } }` reports `nmae` (`field-not-allowed`), since a claim that no field holds is judged where it is read (§3.5), and is `{ name: "Ada" }`. `5..3` is empty and generates nothing, though as a constraint it is ⊥ (§5.3). Anything else iterated is ⊥ (`type-mismatch`), and so are a range open at either end, a range whose bounds are not exact integers, and a formula, which load cannot iterate — a range with a formula for a bound, `1..$site.n`, included (§10.4). A variable named `_` binds nothing (§2.3), and any other named twice is an error (`duplicate-name`).

**Order and repeated keys.** A comprehension generates in the order it iterates, a struct's being its field order (§3.7): with §3.7's `#p`, `#p & { z: 3, b: 2, a: 1 }` iterates `a`, `b`, `z`. A key generated twice, or one that the literal holding the comprehension also writes, names one field, and its values meet (§2.2): `{ for v in [1, 2] { k: v } }` conflicts at `k`, and `{ for v in [1, 2] { k: 1 } }` is `{ k: 1 }`. A generated field is otherwise a field like any other, which another fragment may meet or edit (§9).

A **guard**, `for x in xs if condition { … }`, generates only the elements for which the condition holds. The condition is a `#bool` known at load (§7.3), and may read anything known at load, including other elements. The source and the guard are read where the comprehension is written, as everything that decides a definition's fields is (§3.5).

Written in `[ ]`, a comprehension generates a sequence's entries:

```treadle
steps:  [ mix: 5, rest: 10, fry: 15 ]
scaled: [ for k, v in steps { (k): v * 2 } ]          // [ mix: 10, rest: 20, fry: 30 ]
long:   [ for k, v in steps if v > 5 { (k): v } ]     // [ rest: 10, fry: 15 ]
```

**`each` gives a list its items**, as a comprehension gives a container its fields. Written among a list's items, `each x in xs: item` iterates what a comprehension iterates and binds its variables as a comprehension does, and gives the list one item, the expression after its `:`, for each element, in order, where it is written. A guard, `each x in xs if condition: item`, gives one only for the elements for which the condition holds:

```treadle
squares: [each n in 1..5: n²]                     // [1, 4, 9, 16, 25]
names:   [each k, v in steps if v > 5: k]         // ["rest", "fry"]
framed:  [0, each n in 1..3: n * 10, 99]          // [0, 10, 20, 30, 99]
```

**Its items name nothing**, so they decide no field the load must know (§10.4), and so its source, its guard and its item may each read an oracle answered only at a run, as a comprehension's may not: the list is then a formula, evaluated at the run. With `$site: { n: #int }`, `[each n in 1..$site.n: n²]` waits for the run. A guard is otherwise held to what a comprehension's is: a `#bool`, or ⊥ (`type-mismatch`). `each` anywhere but among a list's items is an error (`syntax`).

### 7.3 Conditional entries

`if condition { … }` is an entry whose body is a template, as a comprehension's is, holding what a comprehension's holds, in `[ ]` too (§7.2): its fields exist when the condition holds, and not otherwise. In a claim they are present; in a shape they are the shape's fields when it holds, required unless marked `?` (§4.3).

```treadle
secure: true
server: {
  port: 443
  if secure { tls: { cert: "server.pem" } }
}                                     // server is { port: 443, tls: { cert: "server.pem" } }
```

**A condition must be a `#bool` known at load** — an `if`'s, and a comprehension's guard's — because it decides which fields exist, and a value's fields are settled at load. Anything else, a formula included, is ⊥ (`type-mismatch`).

**The condition is read where the entry is written**, as everything that decides a definition's fields is (§3.5). In a definition it reads what the definition sees, not the fields of each claim that meets it: `#order: { gift?: #bool, if gift { … } }` reads the definition's own `gift`, a `#bool` no claim has chosen, and is ⊥ (`type-mismatch`). A requirement that depends on a claim's own field is a conditional requirement (§4.3).

**Presence, nullity and truth** are three questions, and treadle keeps them apart. It has no truthiness: a condition is a `#bool` or it is ⊥.

| question | written | asks |
|---|---|---|
| **presence** | `?name: { … }` (§4.3) | is the field there? |
| **nullity** | `x == null` | is the value `null`? |
| **truth** | `if x`, `c ? a : b` | is the `#bool` true? |

A field that is absent is not in its container; `null` is a value a present field holds; `false` is a boolean. They agree only when a field is present and `true`:

| `gift` is | `if gift { … }` | `?gift: { … }` |
|---|---|---|
| `true` | applies | applies |
| `false` | — | applies |
| `null` | ⊥ (`type-mismatch`): not a `#bool` | applies |
| absent | ⊥ (`unknown-name`), unless an enclosing container has one | — |

### 7.4 Operators

**Logic.** `&&`, `||` and `!` take booleans; anything else is ⊥ (`type-mismatch`). `&&` and `||` evaluate their right operand only when the left does not decide, so `x != null && x.y > 1` is `false` when `x` is `null`.

**The ternary**, `c ? a : b`, requires `c` to be a `#bool` (`type-mismatch`), and evaluates only the arm it chooses: `x == null ? 0 : x.y` is `0` when `x` is `null`. Unlike `if`, it chooses a value, not which fields exist, so it may wait for a run (§10.4).

**Equality**, `==` and `!=`, compares two values of one kind: numbers, by value (§5.3); quantities of one dimension, by value (§6.2); strings, booleans, instants and colours; and an axis's keys (§6.1). Any value may also be compared with `null`, which is how a field's nullity is tested. But a constraint, and a disjunction with no default, have no value to compare, even with `null` (§3.4, §3.5): in a claim, `#int == null` and `(1 | 2) == null` are ⊥ (`type-mismatch`). A quantity against a number, or against a quantity of another dimension, is ⊥ (`unit-mismatch`, §6.2); any other pair — values of different kinds, containers, patterns, types or functions — is ⊥ (`type-mismatch`).

**Order**, `<`, `>`, `<=` and `>=`, compares numbers, quantities of one dimension, instants, and strings. Strings are ordered by UTF-16 code unit, which is the one order the language has: what `<` answers, and what orders a bundle's fragments (§2.7). It is a total order, and every implementation computes it alike. It differs from code point order in one place: a character past the BMP sorts where the surrogates do, below `U+E000` rather than above `U+FFFF`. A quantity against a number, or against a quantity of another dimension, is ⊥ (`unit-mismatch`); anything else is ⊥ (`type-mismatch`).

> *Why:* no order over every script is anyone's idea of alphabetical. Code-unit order is total, needs no collation table, and is the order UTF-16 platforms compare strings in natively.

**Arithmetic and strings.** `+`, `-`, `*`, `/`, `%`, `^` and a prefix `-` take numbers (§5.3) and quantities (§6.2). `+` and the binary `-` also take instants, by §8.3's rules, and `+` joins two strings. Any other operand — a boolean, `null`, a container, a string with anything but a string, an instant negated or multiplied — is ⊥ (`type-mismatch`). The operands' kinds are judged first, so `3°C / false` is this error, and §6.2's rules for points and levels judge numbers and quantities alone. Interpolation (§2.5) writes any value that has text into a string.

**A container is refused by its kind.** Where an operator, a condition (§7.3), an interpolation, or a shape or constraint it meets (§3.3) refuses a container, it neither reads nor decides the container's fields — its `if` and `for` entries are not read — and the refusal is its one error. Two claims of different kinds conflict, and what reading each term finds is said beside the conflict, as what is wrong in its operand (§12.2): `x: 1 & { a: nosuch }` reports the conflict and `nosuch`. So comparing a container that is deciding its own fields (§3.5) is `type-mismatch` alone, and with `$site: { n: #int }`, `{ if $site.n > 1 { k: 1 } } < 2.5` is ⊥ (`type-mismatch`) at load, and nothing more.

**Reading into a value.** `a.b` reads the field `b` of a struct or sequence, `a."b c"` one whose name is no identifier, quoted as a key is (§2.3), and `a["b c"]` one by its key. A field the value does not have is ⊥ (`unknown-name`), and so is `.b`, quoted or not, on a value that has no fields. `a[i]` reads a list's item at position `i`, counting from 0, where `i` is an integer or a float with no fraction. A position before 0 or past the end is ⊥ (`out-of-range`); any other index — a fraction, a key into a list, a position into a struct or sequence, an index into a value that is no container — is ⊥ (`type-mismatch`). A read evaluates only the field or item it selects (§10.4).

**What there is not.** Treadle has no string functions, and no list functions but a sum and a fold (§7.5): nothing gives a list's length, sorts it or slices it — though `math.sum([each x in xs: 1])` counts it — and a string can only be joined (`+`), interpolated, compared and matched against a pattern (§8.2). The functions the language provides beyond its operators are the standard library's, in `math` (§5.4, §7.5, §12.5), such as `math.max(a, b)` and `math.floor(x)`.

**Open:** functions on strings and lists — a list's length, order or slice, and a string's length, case or split — and whether they are operators or functions of the standard library.

### 7.5 Sums and folds

Two functions of the standard library's `math` read their first argument as a comprehension iterates it (§7.2) — a list's items, a struct's or a sequence's values, a range's integers — one element at a time, in order. They are built in, as the primitives of §5.4 are, since no function a document writes can read a list of any length: it would have to call itself (§7.1).

- **`math.sum(xs)`** adds the elements, left to right, starting from the first: `math.sum(1..4)` is `10`, and `math.sum([5min, 30s])` is `11/2min`, so a sum of quantities needs no zero of their unit. A sum of nothing is `0`. Each addition is `+`'s (§7.4): `math.sum(["a", "b"])` is `"ab"`, and `math.sum([5min, 3])` is ⊥ (`unit-mismatch`).
- **`math.fold(xs, start, step)`** carries a value through the elements: `step(start, x₁)`, then `step` of that and `x₂`, and so on to the last, whose value it gives — `start`, where there are no elements. `step` is a function of two parameters, called as any function is (§7.1): ⊥ where it takes another number of arguments (`arity`), or re-enters itself through the fold (`recursion`).

```treadle
squares:        math.sum([each n in 1..10: n²])            // 385
then(text, n):  "${text}${n}"
counted:        math.fold(1..5, ">", then)                  // ">12345"
```

A sum or a fold whose arguments read an oracle answered only at a run is a formula, as any call is (§10.4), and so is one whose step does. A range longer than the steps that remain is refused before it starts, as a comprehension's is, and each element costs a step (§11).

## 8. Tagged literals

### 8.1 Tags, payloads and parsers

A tagged literal, ``tag`payload` `` (§2.5), is a tag directly followed by a payload between backticks, and is read by the **parser** its tag names. The language has three tags, and each names a type as well as a literal: `` pattern`[a-z]+` `` is a `#pattern` (§8.2), `` instant`2026-03-01T09:30:00Z` `` an `#instant` (§8.3), and `` color`#f28c00` `` a `#color` (§8.4); a host may give a load more (below). Any other tag is ⊥ (`unknown-tag`), and a bare `` `…` `` with no tag is an error (`unexpected-character`). So `"…"` is always text, and `` `…` `` always a payload for a parser. A pattern is written only as a tagged literal: `x: /[a-z]+/` is an error (`syntax`).

**The payload is raw**: treadle applies no escapes to it, so `` pattern`\d+` `` reaches the pattern parser as `\d+`, and a payload may cross lines. Two sequences are the exception: `` \` `` writes a backtick, and `\${` writes `${`. So a payload cannot end in `\`: in `` pattern`a\\` `` the second `\` escapes the closing backtick, and the literal is unterminated (`unterminated-string`); `` pattern`a[\\]` `` says what was meant.

A payload may interpolate, `${…}`, as a string does (§2.5). The interpolation is evaluated first, and the resulting text is handed to the parser: with `n: 3`, `` pattern`[a-z]{${n}}` `` is `` pattern`[a-z]{3}` ``. A parser is a pure, total function from text to a value or ⊥, so a payload is parsed as soon as its text is known: at load — a malformed `` pattern`(a` `` is ⊥ at load (`pattern-syntax`) — or at the run, when it interpolates a formula (§10.4). A payload in a shape that interpolates a field the shape leaves open has no value there, and is no error, as an operator that reads one has none (§3.5): with `` #d: { n: #string, p: pattern`a${n}` } ``, `#d & { n: "b", p: "ab" }` holds, and its `p` is parsed with `n` known.

**A host may give a load tags of its own**, each a name and a parser: a pure, total function from a payload's text to the **canonical text** of the value it writes, or to none, where the text is no payload of the tag. The name is one a definition may have (§2.3), in NFC, and no primitive type's; a host that gives any other is mistaken, and the implementation refuses its load. A host's tag is read as the language's are: its payload is raw, may interpolate, and is parsed once its text is known, at load or at the run, and a payload its parser gives no text for is ⊥ (`tag-syntax`). A parser that cannot answer, as one that throws, fails as a host's function does (`host-failure`, §10.2).

**A host's tag writes values of its own type**, held by their canonical text, as a colour is (§8.4). With a host's tag `uuid`, two of its values with one text are one value, two with different texts are ⊥ (`conflict`), and one meets no value of another kind or tag. Such a value has no order, no arithmetic and no text to interpolate (§2.5); it exports as its canonical text (§12.1), and a host's function takes it so (§12.6). Its type is `#uuid`, which admits exactly the tag's values, and each load the host gives `uuid` binds it outside the bundle's root, where a definition a fragment writes of that name hides it (§3.5).

**A tag no host gives is unknown**: where `uuid` is not given, `` uuid`…` `` is ⊥ (`unknown-tag`) as any other tag is, at load whatever its payload waits for, and `#uuid` names nothing (`unknown-name`). So every implementation parses a document alike whatever tags its host gives (§10.1): one that writes a host's tag means what it says where that host loads it, and where another host loads it, the tag is refused where it is written.

> *Why:* a host's tag decides only which payloads are values and which text each is; how they meet, export and cross to the host is the language's, as every tag's is. So a host adds what an app's notation means without changing the lattice, and a value of its tag is as plain to every other part of treadle as a colour.

### 8.2 Patterns

A **pattern** matches strings, with treadle's own matcher rather than the host's regular-expression engine. It is a constraint on strings, and it is **anchored**: it matches a whole string or nothing. Met with a string it matches, it is that string; met with one it does not, it is ⊥ (`pattern-mismatch`). A pattern refines `#string`, and two patterns meet as both.

```treadle
#lang: pattern`[a-z]{2,3}`
code:  "en" & #lang                   // "en"; "english" & #lang is ⊥ (pattern-mismatch)
```

> *Why:* a document may carry both a pattern and the text it is matched against. On a host's backtracking engine, `` pattern`(a+)+b` `` against a long run of `a`s never returns, and different engines disagree on the same pattern. Treadle's matcher is defined here, runs in linear time, and gives the same answer everywhere.

A pattern given to a field typed `#pattern` is **data** — a value for that field, which answers it (§4.3) and is exported as its payload text (§12.1). Two patterns given as data for one field meet as values: the same payload text is one pattern, and different texts are ⊥ (`conflict`). In a key position a pattern makes a key rule (§4.2).

```treadle
#rule: { name: #string, matches: #pattern }
slug:  #rule & { name: "slug", matches: pattern`[a-z-]+` }   // matches exports as "[a-z-]+"
```

**The pattern language** is exactly the regular languages, in this grammar, whose `digit` and `hex` are Appendix A's:

```
Pattern     = Alternation .
Alternation = Concat { "|" Concat } .
Concat      = { Quantified } .
Quantified  = Atom [ "?" | "*" | "+" | "{" count [ "," [ count ] ] "}" ] .
Atom        = "(" Alternation ")" | CharClass | "." | PatEscape | pat_char .
CharClass   = "[" [ "^" ] ClassItem { ClassItem } "]" .
ClassItem   = ClassAtom [ "-" ClassAtom ] | Shorthand .
                                    (* read greedily: after a ClassItem's first ClassAtom, a "-"
                                       not followed by "]" begins a range, which must end in a
                                       ClassAtom no lower than its first, so [a-\d] and [z-a] are
                                       not patterns; any other "-" is itself: [-a], [a-],
                                       [a-z-9], [\d-z] *)
ClassAtom   = class_char | CharEscape .
PatEscape   = Shorthand | "\" ( "D" | "W" | "S" ) | CharEscape .
Shorthand   = "\" ( "d" | "w" | "s" ) .
CharEscape  = "\" ( "n" | "t" | "r" | "f" | "v" | "0"
                  | "u" hex hex hex hex     (* a UTF-16 code unit: two may write a pair *)
                  | "u{" hex { hex } "}"    (* one to six hex digits, at most 10FFFF *)
                  | escapable ) .
                                    (* a surrogate left alone is pattern-syntax *)
escapable   = "\" | "/" | "." | "*" | "+" | "?" | "(" | ")"
            | "[" | "]" | "{" | "}" | "|" | "^" | "$" | "-" .
pat_char    = any code point but "\" "(" ")" "[" "." "|" "*" "+" "?" "^" "$" .
                                    (* "]" and "}" are themselves, and so is a "{" that begins
                                       no quantifier: {2}, a{,5}, a{2}{3} *)
class_char  = any code point but "\" and "]" .
count       = digit { digit } .     (* ASCII digits, with no "_" *)
```

A group captures nothing, and quantifiers are greedy; since a match answers only yes or no, neither makes a difference an implementation could disagree about. Matching is by code point, and case is never folded: `` pattern`abc` `` does not match `"ABC"`. `.` is any code point but `\n`. The classes are ASCII and normative: `\d` is `[0-9]`, `\w` is `[0-9A-Za-z_]`, and `\s` is space, tab, newline, carriage return, form feed and vertical tab; `\D`, `\W` and `\S` are their complements. As in a string (§2.5), `\uXXXX` writes a UTF-16 code unit, so two write a surrogate pair — `\uD83D\uDE00` is `😀` — and `\u{…}` writes a code point; an escape that leaves a lone surrogate, `\uD800`, is ⊥ (`pattern-syntax`).

**Matching is a Thompson simulation**: every thread advances together, one input position at a time, and a program position already scheduled for an input position is not scheduled again. The work is bounded, before matching begins, by the length of the input times the size of the compiled program. The `patternSteps` budget meters it (`budget-pattern-steps`), and `patternProgram` bounds the program (§11). A bounded quantifier is compiled as copies of its body — `a{1,500}` is five hundred — so nested bounds grow the program multiplicatively, and it is the compiled size that `patternProgram` counts.

**A pattern that holds one of these constructs is ⊥** where it is written (`pattern-refused`), but for the last row, which the budgets' own codes report:

| construct | why |
|---|---|
| `^` and `$` | a pattern already matches whole strings |
| `(?…)` in every form: non-capturing, lookaround, named, atomic | they differ between engines, and lookaround is not regular |
| lazy and possessive quantifiers (`*?`, `*+`) | whole-string matching makes greed unobservable |
| backreferences (`\1`–`\9`) | they make a pattern non-regular |
| `\b`, `\B`, `\A`, `\z`, `\Z` | word and buffer boundaries differ between engines |
| `\p{…}`, `\P{…}` | they change with the engine's Unicode version |
| `\x41`, `\cA`, `\Q…\E` | other spellings of what `\u` and `\` say |
| any other escape, including of punctuation not in `escapable` | nearly always a typo |
| `\D`, `\W` or `\S` inside a class | a union of complements is easily misread: negate the class, `[^\d]` |
| a quantifier whose body can match the empty string | it could repeat without consuming input |
| a `{n,m}` whose bounds count down | it admits nothing |
| a program larger than `patternProgram`, or groups deeper than `depth` | the budgets (§11): `budget-pattern-program`, `budget-depth` |

Any other text the grammar above does not produce is ⊥ too (`pattern-syntax`).

An implementation agrees with every verdict in the conformance suite's `patterns.tsv` (§13).

### 8.3 Instants

An **instant** is a point on the timeline, of type `#instant`. It is written as a tagged literal:

```treadle
launch: instant`2026-03-01T09:30:00Z`
```

Its payload is exactly what this grammar produces, and anything else is ⊥ (`instant-syntax`):

```
instant_payload = date "T" time offset .
date   = year "-" month "-" day .                  (* a real date, proleptic Gregorian *)
year   = digit digit digit digit | ( "+" | "-" ) digit digit digit digit digit digit .
month  = digit digit .                             (* 01 to 12 *)
day    = digit digit .                             (* 01 to the month's last day *)
time   = hour ":" minute ":" second [ "." digit [ digit [ digit ] ] ] .
hour   = digit digit .                             (* 00 to 23 *)
minute = digit digit .                             (* 00 to 59 *)
second = digit digit .                             (* 00 to 59 *)
offset = "Z" | ( "+" | "-" ) hour ":" minute .
```

The date must exist — `2026-02-30` is ⊥ (`instant-syntax`), not rolled over. A six-digit year, signed, reaches past 9999; `-000000` is not a year. A date alone, `` instant`2026-03-01` ``, is ⊥ too: without a time and an offset it names no single moment.

An instant counts **whole milliseconds since the Unix epoch**, in POSIX time — UTC, with no leap seconds. Instants run from 8,640,000,000,000,000 ms before the epoch to as many after it, from year −271821 to year 275760, and an instant outside that range, written or computed, is ⊥ (`out-of-range`). The language fixes which text is an instant and which moment it names; an implementation may find that moment with its platform's own date library.

> *Why:* two date readers that disagree about `2026-02-30`, or about a fourth fraction digit, would make one document name two moments. So treadle checks the payload and fixes the range, and only the conversion is the platform's.

**Instant arithmetic** pairs the instant, a point, with `~duration`, an amount (§6.2):

- `instant + duration`, `duration + instant` and `instant - duration` are instants;
- `instant - instant` is a duration, in the measure's base unit (`ms`);
- any other arithmetic on an instant — `instant + instant`, `duration - instant`, a product — is ⊥ (`type-mismatch`): points do not add.

A duration that is not a whole number of milliseconds cannot move an instant, and is ⊥ (`type-mismatch`) rather than rounded. Where `~duration` declares no `ms`, as a library a host loads in place of the standard one may (§12.5), no duration moves an instant, and `instant - instant` has no duration to give: each is ⊥ (`type-mismatch`), at the arithmetic. Instants compare, and meet, by time: two spellings of one moment at different offsets are one instant, and two different instants are ⊥ (`conflict`). Instants may bound a range (§5.3).

The language does not say what date or time of day an instant is in some zone: that is a program written in treadle above it, from instant arithmetic.

### 8.4 Colours

A **colour** is of type `#color`, and holds four channels, each a whole number from 0 to 255: red, green and blue in sRGB, and alpha, how opaque it is. It is written as a tagged literal, its payload a colour in CSS's hex notation:

```treadle
accent: color`#f28c00`
veil:   color`#00000080`              // black, half opaque
```

Its payload is exactly what this grammar produces, whose `hex` is Appendix A's, and anything else is ⊥ (`color-syntax`):

```
color_payload = "#" ( hex hex hex | hex hex hex hex | hex hex hex hex hex hex | hex hex hex hex hex hex hex hex ) .
```

Six digits are red, green and blue, two each, and eight add alpha; three and four are the short forms, each digit standing for two of itself, so `#f80` is `#ff8800`. A colour written with no alpha is opaque, its alpha 255. A digit may be written in either case.

> *Why:* a colour picker, a stylesheet and a design tool all hand a colour over in this notation, and it is exact: every implementation reads `#f28c00` as one colour. A notation such as `oklch()` names colours sRGB cannot hold, and reaching sRGB from it takes arithmetic two platforms may round apart.

**Colours meet and compare by their channels**: `` color`#F80` `` and `` color`#ff8800ff` `` are one colour, and two different colours are ⊥ (`conflict`). A colour has no order and no arithmetic: `<`, `+` and a range of colours are each ⊥ (`type-mismatch`). Its **canonical text** is `#` and six lowercase hex digits, for red, green and blue, then two for alpha where it is not 255: `#ff8800`, `#00000080`. A colour exports as that text (§12.1).

## 9. Editing

A bundle's fragments combine by the meet, which is order-free: two fragments that give one field different scalars conflict, and the conflict is reported (`conflict`, §3.3). A fragment that means to **change** what an earlier fragment said, rather than add to it, says so field by field, with `=`:

```treadle
// base.treadle
theme:  "light"
accent: theme == "dark" ? "white" : "black"

// edit.treadle — loads after base.treadle
theme = "dark"                        // replaces "light", so accent is "white"
```

`name = value` is an **edit**. It replaces whatever the field held before it:

- what the earlier fragments of the bundle said, in load order (§2.7), an oracle's answer they read included (§10.2);
- what a literal written before it in its own fragment wrote: `p: { a: 1 } & { a = 2 }` is `{ a: 2 }`;
- a claim met in by reference before it: with `base: { a: 1 }`, `q: base & { a = 2 }` is `{ a: 2 }`, and `base` itself is unchanged.

It replaces nothing its own literal writes (§2.2): a claim of its field in the same literal, before or after it, in its own block or in another of the same name, meets the replacement, and so does what another entry of its name in the literal writes, so with `base` as above, `q: { a: 1 }` beside `q: base & { a = 2 }` conflicts, in either order. Two edits of one field in one literal are an error (`duplicate-name`, §2.2), and the field is ⊥.

It also replaces a value a shape gives the claim (below). Every edit, `= _` included, replaces everything the claims before it wrote, at any depth — their data, and any constraint they wrote — and the data the shapes before it give; what those shapes constrain stays, however it is written. So with `#s: { n: 1..10 & 4 }` and `x: #s & {}`, `x: { n = 11 }` replaces the 4 and keeps the `1..10`, and is ⊥ (`out-of-range`), as it is with `#s: { n: 1..10 } & { n: 4 }`. An edit of a container never replaces less than an edit of a field inside it.

**What comes after an edit meets it.** Later fragments that write `name: value`, and literals and claims met in after it in its own fragment, meet the replacement as they would any value, and so do shapes met after it, with the data they give. So a third fragment writing `theme: "light"` conflicts with the edit rather than undoing it, as `p: { a = 2 } & { a: 1 }` and `q: { a = 2 } & base` do (`conflict`), and with `#mug: { colour: "white" }`, so does `{ colour = "blue" } & #mug`.

**Everything reads the replacement.** The replacement happens before references are resolved, so everything that reads the field reads the replacement, as `accent` does above — an option is changed in one place — and so does the edit's own value: `count = count + 1` is ⊥ (`reference-cycle`), not an increment.

**The verb belongs to the field, not the file.** A fragment may edit some fields and add to others.

> *Why:* if a whole file were marked as replacing, the same line would mean "add" in one bundle and "replace" in another, and nothing in the text would say which. A fragment's meaning must not depend on which bundle it is in: files order, and fields speak.

**An edit is written, not handed over.** An edit is an `=` entry of a literal that the field's own chain writes, its `if` and `for` entries included. A value that comes from elsewhere — read by a name, returned by a call, chosen by a ternary, or an arm of a disjunction — is a value, never an edit, whatever entries it was built from. So with `e: { a = 2 }`, `{ a: 1 } & e` is ⊥ (`conflict`), as `{ a: 1 } & { a: 2 }` is, and so is `{ a: 1 } & (true ? { a = 2 } : {})`, while `{ a: 1 } & { if true { a = 2 } }` is `{ a: 2 }`, and `{ a: 1 } & ({ a = 2 } | { b: 1 })` is `{ a: 1, b: 1 }`.

> *Why:* a value bound to a name is its own (§3.7). Were an edit to travel with it, what a name means would depend on what it is met with, and a disjunction would depend on the order of its arms.

**Edits reach any depth.** `display: { scale = true }` replaces exactly `display.scale`, and every other field of `display` survives; a field beside it that reads `scale` reads the replacement, as every reader does (§3.5). It replaces each claim's part of `display.scale`, each arm's of a claim's disjunction among them, and the arms are then decided as any are (§3.4): with `x: { a: 1 } & ({ a: 2 } | { b: 1 })` in one fragment, a later `x: { a = 5 }` leaves the arms `{ a: 5 }` and `{ a: 5, b: 1 }`, which hold different data, so `x` is ⊥ (`undecided`), while a later `x: { a = 5, b: 1 }` makes it `{ a: 5, b: 1 }`. A path writes the same edit, `display.scale = true` (§2.3), and a computed key one by a key built from a value, `(k) = v`.

**An edit still meets its shapes.** `=` replaces a value, not the shapes the value was written against. The replacement is checked against every shape the field meets, as the original was: the shapes its containers' shapes give it, and each shape the value it replaces is written against, as `#recipe` is in `#recipe & { serves: 4 }`, even where that value is ⊥, whatever made it so. What a shape computes from the fields beside it is data, which the edit replaces even where it is ⊥: with `#s: { k?: #number, v: k * 2 }`, the `v` of `x: #s & {}` is ⊥, as `k` is missing, and `x: #s & { v = 5 }` gives `v: 5`. A field the shape makes ⊥ by itself, reading no field, stays ⊥ beneath the edit, which says nothing more, at a fragment's root as one level down: with `z: #nope` in one fragment and `z = 4` in a later one, `z` is ⊥. What the replacement meets is judged in full, and so is what it replaces (§12.2): where a shape refuses both, both faults are said.

```treadle
// recipes.treadle
#recipe:  { serves: #int & 1..12 }
pancakes: #recipe & { serves: 4 }

// tweaks.treadle — loads after recipes.treadle
pancakes: { serves = 13 }             // serves is ⊥ (out-of-range), reported here: the shape says 1..12
```

Had the tweak written `serves = 6`, it would replace the 4. Replacing the whole value does not escape the shape either: `pancakes = { serves: 13 }` makes `serves` ⊥ as the edit above does. And a field an editing fragment writes, with `:` or `=`, is checked as any claim is, so a misspelt one is the same typo there as anywhere: in `pancakes: { srves = 6 }`, `srves` is ⊥ (`field-not-allowed`).

A shape is met as the field wrote it, whatever arm the value it replaces chose:

```treadle
// shapes.treadle
#circle: { radius: #int }
#rect:   { width: #int, height: #int }
#shape:  #circle | #rect
logo:    #shape & { radius: 3 }       // a #circle

// tweaks.treadle — loads after shapes.treadle
logo = { width: 4, height: 2 }        // meets every arm of #shape, and is a #rect
```

So it is with the disjunction written inline, `logo: (#circle | #rect) & { radius: 3 }`.

**A value a shape gives is the claim's to edit.** What a definition writes as data — a scalar, a list, a struct's fields — is what each claim made from it says (§12.1), and an edit of the claim replaces it there, and nowhere else, whether the edit is of that field or of a container above it, whether the shape gives it through a field, a key rule, a list's item or its tail, and through a shape that holds itself too. Only `=` replaces: `:` meets the value, as it meets any. And what the shape constrains is met, not replaced, as above:

```treadle
// recipes.treadle
#recipe: { serves: #int & 1..12 }
#crepes: #recipe & { serves: 4 }      // a value the shape gives
brunch:  #crepes & {}
supper:  #crepes & {}

// tweaks.treadle — loads after recipes.treadle
brunch: { serves = 6 }                // brunch serves 6; #crepes and supper still say 4
```

Written in the tweaks instead, `brunch: { serves: 6 }` meets the 4, and its `serves` is ⊥ (`conflict`); and `brunch: { serves = 20 }` replaces the 4 but still meets `#recipe`'s `1..12`, and its `serves` is ⊥ (`out-of-range`). A function a shape declares is not data, and no edit replaces it: the edit's value meets the function, and is ⊥ (`conflict`, §7.1). A function a claim writes is replaced as any value is, as `math`'s are (§12.5).

What a shape gives through a key rule or a list is replaced the same way: with `#item: { weight: 12 }`, a box's item weighs 12 through each of `#box: { item: #item }`, `#box: { _: #item }`, `#box: { items: [#item] }` and `#box: { items: [...#item] }`, and an edit that replaces the item with `{ weight: 13 }` makes it weigh 13, while one that replaces it with `{}` leaves its `weight` missing (`missing-required`).

**An edit may declare a function**, `f(a, b) = body`. It replaces whatever a claim gave the field, a function or any other value, with the function it declares, which closes over its container as `f(a, b):` does (§7.1):

```treadle
// recipes.treadle
pancakes: { serves: 4, batches(guests): guests / serves }

// tweaks.treadle — loads after recipes.treadle
pancakes: { batches(guests) = math.ceil(guests / serves) }   // whole batches, of pancakes.serves
```

> *Why:* a definition is how a document writes one value for many claims, and an editing fragment is how a reader changes a document they do not own. Were what a definition writes beyond every edit, a value written once could not be changed for even one of its claims, and the only way to keep it changeable would be to write it again in each.

**Definitions, contracts and axes are not edited.** A shape is changed by composing it (§3.3), never replaced, and an axis is never edited. Each of these is an error (`syntax`):

- an edit of a definition, a contract or an axis: `#recipe = …`, `$site = …`, `~locale = …`;
- an edit of a field written in a definition or a contract: `#recipe: { serves = #string }`, `$site: { port = #string }`;
- such an edit in a template, reported once, before anything is generated, whatever its key: `#d: { a: 1, for i in 1..1 { a = 2 } }`, and `#d: { for i in 1..3 { ("k${i}") = 2 } }`.

Such an edit is a malformed entry (§12.2): beside an entry of its name, before or after it, it binds nothing (§2.2), and alone it writes its field ⊥, so a claim that meets the shape holds the field ⊥, with no error of its own.

**An annotation is edited as a claim's field is**, since its value is a claim, even in a definition (§3.2): `#recipe: { @name = { full: "Dish" } }` replaces the name earlier fragments gave it.

**An edit cannot delete.** `=` replaces a value, and nothing removes a field. `name = _` replaces the value with top: the field then holds no data and is left out of the export (§12.1), but it is still a field, and a shape's demand for it is unanswered (`missing-required`, §4.3): with the first `#recipe` and `pancakes` of this section, `pancakes: { serves = _ }` leaves `serves` missing, reported at the edit (§12.2); and with `#S: { a: #int }`, `x: #S & { a: 1 }` and a later `x = _`, the replacement meets `#S`, so `x.a` is missing, reported at the edit.

**Open:** deleting a field by an edit.

## 10. The host

### 10.1 Three parties

Three parties take part in evaluating a document, and what each may reach is bounded:

1. **The language** — this specification and its standard library. Nothing outside them is treadle.
2. **An implementation** — a program that evaluates treadle, exactly as specified. It adds nothing to the language: what it builds in — the number tower and the power operator, the pattern matcher, `math`'s `ln`, `log10`, `exp`, `exact`, `sum` and `fold` (§5.4, §7.5), the conversion of units, the reading of instants — must give the same answer on every implementation. Its one connection to the world is the device it runs on (§10.5).
3. **The host** — the program that embeds an implementation. It supplies the world, through oracles (§10.2): settings, a database, a sensor, and any part of the device it knows better than the implementation does.

A host may be non-portable; the language may not. Patterns show why: a pattern primitive that called the platform's regular-expression engine would make one document mean different things on two implementations, in a place no document could know to look (§8.2).

**A host supplies names, not syntax.** Syntax is what every implementation must implement identically, and what a document can neither shadow nor fail to have. An oracle is a name, read with `$`: visible, hidden by no name the document binds, and plainly not the language. A tag a host adds is no syntax either: every document parses alike whatever tags its host gives, and a host's tag says only which payloads are values of its own, never how values meet (§8.1).

### 10.2 Oracles

An **oracle** is a name answered from outside the document: a table of settings, a sensor's reading, the time now. The host answers every oracle but `$device`, whose parts the implementation answers where the host does not (§10.5). An oracle is read with its sigil, wherever a value may be written — `$site.port`, `$device.now` — and each part of its answer is known at one of the two moments of evaluation (§3.6):

- **At load**: what the host hands in before anything evaluates, a **constant**, with what its contract gives it (§10.3). A constant is read like any other value, so `$site.databse` is ⊥ (`unknown-name`) when `$site` has no such field (§7.4). A host may hand over any name as a constant, whether or not a contract names it.
- **At a run**: a field the oracle's contract requires (§10.3) that nothing at load gives, and the whole of an oracle a contract declares and the host hands nothing in for at load. It has no value at load, so whatever reads it is a formula (§10.4). A run answers only what waits: what the load knows of an oracle is the same at every run. A field a run does not answer, and its contract gives nothing at that run, is ⊥ there — `missing-required` where the load or the run answers its oracle, `unknown-name` where neither does — never a silent `false` or `null`.

```treadle
$site:  { name: #string, port: #int }
banner: "Welcome to ${$site.name}"    // at load, if the host hands in $site with its name;
                                      // otherwise a formula, evaluated at each run
```

So a host hands in what it knows at load and answers the rest at each run: with `$site` handed in as `{ name: "Kitchen" }`, `banner` is known at load, and only what reads `$site.port` waits.

**An oracle may answer a function**: a value the host computes from arguments, as it may compute a field when the field is read (§10.3). A call of it is answered by the host, from its arguments as data, each as export carries it (§12.1): an argument that cannot cross — a function, a constraint, an undecided disjunction, or a list holding one — is ⊥ (`type-mismatch`), and one that can is charged to `steps` by its size, as an export is (§11). So a call hands the host nothing of the document's to call, and no call it answers re-enters a function (§7.1), since an answer cannot call into the run it answers (§10.4). A run reads one answer for the same arguments, a failure included: a call with the arguments of an earlier one reads the answer that one was given, as a run reads one `$device.now` (§10.5), and another run asks again. A function the host hands in at load is a constant, asked once for each set of arguments: the load keeps each answer it gives, at the load or at a run, and every later call with those arguments, at any run of the load, reads what the load kept. One that no contract declares takes as many arguments as a call passes; a contract's says how many (§10.3).

**A host's function called inside a shape** is read as a call of the document's own is (§3.5): where an argument is a constraint the shape leaves open, or a container the shape writes that does not answer (§4.3), the call has no value, and is no error, and the host is not asked. What the shape writes crosses as the claim's own (§12.1). So with `$price` a host's function, `#order: { qty: #int, size: #int, total: $price(qty) + $price([qty, size]) }` is no error, and each claim of `#order` that gives `qty` and `size` asks the host for its `total`: `#order & { qty: 3, size: 2 }` asks for `3` and for `[3, 2]`.

```treadle
$fx:   { rate(from, to): #number }
total: 40 * $fx.rate("EUR", "USD")    // a formula: the host answers the call at a run
```

**A host that cannot answer** — a call of its function, or a field it computes when the field is read — makes the read ⊥ there (`host-failure`), with the host's reason.

**What an oracle answers is read, never written.** It is in scope wherever its `$name` is read, and is part of the document's value, and of its export (§12.1), only where a field the document writes holds it, as `site: $site` does. A field with an oracle's name, `site: …`, is the document's own, and nothing it says reaches `$site`.

Loading performs no input or output (§3.6): an oracle is how the world enters, and it enters only where a document reads it.

**A document may name any oracle; a host answers only what it chooses.** A contract asks, and nothing binds the name until a host answers it, at the load or at a run: a name no one answers is ⊥ where it is read, and a `$name` that no contract declares and the host does not hand in is ⊥ at load (`unknown-name`, §3.5). The host decides what it answers, load by load and run by run; the language does not decide what a document may ask.

### 10.3 Contracts

An **oracle's contract**, `$name: shape` at a fragment's root, says what a document expects the host to answer for `$name`:

```treadle
$site: { name: #string, port: #int & 1..65535, admins?: [...#string] }
$oven: ~temperature                   // a sensor's reading: a contract may be any shape
```

A definition is a shape the document fulfils; a contract is a shape the host fulfils. A contract is a shape of any kind (§4), and the host's answer meets it as a claim meets a shape, taking what the shape gives (§3.4), with one exception: **the structs a contract writes are not closed**, so a host may answer more fields than the contract names. A definition a contract refers to keeps its own closedness. What the document may read is another matter (below).

**A function in a contract declares one the host answers.** It is no function a call reaches: its parameters say how many arguments a call passes, and its body is the shape of each answer, read with the parameters bound to the call's arguments. A call of it is judged at load, as everything the load evaluates is (§10.4), and in the order every call is (§7.1): a call that passes another number of arguments is ⊥ (`arity`) and reads none of them; otherwise its arguments are read in order, and the first that is ⊥ makes the call ⊥; then the first the load knows cannot cross (`type-mismatch`, §10.2) does, and the body's shape is read with them bound — at load, whatever a host may answer. An answer is held to that shape as any answer is to its contract, below, and an answer for it that is not a function is ⊥ (`type-mismatch`):

```treadle
$dice: { roll(sides): 1..sides }      // each answer is held to 1..sides
d6:    $dice.roll(6)                  // a host answering 7 makes this ⊥ (out-of-range)
pair:  $dice.roll(6, 6)               // ⊥ at load (arity): roll takes one argument
```

Declarations of one function compose as the rest of a contract does, in one literal or in several fragments: each answer is held to every declaration's body, each read with its own parameters bound to the call's arguments. So with `$oven: { heat(dial): #int } & { heat(level): 0..level * 50 }`, an answer to `$oven.heat(2)` is held to `#int & 0..100`. Two declarations that take another number of parameters conflict at load (`conflict`), whether or not a call reads them.

A contract only declares: the document writes it, the host fulfils it, and a host may generate one from the oracles it actually provides (§12.3). Contracts for one name compose (§3.3), in one fragment as in several (§2.2). A contract is never optional: `$site?: …` is an error (`syntax`).

**A contract reads no claim.** It reads definitions, the standard library's among them, axes and oracles, and a function it declares reads its own parameters; no name the document's claims bind is in its scope, nor in a definition's as the contract reads it, and the standard library's `math` is a claim like any other (§3.2, §12.5). So beside `limit: 10`, `$fx: { n: 1..limit }` is ⊥ (`unknown-name`), and so are `$fx: { n: 1..math.max(2, 3) }`, the body of `$fx: { pick(a): a..limit }` wherever `$fx.pick` is called, `$fx: #d` with `#d: { n: 1..limit }`, and `$fx: { rate: #ln }` with `#ln: math.ln`. Such a definition is ⊥ only as the contract reads it: everywhere else `#d` reads `limit`, so `x: #d & { n: 3 }` holds. The error is said at the name the definition reads, in the definition's fragment, wherever the contract is written (§12.2).

> *Why:* a contract describes what the host answers, which must not hinge on the document's data; and a claim that reads the oracle would otherwise close a cycle through the oracle's own contract.

**A document reads only what a contract names.** Where an oracle has a contract, reading a field of it that the contract does not name is ⊥ at load (`unknown-name`), whatever a host may answer: with `$site: { name: #string }`, `$site.nmae` is ⊥ at load, not at every run. So is a read the contract's shape makes impossible — a call of a part that is no function, a field of a scalar, an index of a part that is no list, or an index that is no integer — by the code §7.1 or §7.4 gives it: with `$site: { n: #int, xs: [...#int] }`, `$site.n.k`, `$site.n[0]`, `$site.xs[1.5]` and `$site.xs["k"]` are each ⊥ at load, and so is `$fx.rate(1)` with `$fx: { rate: #number }`. The rule judges what is read, however the read is written: `$site[k]` with `k: "nmae"`, `s.nmae` with `s: $site`, `($site & {}).nmae`, `[$site][0].nmae` and `f($site)` with `f(x): x.nmae` are each ⊥ at load, and so is a field read from an answer a contract's function gives that its body does not name. A contract with a key rule admits the names the rule passes, so `$env: { _: _ }` lets a document read any field of `$env`. Iterating an oracle that has a contract — by a comprehension, an `each`, `math.sum` or `math.fold` (§7.2, §7.5) — gives only the fields a read of it may reach: those the contract names or a key rule of it passes. The rest are skipped, with no error of their own, so with `$site: { name: #string }` and an answer of `{ name: "n", other: 2 }`, `[each k, v in $site: k]` is `["name"]`, at load and at a run.

**An answer is checked where it is read.** A constant is checked when the load first reads it, and a run's answers when the run first reads each; an answer nothing reads is never checked. A constant's field whose part of the contract reads an oracle that waits for a run is checked at each run, so whatever reads it is a formula: with `$fx: { n: #int }` and `$site: { max: 1..$fx.n }`, a constant `{ max: 3 }` makes `$site.max` ⊥ at a run that answers `2` for `$fx.n` (`out-of-range`), and `3` at one that answers `5`. A struct a run answers is checked for the fields its contract requires, while a constant leaves the fields it lacks to a run (§10.2); and each field of an answer is checked against its own part of the contract only when that field is read, so a host's lazily computed field is never computed just to be checked. An answer that does not satisfy its contract is ⊥, reported at the contract (§12.2), as the host's fault, by the code the meet gives it (§3.3). Each field of a struct is its own: a required field a run's answer does not supply and the contract gives no value (`missing-required`, §10.2), and a field a closed definition does not admit (`field-not-allowed`), are each reported at the contract and are ⊥ wherever they are read, as a field a claim leaves missing is (§3.5), and the struct's other fields keep their values. With `$site: { host: #string, port: #int }` and a run's answer of `{ host: "example.org" }`, `$site.port` is reported missing at that run, and `"${$site.host}/"` is `"example.org/"`.

**A contract gives what the host leaves out.** A field the host's answer lacks takes what its contract gives, a default or a value the contract fixes, as a claim's field takes what its shape gives (§3.4): with `$site: { host: #string, port: *80 | #int }`, an answer of `{ host: "example.org" }` reads `$site.port` as `80`. It gives a constant what the load knows, and a field whose value reads a part that waits for a run waits with it (§10.2). So with `$fx: { n: #int }` and `$site: { max: 1..$fx.n, start: *$fx.n | #int, name: *"site" | #string }`, a constant `{}` reads `$site.name` as `"site"` at load, and a run answers `$site.max` and `$site.start`: what it leaves out of `start` is the value of `$fx.n` at that run, and what it leaves out of `max` is ⊥ (`missing-required`), since a range gives no value. A contract answers nothing for a host that answers nothing: where neither the load nor a run hands `$site` over, `$site.port` is ⊥ there (`unknown-name`), as any oracle left unanswered is.

### 10.4 Formulas

There is no syntax for a formula. A value is evaluated at load unless evaluating it reads a part of an oracle answered only at a run — directly, or through references and function calls. Then it is a **formula**: its expression and the scope it reads from, kept for the host. A value that reads a formula is a formula too, and so is a claim's disjunction an arm of which holds one, which a run decides (§3.4).

```treadle
$site: { n: #int }
twice: $site.n * 2                    // a formula: it waits for a run
label: "n is ${twice}"                // it reads a formula, so it is one too
both:  true ? 1 : $site.n             // 1, at load: the ternary never reads $site.n
```

What an operator does not evaluate is not read (§7.4), so `both` is `1` at load, `false && $site.n > 1` is `false`, and `[$site.n, 2][1]` is `2`. But what the load does evaluate is judged at load. A value that is ⊥ before, or beside, its reading of an oracle — `nope + $site.n`, `true ? nope : $site.n`, `[1][5] + $site.n` — is ⊥ at load (`unknown-name`, `out-of-range`), not a formula that fails at every run; and a value that depends on itself through an oracle, `a: a + $site.n`, is ⊥ at load (`reference-cycle`, §3.5).

The host evaluates formulas at a run (§3.6), with whatever the oracles answer at that run, as often as it likes. A run evaluates the whole chain a formula depends on, and a cycle is ⊥ (`reference-cycle`).

> *Why:* spreadsheets and Terraform work this way — every cell a formula, recomputed from what it references; a value unknown until apply, and everything downstream of it — and neither makes an author mark which values wait.

**A formula keeps the constraints it meets**, and they are checked at the run. Met with a type, a range, a pattern, a measure, or a disjunction of constraints or of values, a formula stays a formula: with `$site: { n: #int }` and `#p: { n: 1..5 }`, `c: #p & { n: $site.n }` holds a formula at `c.n`, and a run that answers `9` for `$site.n` makes `c.n` ⊥ at that run (`out-of-range`). A range with a formula for a bound meets a value as any range does, at the run (§5.3), and what the load knows of the range meets the value at load: the bound written as a value, and the kind of value the contract gives the bound that waits. A value either refuses is ⊥ at load, whatever a run makes the range: with `$site: { n: #int }`, `"s" & 0..$site.n` and `true & 0..$site.n` are ⊥ at load (`type-mismatch`), and so are `5s & 0..$site.n` (`unit-mismatch`), `-1 & 0..$site.n` (`out-of-range`) and `5s & ..$site.n`, whose one bound the contract makes a number (`unit-mismatch`), while `3 & 0..$site.n` waits for a run. No range admits a container, so one is refused at load whichever bound is a formula: with `$fx: { low: #int, high: #int }`, `{ k: 1 } & $fx.low..$fx.high` is ⊥ at load (`type-mismatch`). So it is wherever the range meets the value, as everything the load evaluates is judged at load: in an operator's operand too, so `({ k: 1 } & 0..$site.n) == 1` is ⊥ at load (`type-mismatch`).

**A field's operands join its formula**, wherever they are written — in its own expression, in another literal, or in another fragment — and are met at the run, as a field's operands always meet (§3.3). So `x: $site.n` in one fragment and `x: 5` in another are one formula, `$site.n & 5`, which a run that answers `6` makes ⊥ (`conflict`) at that run, and `x: $site.n` written in two fragments is that read met with itself. A field's formula read again, by its name, a member or an index, is that one formula, so with `f: $site.n`, `{ a: f } & { a: f }` meets it with itself.

**The host may also call a function at a run**, with arguments it hands in as it hands in answers (§12.6): a function a field holds, or one a formula gives, whether of this load or of another. The call is what `f(a, b)` written in the document would be, were `a` and `b` that run's answers: it reads the run's oracles and spends the run's budget, and it is ⊥ where what the host calls is no function (`type-mismatch`) or takes another number of arguments (`arity`). A host's answer to a run cannot call into that run, or evaluate a formula in it, since the run is waiting on that answer: an implementation refuses it as the host's own failure (`host-failure`), and re-enters nothing (§7.1).

> *Why:* a question the host asks a document has arguments, as a function does. Handed in as the run's answers, they would be the world, which they are not.

**Open:** a schema cannot say that a field may be a formula, or must not be one.

### 10.5 The device

The device is the one oracle every implementation answers itself. The standard library declares its contract, `$device` (Appendix B), and an implementation answers it from the platform it runs on: its settings at load, and the time at every run.

> *Why:* every platform has a clock, a time zone and a locale, reading them is safe and cannot fail, and a document about what happens next, or about the days of a week, is useless without them.

| part | what it says | what the implementation answers |
|---|---|---|
| `now` | the time now | the platform's clock, read at most once at each run |
| `zone` | the time zone it is set to, by its IANA name | the platform's, or `"UTC"` where the platform gives it no IANA name, as for a fixed offset |
| `locale` | its language and region, by their BCP 47 tag, a `#localeTag` (Appendix B) | the platform's, less any extension, or `"und"` where the platform gives none |
| `region` | its region and the conventions it keeps, the parts below | |
| `region.code` | its region, by its ISO 3166 code or its UN M.49 number, or `""` where it names none | its locale's |
| `region.firstDay` | the day its week begins on, from `1` for Monday to `7` for Sunday | the platform's setting, where it has one, else its region's |
| `region.weekend` | the days of its weekend, numbered as `firstDay` | the platform's setting, where it has one, else its region's |
| `region.hours` | whether it tells the time of day in 12 hours or 24 | the platform's setting, where it has one, else its region's |

**A region** is everything the device keeps by where it is, as CLDR keys its data by territory: its week, its weekend and the hours it tells the time in. Its `code` is its locale's region, the first subtag past the language that is two letters or three digits, so `"zh-Hant-TW"` names `TW` and `"fr"` names none, `""`. Its conventions are those CLDR 48 records for its code, in its week data and its preferred hour cycle: with `"US"`, `firstDay` is `7`, `weekend` `[6, 7]` and `hours` `12`; with `"DE"`, `1`, `[6, 7]` and `24`; with `"EG"`, `6`, `[5, 6]` and `12`. A code of `""`, or one CLDR records nothing for, has the world's: `1`, `[6, 7]` and `24`. Where the platform keeps a setting of its own for one of them, as a person's first day of the week, the implementation answers that instead.

**A host may answer any part itself**, and the implementation answers the rest. The region's code follows the locale the device answers, and its conventions its code, so with a host that answers `locale: "he-IL"` and nothing else, `$device.region.weekend` is `[5, 6]`, whatever the platform's locale; and with one that answers `region: { code: "IL" }`, the same, whatever the locale. A host answers its settings at load, in a constant (§10.2): a run answers only what waits, so a host's answer at a run sets the time, and nothing else.

**Loading never reads the time**: whatever reads `$device.now` is a formula, unless the host hands `now` over at load. So a bundle's meaning never depends on when it was loaded, and one bundle can be run at as many instants as the host needs. Its settings are read at load, so what a load comes to can depend on the device it is loaded on; a host for which it must not hands each setting over itself.

`$device.now` is an instant (§8.3): with `launch` an instant, `$device.now + 1h` is an instant, `$device.now - launch` a duration, and `$device.now + $device.now` is ⊥ (`type-mismatch`). A host that answers its own time answers an instant, and is held to `$device` as any host is to a contract (§10.3).

The language never reads the device's settings: they are data, which a program written in treadle may use to say what day or time of day an instant is there, or how to show it (§8.3).

## 11. Safety: totality and budgets

**Treadle is total.** It has no recursion (§7.1) and no loop but the comprehension, `each`, and the sum and the fold, which iterate finite data (§7.2, §7.5), so every document finishes.

Finishing is not the same as being safe to evaluate. A document can finish after a very long time, or after building a value larger than the machine can hold: forty lines that each join the line before to itself — `b: a + a`, `c: b + b`, … — make a string of a trillion characters. So **every resource a document could exhaust has a budget**, and exhausting one is an ordinary error — never an exception, a crash or a hang. An implementation must not throw, crash or hang on anything a document says, however malformed, hostile or expensive.

The budgets are part of the language, and their defaults are normative. Each exhausted budget is reported by a code of its own:

| budget | default | code | what it bounds |
|---|---|---|---|
| `steps` | 2,000,000 | `budget-steps` | evaluations, meets, calls, a host's answers to calls, generated entries and items, and the size of what a load or a run exports and of each argument a call hands a host's function (below); a comprehension, an `each`, a sum or a fold over a range longer than the steps that remain is refused before it starts |
| `stringLength` | 1,048,576 | `budget-string-length` | the length, in UTF-16 code units, of a string built by joining or interpolation, checked before it is built |
| `depth` | 400 | `budget-depth` | the nesting of expressions, values and source text — a chain of references counts — and a pattern's groups |
| `fields` | 200,000 | `budget-fields` | the fields a load or a run may create, generated ones included |
| `patternSteps` | 100,000 | `budget-pattern-steps` | the work of one pattern match |
| `patternProgram` | 10,000 | `budget-pattern-program` | the size of one compiled pattern |
| `numberBits` | 4,096 | `budget-number-bits` | the bits of the magnitude of an exact integer, a numerator or a denominator — a literal is measured by its digits before it is built — and a unit's power, whose magnitude may not pass the same count, so `(1m)^5000` is past it |

A host may raise a budget, for documents it trusts, or lower one, for documents from elsewhere; it may not remove one. An implementation reaches the default `depth` on every host it supports; where a host raises `depth` past what the implementation's stack can reach, what nests past the stack — source text, a value, a pattern, data the host hands in — is refused as what nests past `depth` is (`budget-depth`). A host's budgets judge its documents: the standard library — its source, its literals, its patterns and its own definitions — is read and checked under the defaults, whatever the host gives, and what a document evaluates of it spends the document's budgets.

**Exhaustion stops the evaluation, and its value is ⊥.** The first budget exhausted while evaluating records why, and every later step ends immediately. The reason is reported once, naming no fragment: it belongs to the load, or the run, as a whole. A load stopped so — reading or verifying — returns its fragments and its errors, reflects nothing (§12.3), and its value is ⊥ from then on; a run stopped so returns its errors, and its value is ⊥. Which other errors either reports is each implementation's own.

**A load's verification spends budgets of its own**, as large as the load's and counted afresh, as a host's meet does (§12.6), so a load spends the same whether a host verifies it or not. A budget that runs out for the verification stops the load, as above.

**Source text and patterns are judged where they are written**, though depth that only evaluation reaches — a chain of references, a value nested by computation — is the load's or the run's as a whole. A source whose syntax tree nests past `depth` — through brackets, a chain of operators and a chain of members alike — makes its fragment's root entry malformed (§12.2), and is reported as `budget-depth`; a pattern past `depth` or `patternProgram` is ⊥ where it is written (§8.2). Each is reported once, at its own fragment, and neither stops the load, which reads the rest of the bundle as it would after any malformed entry. In source text, each operator, member, call, index, superscript or ternary written after an expression's first operand is a **link**, a call's or an index's brackets included, and counts one level, for itself and for everything written after it in that expression; a bracket, a brace or a parenthesis, a `${`, and a prefix — `-`, `!` or the default mark `*` — count one level for what they hold. So `a.b - 1` and `5 < 0 ? 1 : 2` are two levels deep, `-a - 1` and `[1][0]` one, and `a - (b - c)` three, and under the default a list 400 brackets deep loads, and one 401 deep does not. A chain of `&`, or of `|`, is one link however long, since the meet and the disjunction do not depend on grouping (§3.3, §3.4), so a disjunction of a thousand values is no deeper than one of two.

**Evaluating what a source writes nests no deeper than the source.** An expression that parsed within `depth` never exhausts it by its written nesting: under the default, `!` written 400 times before `true` exhausts nothing, nor do 400 nested calls of `f(x): x`. A chain of references counts where evaluation reads its links for the first time, and a definition or a field already read costs one level wherever it is read again, however many a load or a run has read.

**A run has budgets of its own**, as a load has — the load's, unless the host gives it others — and each is one budget for everything the run evaluates, however many formulas that is. What the host does to answer is its own, and spends nothing of a budget but the step each answer costs. What an implementation keeps rather than evaluating it again — later in the run, or in another run of the same load, where evaluating it again could give nothing else — a run does not pay for again, and what it keeps grows no faster than what the run reads.

**The size of what crosses to a host is counted.** When a load is whole, the size of the value it exports (§12.1) is charged to `steps`: each scalar and each container, once for every path that reaches it, so a value two fields share counts twice. A run charges the same for each formula's value it evaluates, once that value is whole, and a call of a host's function, at a load or a run, for each argument it hands the host (§10.2), before the host is asked. The size is counted by a walk that visits each value once, never by building the export, and past the budget it is `budget-steps`, as any exhaustion is. So a document that loads without an error exports in a size its budget bounds, a host's function is handed no more, and export needs no budget of its own.

**Every walk over values visits each value once**, by its identity, however many paths reach it: export and the defaults it takes (§12.1), with the annotations a host has it carry, the size an export or an argument is charged, what crosses to a host's function, the formulas a load leaves for a host (§10.4), the demands a load's verification reports (§4.3), reflection (§12.3), and the reading of what a host hands in (§12.6). Each such walk a load, its verification or a run makes is charged to its `steps`, so its work is bounded by the value as it is held, never by the value written out path by path.

**Open:** whether this specification fixes what counts as one step, one pattern step, one instruction of a compiled pattern and one field, and the order a load first reads its definitions and fields in, which decides how much of a chain of references evaluation reads for the first time. Each is an implementation's own, and so is how many arguments a call can hand a host's function: an implementation may refuse a call with more than its platform can pass (`budget-depth`), whatever `depth` is. A document very near one of those budgets can still be accepted by one implementation and refused by another.

## 12. Embedding

A host embeds an implementation to load a document and use the result: it parses the fragments, loads them — with its constants — into one value, and evaluates the formulas left in it, and calls its functions, at each run, with that run's answers. Across that boundary an implementation owes the host its export (§12.1), the errors a load and its verification report (§12.2), reflection (§12.3), the schema check (§12.4) and the standard library (§12.5), and it reads what the host hands in, and meets what it hands in, by the rules of §12.6.

### 12.1 Export

**Export** turns a document's value into ordinary host data:

```treadle
#recipe:  { name: #string, serves: *4 | #int, rest?: ~duration, notes?: #string }
pancakes: #recipe & { name: "Pancakes", rest: 30min }
// exports { pancakes: { name: "Pancakes", serves: 4, rest: { value: 30, unit: "min" } } }
```

- **What describes stays behind.** Vocabulary — definitions, and every shape — is not exported; nor are annotations, though an annotation's value is a claim (§4.4); nor is provenance (§4.5). Every other claim is. A host reads what stays behind by reflection (§12.3).
- **What a shape fixes crosses as the claim's own.** A value a shape fixes and no claim restates crosses as the claim's, a container as a scalar does: with `#p: { a: [1, 2] }`, `x: #p & {}` exports `{ a: [1, 2] }`; with `#p: { a: [1, ...#int] }`, it exports `{ a: [1] }`, since a tail provides no item. A scalar, a quantity, an instant or a pattern given as data is data whoever wrote it, and a container a definition gives crosses as a scalar does, wherever a claim names the definition or meets it, while the definition's own value stays behind: `curry: #heat`, with `#heat: "medium"`, exports `"medium"`, and with `#prefs: { theme?: #string }`, `prefs: #prefs & {}` crosses as `{}`, while `prefs: #prefs` holds a definition that only describes, a constraint, and exports nothing (§3.2). A shape gives nothing through itself (§3.2): a value it would give, whose own giving comes to that shape again, stays behind at any depth — with `#n: { up?: #n & {} }`, `x: #n & {}` exports `{}`. Giving comes to a shape again only where that shape gives a value on its own: `#p: { n?: _, in?: #p }` gives none, so with `#d: #p & { in: { n: 3 } }`, `x: #d & { n: 1 }` exports `{ n: 1, in: { n: 3 } }`. What a shape would give only through itself answers no demand (§4.3), so an arm that needs it drops (§3.4): with `#A: { a: #C }` and `#C: { b: #A } | {}`, `b` comes only through `#C` again, and `z: #C & {}` exports `{}`.
- **Defaults are taken**, at every depth (§3.4).
- **What cannot cross does not appear**: nothing becomes `null` because its value is not data. A function, a constraint left in a claim, a field that is ⊥ and a formula the host supplies no function for (below) are left out. So is a struct or a sequence that this leaves empty — every field of it left out — at any depth: `u: { f(x): x * 2 }` exports nothing. One written empty is data and appears, as `options: {}` does, and so does one whose only fields a shape added and the claim never filled: with `#s: { a?: #int }`, `x: #s & {}` is `{}`.
- **A list whose item cannot cross is left out whole**, since a list's positions are its meaning: `[1, math.max]` does not appear, and neither does `[1 | 2, 3]`, whose first item is ⊥ (`undecided`, §3.4). A struct or a sequence emptied as above keeps its place in a list, as `{}`: `[{ f(x): x }, 1]` exports `[{}, 1]`.
- **A struct's fields keep their order**, and so do a sequence's, whose order is its meaning. Both cross as objects. A host whose objects do not keep their keys' order — JavaScript's, for keys that look like integers — may take structs and sequences through a function it supplies, which receives the entries in order.
- **Exact numbers stay exact.** An integer the host's numbers hold exactly crosses as a host number — in JavaScript, one within ±(2^53 − 1); on the JVM, a `Long`, and past it a `BigInteger`. Any other exact number — a larger integer in JavaScript, or a rational that is not an integer — crosses as its canonical form (§5.2): `"1/3"`, `"-5/8"`, `"340282366920938463463374607431768211456"`. A host with its own exact type may take every exact number through a function it supplies. A float crosses as a float, which is never infinite, NaN or `-0.0` (§5.3).

  > *Why:* the float view loses what the author wrote — `1/3` is not 0.333… — and past 10^308 it is infinity, which JSON writes as `null`. Text is lossless, safe in JSON, and reads back as treadle.

- **A quantity** crosses through a function the host may supply, which also receives the powers of its units (`{ km: 1, h: -1 }`); by default, as its number and its unit, split in two: `90s` is `{ value: 90, unit: "s" }`, `90km/h` is `{ value: 90, unit: "km/h" }`, and `20°C` is `{ value: 20, unit: "°C" }`. The value crosses as any number does, and the unit is its text (§6.2) — for a computed quantity, in the units the computation kept, so `1h + 30min` is `{ value: "3/2", unit: "h" }`.
- **An instant** crosses through a function the host may supply; by default, as its milliseconds since the epoch (§8.3).
- **A colour** crosses as its canonical text: `` color`#F80` `` as `"#ff8800"` (§8.4).
- **An axis's key** crosses as its text: `~pressure.mmHg` as `"mmHg"`, `~speed."km/h"` as `"km/h"` (§6.1).
- **A pattern given as data** crosses as its payload text: `` pattern`[a-z]+` `` as `"[a-z]+"`. The host gets what the author wrote, never a compiled regular expression of its own, which would match differently (§8.2).
- **A formula** crosses through a function the host may supply; by default, it is left out (§10.4).

### 12.2 Errors

Every error has a code (Appendix C); the **path** of the field it is about, its keys from the root as a reference writes them — `x.a`, `x.items[0]`, `#recipe.serves`, `x.@label`, `$site.port` — and `[…]` for a list's tail, as in `#steps[…]`; a message; and a **place** it points at: a fragment, line and column. An error about a source text rather than a field's value — a character, a literal, the grammar (§2.1, Appendix A), an import (§2.8), a parameter or variable named twice — is about no field, and its fragment stands in for its path. The root's path is empty. Three have no path: a budget exhausted by evaluation, which belongs to the load or the run as a whole (§11), the schema check (§12.4), and what is wrong with a call the host makes rather than in the function it calls (§10.4).

A load reads the bundle whole: every field read and judged against its shapes, its disjunctions decided (§3.4) — **a load's values include its decided disjunctions** — and what can make a value ⊥ judged with them: a claim that contains itself, a field a closed shape refuses, an annotation with nothing to describe. It reports what that reading finds.

**Verification** reports everything a load finds, until a budget stops it (§11) — in the claims, and in shapes that nothing uses, so a broken definition is caught by its author rather than by whoever first writes against it: what reading found, and what only reports, which changes no value — a demand left unanswered (§4.3), and a read of a disjunction a meet left two defaults (`ambiguous-default`, §3.4). Only a verified load is known clean. A host verifies a document where it takes it in, from an author or from elsewhere, and a load it has verified reads the same values as before, and has spent what it spent (§11).

**A fault is its code, its path and its terms.** Its terms are the values that disagree, each where it is written: a value's own text, not that of a reference that reads it. Its path is the field where its terms came together:

- for a claim's field, where the claim is written, however many fields read it or meet it;
- for a fault in what a shape gives as it is written, reading nothing of the claim it is given to, the definition's own path, whatever reads or composes it;
- for a comprehension's body, a fault that reads nothing of its round, its first round, and one that reads the round's element, each round;
- for a list's tail, the tail;
- for a cycle, the path §3.2 and §3.5 give it, and for a claim's disjunction left undecided, the first of its fields in field order (§3.4);
- for a claim no field holds, each read of it (§3.5).

A load reports each fault once. So one field reached by many paths is one fault, and two fields whose meets bring the same values together are two: with `#closed: {}`, `a: #closed & { r: 1 }` and `b: a & { s: 2 }`, `r` is refused at `a.r` alone, and `s` at `b.s`; with `#R: { c: 10min }` and `#S: #R & { c: #R }`, `x: #S & {}` reports the conflict at `#S.c` alone; and `[each n in [1, 2]: n * "s"]` reports two faults where `[each n in [1, 2]: "a" & 1]` reports one.

**Which faults a load reports.** A field's **operands** are what reaches it (§3.3): what each literal writes for it — at the root one fragment's entry, and below it the entry of each struct or sequence literal that holds it — each value met into it by name, and what each shape and each key rule gives it. An operand's **terms** are the values it joins with `&`. A field reports:

- **what is wrong in each operand**: what reading each of its terms finds, in every arm of a disjunction, and the first conflict among its terms. Where the field has other operands, what they could still settle is the field's, not the operand's: a demand, a field a closed shape refuses, keys left unordered (§3.7), and an arm a closed shape or a demand drops;
- **the first conflict between its operands**.

**The first conflict** among values that meet — a field's operands, or one operand's terms — is the first of their meets to come to ⊥, in the meet's order (§3.3): the shapes composed, then the claims co-authored, each in load order and, within a fragment, in written order, a disjunction met arm by arm where it is reached (§3.4), and then the claims conformed to the composition. Where one of them is ⊥ by itself — a term that reading finds ⊥, or an operand whose terms meet to ⊥ — only those before it in load order and written order meet, and none after it meets anything.

**A ⊥ reports nothing more.** What reads a field that is ⊥ is ⊥, with no error of its own (§3.5). Where a field is ⊥, each of its operands is read by itself, and a name only another operand binds, written or generated, is ⊥ there, with no error of its own. A field that is ⊥ — its operands of different kinds, say — has no fields, so nothing is said of what its operands write for one of them together: with `#A: { b: 13 }`, `#A: { b: 14 }` and `#A: 1` in three fragments, or `#A: { b: 13 } & { b: 14 } & 1` in one, `#A` reports the struct against the 1 alone. What is wrong inside each struct or sequence a claim writes for it is still said — a field the field's shapes refuse, a value they refuse in one of its fields — each read by itself and conformed to those shapes, to the arms of a disjunction among them that admit it, and read alone where no arm does; but no demand is said, since a field that is ⊥ demands nothing. An arm of a claim's disjunction is not read so, since a refusal only drops an arm (§3.4), and a container a shape or a constraint refuses by its kind is read no further (§7.4).

**Only a conflict an arm's own meet introduces refutes the arm** (§3.4). An arm that holds a ⊥ said already, written so or met with one, makes its disjunction ⊥ where it is read, as a malformed arm does, and is not dropped for a demand it leaves unanswered: `{ p: 1 & "s" } | *2` reports the conflict and reads as ⊥, not as `2`.

So with `#site: { port: #int }`, `site: "s"` in one fragment and `site: #site & { prot: 1 }` in a later one report the conflict and `prot` (`field-not-allowed`), and no `port` missing; with `#tray: { lid?: {} }`, `oven: { lid: { colour: "red" } }` in one fragment and `oven: #tray & { lid: 1 }` in a later one report the conflict and `colour`, which `#tray`'s `lid` refuses; `x: 1 & 2` and `x: 3 & 4` in two fragments report two conflicts, and `x: 1 & 2 & 3 & 4` one; `x: (1 | 5..9) & 3` beside `x: 4` reports that no arm survives (`no-disjunct`), and `x: (1 | 5..9) & 3 & 4`, one operand, the conflict of its claims; and with `#B: {}` and `y: 1 & 2`, `z: #B & "t"` reports its conflict beside a `z: y.a` in another fragment, in either order, while `z: y.a & #B & "t"`, one operand, is ⊥ at its read of `y` and says nothing more.

> *Why:* an operand is what one author wrote, and what is wrong in it is theirs to fix, whatever else meets it; a shape is a contract each claim answers to. What the operands find among themselves has one cause worth saying, the first; the rest are its echoes.

**Each field is its own.** A meet reports every field that conflicts and every field it refuses, once each, and one field's conflict hides none of its siblings', nor any field its container lacks:

```treadle
#info: { name: #string, age: #int }
ada:   #info & { nmae: "Ada", age: "x" }
// field-not-allowed at nmae, type-mismatch at age, and missing-required for name
```

What a claim writes in a field a closed shape refuses is read as any operand is, reading its siblings as its literal writes them: with `#s: { b: 2 }`, `#s & { b: 2, n: { m?: 1 } }` reports `n` (`field-not-allowed`) and `m?` (`vocabulary-in-claim`), and with `#t: { b?: 1 }`, `#t & { c: a + 1, a: { c: 1 } }` reports `c` and `a` and the `+` that cannot add a struct (`type-mismatch`). Nor does a disjunction that admits a claim by none of its arms hide the claim's own faults, where an arm reads the claim (§7.4): with `#B: "s"` and `#C: null | "t" | { a?: 2 }`, `y: #C & { a: #B & { k: "s" }, b: {} }` reports `no-disjunct`, and the claim's own `conflict` at `y.a`.

And by these rules:

- **What an edit replaces** is read as the field's value before the edit, and what that finds is said (§9), generated fields included, whatever the replacement's own faults; like everything, it reads the replacement.
- **A computed key that is ⊥**, or a key rule's test that is ⊥, writes no field and makes no rule, and nothing of its entry's value is reported: ``#s: { pattern`(`: #in }`` reports the pattern's `pattern-syntax` alone.
- **A comprehension whose source is ⊥, or whose guard is ⊥ in any round,** generates nothing: its container holds what its other entries write, as with a comprehension that iterates nothing, and a name the comprehension could give is ⊥ wherever a lookup asks it for one, with no error of its own. An `each` whose source is ⊥, or whose guard is ⊥ in any round, makes its list ⊥. So `c: { a: 1, for k, v in nope { (k): v } }` reports `nope` (`unknown-name`) and is `{ a: 1 }`, and `y: k` beside `for i in nope { (i): 1 }` at a fragment's root is ⊥ with no error of its own.
- **A call of a function that is ⊥** is ⊥, with no error of the call's own.

**Where an error points** is each implementation's own, and is best where the fault was introduced: the claim's term, where a claim and a shape disagree, whichever side of `&` and whichever fragment brings the shape; the later of two terms that conflict; for a demand left unanswered, the last claim in load order to write the container it is missing from (§4.3); the edit, for what an edit causes (§9); the read, for a claim no field holds (§3.5) and for a claim's name a definition reads where a contract reads the definition (§10.3); the contract, for an answer it refuses (§10.3); the document's call, for what the standard library's text raises (§12.5); and the annotation, for a `@schema` that fails its check (§12.4).

**A syntax error is reported once.** A malformed entry is judged by these rules:

- **Where an entry is malformed.** An entry, a list item or a list's tail is malformed where its text leaves the grammar (Appendix A) or holds text the lexer refuses: a character (§2.1); an escape, an unclosed string, a digit separator, an exponent or another base (§2.5). A doc comment is part of the text of the entry it attaches to, and a `//` comment part of no entry's, so a character refused in a `//` comment is reported and malforms nothing. A fragment's root entry is malformed where the text it holds nests past `depth` (§11).
- **One error each.** A malformed entry reports its first error and no other, whatever its kind — a character or literal the lexer refuses, the grammar's, nesting past `depth`, or a reserved name (§2.3). The first is the earliest place the text leaves the grammar: a refused character at that character, the grammar's error at the token where it is found. Text after it is not read, so it does not count towards `depth`.
- **Where reading resumes.** The lexer reads on past what it refuses. Where the text leaves the grammar, the parser resumes at the next entry or item: after the next separator at the same bracket depth, or at the bracket that closes that depth. A bracket the skipped text opens counts, so a stray `{` takes the rest of its container with it. A dangling operator (§2.6) takes the line after it with it.
- **Nothing of it is evaluated.** Nothing read of a malformed entry is evaluated: the field or item it writes is ⊥, and whatever reads that is ⊥ with no error of its own, in any fragment. The text after its error writes nothing, so a name only that text holds is unknown, and an edit replaces what it writes as it replaces any value (§9), so a replacement that lacks its name has no field of that name. So `a: 1 + "x" 5` reports `syntax` and nothing more, `name value` beside `b: name + 1` reports `syntax` alone, and `use B (a)` reports `syntax` and resolves nothing. A malformed entry is never a contribution beside a well-formed entry of its name (§2.2), and fixes no place for a field of its name (§3.7): with `y: { a q, c: 1, for k in ["a"] { (k): 2 } }`, `y` is `{ c: 1, a: 2 }`. An entry whose value holds a malformed entry is not itself malformed, and meets the other entries of its name as any entry does. A struct or a sequence whose every entry is malformed is ⊥ as such an entry's field is, so with `#s: { x?: #int }`, `#s & { x: { @#a: 1 } }` reports `syntax` alone; a comprehension is no malformed entry, whatever its template holds, so one whose template writes only malformed entries leaves its container empty, as one that iterates nothing does. A list with a malformed item is ⊥ as that item is, so indexing it reports nothing more; and a list whose tail is ⊥, malformed or not, is ⊥ as its tail is, so `#x: ([...#int] & [...#string]) & [mix: 1]` reports the tails' `type-mismatch` and nothing more, in one chain or across fragments.
- **No shape judges it.** A closed shape does not refuse the field a malformed entry writes, and no arm of a disjunction is refuted by it. It writes the field its key names, as ⊥, and a reserved or computed key names none, so its entry writes nothing (§2.2): with `#r: { name: #string, age?: #int }`, `#r & { name "Ada", age: 3 }` reports `syntax` alone, and `#r & { nme "Ada", age: 3 }` reports `syntax` and `name` missing. It is no operand of its field's meet: the field is ⊥, and its other operands meet without it. In a shape, a malformed entry demands nothing, and the claims the shape judges report nothing of it: an arm that holds a malformed entry, written in it or in a definition it names, is a malformed arm, and makes its disjunction ⊥ where it is read; and a malformed entry in a conditional requirement's body excuses its own demand and no other, so a demand the shape makes besides is reported, once.

An error's code and its path — for an error in a source text, its fragment — are normative, and so is which faults a load reports, each once. Its place, the notes it carries and its message's wording are each implementation's own, but for the phrase a refused pattern's message contains (§13).

### 12.3 Reflection

A host can read a document's vocabulary back as data:

- each definition, the root's and each one written inside a container, once, at the path it is written at (§12.2), and a value that is one by that path: `#course` written in `menu` is `menu.#course`, and `#i` written in `#o` is `#o.#i`, however many containers `#o` is met into (§4.1);
- each shape's fields and whether each is required, their doc comments and annotations, and its key rules and conditional requirements;
- each axis, with a measure's units, in the order it declares them, and their sizes, or a facet's keys, or the pattern they match;
- the oracles' contracts.

A value written against one definition alone (§4.5) reflects as that definition, by its path, where it admits what the definition admits, whatever annotations say of it, since they constrain nothing (§4.4); what they say that the definition's do not is beside it, as an open struct of the fields they describe, each optional. So `name?: #label & { abbrev?: { @prominence: "advanced" } }` is `#label`, and `#label & { full: #string }` is a struct of its own. A union holds by its path each definition it is written with, a union among them where the union holds all its arms, together, in their order and with their defaults, the longest first: with `#portion: #number & 0..1`, `(~duration | #portion)` has two arms, a measure and `#portion`, while `("s" | "m" | #int)` holds no `#size: "s" | "m"`, which it is not written with. A definition that names another, `#space: #length`, is a definition of its own: what is written with it reflects as `#space`, a union's arm among them, and `#space` itself reflects as `#length` does.

From the loaded value it reads what export leaves behind: the annotations a claim carries, and a struct's provenance (§4.5), which leads from a claim to the shapes it was written against. An annotation whose value is a shape, or ⊥, has no value to give, and reflects as none.

A definition that is ⊥ admits no value, and reflects as unknown, whatever kind its text writes: `#ring: [...#ring] & [...#int]` is no list a host could fill. A load a budget stopped reflects nothing: no definition, contract, axis or annotation, whatever it had read before it stopped (§11).

Reflection is what lets a host generate its own types from a schema, build a form from one, convert a quantity to a unit of its choosing (§6.2), or generate a `$` contract from the oracles it provides (§10.3).

### 12.4 Schemas and the container form

A bundle may carry its schema, as ordinary fragments, or leave it to the receiving host, which has its own copy, as it has the standard library. Either way it says what it is, as an **annotation on its root**:

```treadle
@schema: { id: "example.recipe", version: 1 }
```

An annotation describes the container it is written in (§4.4), and that is what this is: a fact *about* the bundle, not a field of it. So it takes no name away from the document — a bundle may still have a field of its own called `schema` — and it does not cross on export (§12.1); a host reads it by reflection (§12.3). It is the bundle's own: a bundle it `use`s keeps its `@schema` to itself (§2.8), so a bundle that writes none has none to read, whatever it uses.

The schema has an `id`, written `vendor.kind`, and is read at a `version`: an *integer*, and a compatibility generation rather than a release number — it moves when what a reader must understand moves, and not for a change every reader of the last one can already read. An implementation provides the **schema check** as a function. Given the schema the host reads — its id, a string, and its version, an integer — it reports one error (`schema-mismatch`), for the first mismatch it finds, when:

- the bundle has no `@schema` to read: it writes none, or a budget stopped its load, so the bundle's value is ⊥ (§11);
- its `@schema` is ⊥, or not a struct holding `id` and `version`; or
- its `id` is not that string, or its `version` not that integer — each read as export reads it, its default taken (§3.4, §12.1), and compared as the meet compares (§3.3), so `version: 1.0` does not match `1`, and `version: *1 | 2` does.

Where there is no `@schema` to read, the mismatch has no place (§12.2), unless the bundle writes `schema` as a field, which is then the place: `schema: { id: "example.recipe", version: 1 }`, with no `@schema`, is reported at that field. Any other mismatch is reported at the annotation, in the first fragment that writes it where several do.

**The container form.** A bundle in the directory form (§2.7) may travel as a ZIP of that directory. The two are *one* bundle: its fragments are the same files, named the same way, and they load in the same order either way — the order of their names that §2.7 gives, by UTF-16 code unit, never the order an archive happens to hold them in. An archive may begin with an uncompressed `mimetype` entry, so that what it is can be read without unpacking it; a directory needs none, and a `mimetype` entry is never a fragment, since it is no `*.treadle` file. A directory in the archive that is a bundle's own is a bundle of its own there, as in the directory (§2.7), so one archive carries a document and every document nested in it. What the container is called is the host's to say.

### 12.5 The standard library

The standard library is four ordinary fragments — `types`, `math`, `measures` and `device` — written in treadle but for the functions `ln`, `log10`, `exp` and `exact` (§5.4), and `sum` and `fold` (§7.5, Appendix B). A host loads it ahead of a document's own fragments (§2.7), its fragments in the order Appendix B gives them, or loads its own instead, which has those six functions only if the host builds them into its `math`. A bundle whose fragments are, by name, exactly the library's four, and no other, loads as it is, with nothing ahead of it.

The library's text is the language's. A fragment is the library's where its name and its text are both those of one of the library's fragments, which each load decides for itself; it is read and checked under the default budgets (§11), and an error its text raises from what a document hands it is reported at the document's call (§12.2). A document's own fragment may be named `types` or `math` as well, and is a fragment of its own: an error placed in either names it by that shared name, and its line tells the two apart.

**The library's functions live in one struct, `math`**, a field like any a document writes, so they take no name a document might want for its own: `max: 10` is an ordinary field, and inside `{ min: 0, max: 100, lo: math.max(min, 10) }` the fields `min` and `max` hide nothing the document needs. Its fields are the functions Appendix B writes, in that order, and then the built-ins, in the order `ln`, `log10`, `exp`, `exact`, `sum` and `fold`, which is the order a comprehension iterates them in (§7.2). A document's own `math` meets the library's as any field does: a struct adds its fields, and a field of a name `math` already has meets that function (§7.1). An edit replaces `math`, or one of its functions (`math: { max = min }`), as it replaces any earlier fragment's value (§9). The library's `math` exports nothing, having only functions (§12.1).

### 12.6 What the host hands in

A host hands an implementation its fragments and its oracles' answers, read by these rules:

- **Fragments**, named, in load order (§2.7). An implementation provides the directory form as functions: a path's fragment name, a bundle's load order, and the bundles a tree of files holds, each with its fragments.
- **Constants** at load, each run's **answers**, and the **arguments** of a call the host makes (§10.4), as plain host data — maps with string keys, lists, strings, numbers, booleans and null — each checked against the contract that names it, where one does (§10.2, §10.3). A map is a struct, its fields in the map's own order: a JVM `Map`, or a JavaScript `Map` or plain object. A list is a list, its items in the host's order, whose positions are its meaning (§2.4): a JVM `List` or array, or a JavaScript array. A host value with no treadle meaning — a number that is not finite, a string holding a lone surrogate, which no treadle text can write (§2.5), a set, which orders nothing — is ⊥ (`type-mismatch`), and so is an object that contains itself, where it returns to itself; each is reported at the contract that names it (§10.3), or, where none does, where the document reads it. A host object reached twice, as one that two fields share, is one value.
- **Functions**, which the host answers (§10.2). Each takes its arguments as export carries them (§12.1) but for an instant, which it takes as the implementation's instant — a JVM `Instant`, a JavaScript `Date` — and gives its answer by these rules.
- **Tags**, each a name and its parser, given to a load, whose runs read them too (§8.1).
- **Values a load gave** — a field's value, a function — handed to another load or run as a constant or an answer. Each is read as it is, neither copied nor evaluated again: what in it reads an oracle reads the run that evaluates it, and an error that arises in it is said of the fragment of the load it came from, by its name (§12.2). So many loads can share one evaluation of a large table.
- **Numbers** are read as they say: a JVM integer type, from `Byte` to `Long`, a `BigInteger`, or a JavaScript `bigint`, is an `#int`; a JVM `BigDecimal` is the exact number it writes, so `0.5` is `1/2`; and a JVM `Double` or `Float` is a `#float`. A number that cannot say whether it is exact — a JavaScript `number` — is a float when it has a fraction, or when its contract admits a `#float` and no exact number, as `#float | #string` does. Otherwise it is exact: with `$site: { port: #int }` or `{ port: #number }`, or with no contract, a JavaScript `81` makes `$site.port / 2` `81/2`. An exact number is held to `numberBits` (§11) as one a document writes is, so one past it stops the load, or the run, that reads it (`budget-number-bits`), as a literal past it does. A host makes an exact number no host number writes, such as `1/3`, with a function an implementation provides, from an integer numerator and denominator: it is the fraction in lowest terms, ⊥ for a zero denominator (`out-of-range`), and held to `numberBits` as any exact number is.
- **Instants, tags' values and quantities.** An instant's plain form is the platform's own — a JVM `Instant`, a JavaScript `Date` — or one an implementation's function makes from its milliseconds, and it counts whole milliseconds (§8.3). Made from a number that is not whole or not finite, it is ⊥ (`type-mismatch`), and from one past the instants' range, ⊥ (`out-of-range`), each reported at the contract that names it (§10.3), or, where none does, where the document reads it. A colour, a value of a host's tag and a quantity have no plain form: a host makes a colour with a function an implementation provides, from text a colour's payload may be, ⊥ (`type-mismatch`) where it is none (§8.4); a value of its own tag with one from the tag and the canonical text its parser gives (§8.1); and a quantity with one from a number and a unit a measure of the load declares (§6.2).

**A ⊥ the host made is said as plain data's is.** One a host value holds, or one an implementation's function made for the host, is reported at the contract that names it, or, where none does, where a load or a run reads it, led by its path from the constant or the answer, as in `$site.port: …`. Only a ⊥ another load or run gave is said already (above).

**A host's meet** of two values — each a loaded value or one the host built — is the `&` a document would write, read in the load's context. It says nothing the load has said (§12.2), and a value met with a shape it was written against is that value, unchanged. What it leaves undecided is decided as when a load is whole (§3.4), and it spends budgets of its own, as large as the load's and counted afresh. An error it finds is said where the term that introduces it was written (§12.2), or at no place where the host built it, and a demand the met value leaves unanswered is said where the claim that writes its container was written, as a load says it.

## 13. Conformance

An implementation conforms when it meets every requirement of this specification, in the version it states it implements, and loads the standard library (Appendix B) without an error. That version's **conformance suite** is the check: a conforming implementation agrees with every case of it.

- **`patterns.tsv`** gives, for each of many patterns and subjects, whether the pattern matches the subject, does not match it, or is refused (§8.2), and for a refusal, a phrase the error's message must contain.
- **`documents/`** holds whole documents, each a bundle in the directory form, loaded as §12.5 has a host load it, with the standard library ahead of it unless its fragments are, by name, exactly the library's four, beside what it must come to: the value it exports (§12.1), and every error its verification reports and no more, each by its code and its path, or, for an error in a source text, its fragment (§12.2); and the same for each run it lists (§10.4), and for the schema check where it gives the host's schema (§12.4). A case may also state what the bundle must *reflect* (§12.3) — its axes with their units and sizes, its oracles' contracts, and what its shapes declare, demand and are annotated with — naming the axes, oracles and definitions it is about. The cases are grouped by the section whose rule each pins; the README's and the tutorial's examples have groups of their own.

What conformance does not require is what no two implementations can be held to in common: an error's wording, the place it points at and the notes it carries (§12.2); provenance (§4.5), which a host reads from the loaded value rather than from the export; and how any of these reaches a host, each implementation's API being its own.

A load with errors exports a value too: what §12.1 gives of the value §12.2 leaves, every field that is ⊥ left out. What a partial document is worth is the host's decision, but a case may state that value beside its errors, and is then held to both; one that states none is judged by its errors alone. A load or a run whose evaluation exhausts a budget is judged by that error alone, its value being ⊥ (§11).

The suite gives a case's constants and answers as JSON, which cannot say whether a number is exact and has no instant, tag's value or quantity, so its runners hand them over by four conventions:

- a number written with a fraction or an exponent is a float, the double nearest it, so `1e400` is infinity, which has no treadle meaning (§12.6); any other is read as §12.6 reads a JavaScript `number`, which cannot say whether it is exact either;
- a number where its contract asks for `#instant`, admitting an instant and no number, is that instant's POSIX milliseconds;
- a string where its contract asks for a tag's type, `#color` or a host's, admitting that tag's values and no string, is the value it writes, read as a payload of the tag is (§8.1, §8.4);
- `{ "value": n, "unit": "u" }` where its contract asks for a measure, admitting its quantities and no struct, is the quantity `n` in the unit `u`, as a quantity exports (§12.1).

A case gives a host's tag (§8.1) as a table of the payloads its parser reads, each beside the canonical text it gives, and a payload the table does not list has none.

The suite's own README describes its format.

## 14. Open problems

What this specification leaves undecided, each marked **Open** where it arises:

1. **Reserved forms** (§2.6, §2.8) — what `.name`, with nothing before it, and `use B (a, b)`, importing only the named declarations, are to mean.
2. **Scientific notation** (§5.2) — whether inexact numbers may be written with an exponent.
3. **Converting to a chosen unit** (§6.2) — a form that converts a quantity to a unit a document chooses, and a level to a linear unit.
4. **Parameterized shapes** (§6.3) — one form, `#faceted<#number>`, for "a map from locale to numbers" and every type like it.
5. **Absent or unstated at a facet key** (§6.4) — "no abbreviation" and "not translated" look the same.
6. **Functions on strings and lists** (§7.4) — whether the language gives a list's length, order or slice, and a string's length, case or split, and in what form: operators, or functions of the standard library, each costed against the budgets (§11). A list's sum and a fold are given (§7.5).
7. **Deletion** (§9) — how an edit removes a field: `name = _` leaves one that holds no data.
8. **Formulas in a schema** (§10.4) — how a shape says that a field may, or must not, be a formula.
9. **Budget accounting** (§11) — whether the specification fixes what counts as one step, one pattern step, one instruction of a compiled pattern and one field, the order a load first reads its definitions and fields in, and how many arguments a call may hand a host's function.

---

## Appendix A. Grammar

The syntax of a document, in the notation of §1.2. The pattern language (§8.2), the instant payload (§8.3) and the colour payload (§8.4) are given where they are specified.

### A.1 Lexical grammar

```
newline        = [ "\r" ] "\n" .                    (* a token: it separates entries *)
whitespace     = " " | "\t" | "\r" | "\u00A0" | "\u3000" .
                                                    (* NBSP and the ideographic space; a "\r"
                                                       before "\n" is the newline's *)
line_comment   = "//" { any_char_but_newline } .    (* ignored *)
doc_comment    = "///" { any_char_but_newline } .   (* a token: attaches to the next entry *)

identifier     = name_start { name_char } .        (* NFC-normalized (§2.1) *)
name_start     = name_char_but_ascii_digit .
name_char      = any_char_but_treadles_own .       (* §2.1 lists treadle's own characters; a
                                                      variation selector after a name_char is one *)

number         = digits [ "." digits ] .           (* no point: an exact #int; a point: a #float *)
digits         = digit { digit | "_" } .           (* "_" only between two digits; a "_" after the
                                                      digits is still the number's: 5_x is 5_, an
                                                      error, in the unit x *)
digit          = "0" … "9" .                       (* ASCII only *)
hex            = digit | "A" … "F" | "a" … "f" .
unit_number    = number { whitespace } unit .      (* on the number's line: 90s, 90 km/h, 2斤, 40% *)
unit           = unit_product [ "/" unit_product ] .
unit_product   = unit_power { "·" unit_power } .
unit_power     = unit_name [ superscript ] .
unit_name      = unit_char { unit_char } .         (* "·" ends one *)
unit_char      = name_char | ascii_punctuation .   (* punctuation only where the grammar does not
                                                      read it after the number (§2.5) *)
superscript    = [ "⁻" ] sup_digit { sup_digit } .  (* in a unit, not zero *)
sup_digit      = "⁰" | "¹" | "²" | "³" | "⁴" | "⁵" | "⁶" | "⁷" | "⁸" | "⁹" .

string_lit     = `"` { str_char | escape | interpolation } `"` .
key_string     = `"` { str_char | escape } `"` .   (* a quoted key does not interpolate: a "${"
                                                      in it is an error *)
str_char       = any_char_but_newline_quote_or_backslash .
escape         = `\` ( "n" | "t" | "r" | "b" | "f" | `"` | `\` | "$" | "/" )
               | `\u` hex hex hex hex              (* a UTF-16 code unit: two may write a pair,
                                                      and one left alone is an error *)
               | `\u{` hex { hex } `}` .           (* a code point, not a surrogate: one to six
                                                      hex digits, at most 10FFFF *)
interpolation  = "${" Expression "}" .             (* only "${" opens one, and a lone "$" is
                                                      itself; it closes on the line it opens on *)
multistring    = `"""` { any_char } `"""` .        (* raw; §2.5 gives its text *)

tagged_lit     = tag "`" { tag_char | interpolation | esc_backtick | esc_interp } "`" .
tag            = identifier .                      (* glued to "`": "pattern", "instant", "color" or a host's *)
tag_char       = any_char_but_backtick .           (* raw, and a payload may cross lines *)
esc_backtick   = "\`" .                            (* a "\" before "`" always escapes it, so a
                                                      payload cannot end in "\" *)
esc_interp     = "\${" .
pattern_lit    = "pattern" "`" { tag_char | interpolation | esc_backtick | esc_interp } "`" .
```

Whitespace (§2.1) separates tokens and is otherwise ignored. Consecutive newlines are one `newline` token, and a trailing newline is none.

### A.2 Syntactic grammar

```
Fragment       = { sep } [ RootEntry { sep { sep } RootEntry } { sep } ] .
Struct         = "{" { sep } [ Entry { sep { sep } Entry } { sep } ] "}" .
Sequence       = "[" { sep } SeqEntry { sep { sep } SeqEntry } { sep } "]" .
Template       = "{" { sep } [ TemplateEntry { sep { sep } TemplateEntry } { sep } ] "}" .
List           = "[" { sep } [ ListItems ] { sep } "]" .
ListItems      = ( Item { sep { sep } Item } [ sep { sep } Tail ] ) | Tail .
Item           = Expression | Each .
Each           = "each" identifier [ "," identifier ] "in" Expression [ "if" Expression ]
                 ":" Expression .                         (* §7.2 *)
Tail           = "..." Expression .                       (* in a shape *)
sep            = newline | "," .

Entry          = Docs ( Field | Annotation | Definition | FuncField | KeyRule
                      | ConditionalRequirement | Comprehension | IfEntry ) .
RootEntry      = Entry | Docs ( Axis | OracleContract | Import ) .
SeqEntry       = Docs ( Field | Annotation | KeyRule | Comprehension | IfEntry ) .
TemplateEntry  = Docs ( Field | FuncField | Comprehension | IfEntry ) .
                                                          (* no FuncField in a Sequence, §7.2 *)
Docs           = { doc_comment [ newline ] } .

Field          = FieldName FieldValue .
FieldName      = identifier | key_string | "(" Expression ")" | Path .
Path           = PathPrefix ( identifier | key_string ) . (* its nesting written out (§2.3) *)
PathPrefix     = [ "#" | "@" ] ( identifier | key_string ) "." { ( identifier | key_string ) "." } .
FieldValue     = [ "?" ] ":" Expression                   (* "?": optional, in a shape *)
               | "=" Expression .                         (* an edit *)
Annotation     = "@" identifier FieldValue .
Definition     = "#" identifier ":" Expression .          (* never "?:" or "=" *)
FuncField      = [ PathPrefix ] identifier "(" [ identifier { "," identifier } ] ")" ( ":" | "=" ) Expression .
                                                          (* "=": an edit *)
KeyRule        = ( "_" | [ "!" ] pattern_lit ) ":" Expression .
                                                          (* in a shape *)
ConditionalRequirement = "?" identifier ":" Struct .      (* in a shape *)
Comprehension  = "for" identifier [ "," identifier ] "in" Expression [ "if" Expression ] Template .
IfEntry        = "if" Expression Template .
Axis           = "~" identifier ":" Expression .          (* by its value, §6; never "?:" or "=" *)
OracleContract = "$" identifier ":" Expression .          (* any shape; never "?:" or "=" *)
Import         = "use" ( identifier | key_string ) [ "(" identifier { "," identifier } ")" ] .
                                                          (* the named form is reserved; the
                                                             quoted name does not interpolate *)

Expression     = Disjunction [ "?" Expression ":" Expression ] .
Disjunction    = Meet | Arm "|" Arm { "|" Arm } .
Arm            = Meet | "*" Unary .                       (* "*": the default (§3.4) *)
Meet           = LogicalOr { "&" LogicalOr } .
LogicalOr      = LogicalAnd { "||" LogicalAnd } .
LogicalAnd     = Equality { "&&" Equality } .
Equality       = Relational { ( "==" | "!=" ) Relational } .
Relational     = Range { ( "<" | ">" | "<=" | ">=" ) Range } .
Range          = Additive [ ".." [ Sum ] ] | ".." Sum .
                                                          (* one "..": it does not chain; a bound
                                                             left out is open (§5.3) *)
Additive       = Multiplicative { ( "+" | "-" ) Product } .
Multiplicative = Unary { ( "*" | "/" | "%" ) Signless } .
Unary          = "-" Unary | Signless .
Signless       = "!" Unary | Power .                      (* the operand after "..", "+", "-", "*",
                                                             "/", "%" or "^" begins with no sign:
                                                             40 + (-3), 10^(-3) (§2.6) *)
Power          = Postfix [ "^" Signless ] .               (* right-associative, and tighter than a
                                                             prefix: 2^3^2 is 2^9, -2^2 is -4 *)
Sum            = Product { ( "+" | "-" ) Product } .      (* an Additive with no sign first *)
Product        = Signless { ( "*" | "/" | "%" ) Signless } .
Postfix        = Primary { "." ( identifier | key_string )
                         | "(" [ Expression { "," Expression } ] ")"
                         | "[" Expression "]"             (* after any Primary: [1, 2][0] is 1 *)
                         | superscript } .                (* directly after, no space: x², 10⁻³ *)
Primary        = number | unit_number | string_lit | multistring | tagged_lit
               | Reference | AxisType | Struct | Sequence | List
               | "(" Expression ")" .
Reference      = [ "#" | "$" ] identifier .
AxisType       = "~" identifier .                         (* a measure as a type (§6.2); an axis
                                                             in a computed key (§6.3); before ".",
                                                             the axis whose key is read:
                                                             ~pressure.mmHg (§6.1) *)
```

**Where the grammar alone does not decide**, the section cited does:

- whether a `[` opens a Sequence or a List: its first entry, past doc comments (§2.4);
- whether `for`, `in`, `if`, `each` or `use` is a keyword or a name, and which keys `_`, `true`, `false` and `null` may be (§2.3);
- where a newline ends an expression, and an operator left dangling by it (§2.6);
- whether a bound follows a `..`: one does where the token after it can begin an operand (§2.6);
- what after a number is its unit, and where it ends — an operator is the grammar's where an operand of it follows, a `/` or `·` directly followed by a unit name continues the unit, a superscript directly after it is its power, and a space or a line end ends it — and which numbers are an exponent or another base (§2.5);
- whether an entry with a computed key is a Field or a KeyRule (§2.3), and whether an Axis declares a measure, declares a facet or selects a key (§6.1): by what its expression yields.

## Appendix B. The standard library

Four fragments, written in treadle but for six functions built in: `math.ln`, `math.log10`, `math.exp` and `math.exact` (§5.4), and `math.sum` and `math.fold` (§7.5). An implementation ships them, so every host has them; §12.5 says how a host loads them.

**`types`** — basic vocabulary, and the standard facets. A locale tag is BCP 47 in its canonical case: a language, then optionally a script, a region and variants:

```treadle
// The standard library: types and the standard facets (SPEC Appendix B).

/// The type of a condition (SPEC §7.3).
#bool: true | false

/// Any number, exact or a float (SPEC §5.1).
#number: #int | #rational | #float

/// One string, or one per locale.
#text: #string | { (#localeTag): #string }

/// A picture: a drawing, its SVG markup written inline; bytes stored by their content hash, with their media type; or a file beside the bundle.
#image: { drawing: #string } | { hash: #string, mime: #string } | { file: #string }

/// A label at three sizes, each optional, its icon text or a picture; which a reader sees is the host's choice (SPEC §6.4).
#label: { full?: #text, abbrev?: #text, icon?: #text | #image }

/// A BCP 47 language tag — language, script, region and variants — in its canonical case, so `en-us` is refused rather than read as a second English.
#localeTag: pattern`[a-z]{2,3}(-[A-Z][a-z]{3})?(-([A-Z]{2}|[0-9]{3}))?(-([a-z0-9]{5,8}|[0-9][a-z0-9]{3}))*`

/// A value's sizes; declared first, so it nests outside `~locale` (SPEC §6.4).
~size: ["full", "abbrev", "icon"]

/// A value's locales, by their tags.
~locale: #localeTag
```

**`math`** — functions over numbers, built from arithmetic, comparison and the ternary, in one struct:

```treadle
// The standard library: math (SPEC Appendix B).

/// The standard library's functions; `ln`, `log10`, `exp`, `exact`, `sum` and `fold` are built in (SPEC §5.4, §7.5).
math: {
  /// `x` without its sign, a number or a quantity.
  abs(x): x < -x ? -x : x
  /// The lesser of `a` and `b`.
  min(a, b): a < b ? a : b
  /// The greater of `a` and `b`.
  max(a, b): a < b ? b : a
  /// `x` held between `low` and `high`.
  clamp(x, low, high): min(max(x, low), high)
  /// The greatest whole number not above `x`; a float for a float.
  floor(x): x % 1 == 0 ? x : (x < 0 ? x - (x % 1) - 1 : x - (x % 1))
  /// The least whole number not below `x`; a float for a float.
  ceil(x): -floor(-x)
  /// `a / b` rounded down to a whole number.
  floorDiv(a, b): floor(a / b)
}
```

`abs`, `min`, `max` and `clamp` take quantities as they take numbers, and `floorDiv` two of one dimension. `floor` and `ceil` keep their argument's exactness: a float in, a float out, so a float's floor is an `#int` only once `exact` has made it exact (§5.4).

**`measures`** — the units of nineteen measures, ten of them derived (§6.2), every size exact but the radian's:

```treadle
// The standard library: measures (SPEC Appendix B). Every size is exact but the radian's.

/// A span of time; an instant is a point in it (SPEC §8.3).
~duration: { ns: 1/1_000_000, μs: 1/1000, ms: 1, s: 1000, min: 60s, h: 60min, d: 24h, wk: 7d }

/// Length; the international inch is exactly 2.54 cm.
~length: {
  nm: 1/1_000_000_000, μm: 1/1_000_000, mm: 1/1000, cm: 1/100, m: 1, km: 1000
  in: 127/5000, ft: 12in, yd: 3ft, mi: 5280ft, nmi: 1852
}

/// Mass; the international pound is exactly 453.59237 g.
~mass: { mg: 1/1000, g: 1, kg: 1000, t: 1_000_000, lb: 45359237/100000, oz: 1lb / 16 }

/// Temperature; `°C` and `°F` are points on scales with zeros of their own (SPEC §6.2).
~temperature: { K: 1, °C: { step: 1, zero: 27315/100 }, °F: { step: 5/9, zero: 45967/180 } }

/// Angle, in degrees.
~angle: { °: 1, turn: 360°, rad: 57.29577951308232 }

/// Digital information, in decimal and binary multiples of the byte.
~data: {
  bit: 1/8, B: 1, kB: 1000B, MB: 1000kB, GB: 1000MB, TB: 1000GB
  KiB: 1024B, MiB: 1024KiB, GiB: 1024MiB, TiB: 1024GiB
}

/// Electric current.
~current: { A: 1, mA: 1/1000 }

/// A ratio, kept apart from bare numbers; `%` and `pct` are each a hundredth.
~ratio: { "%": 1/100, pct: 1/100 }

// Derived: each names a dimension of the measures above, and gives it units (SPEC §6.2).

/// Length squared.
~area: { ha: 10_000m², ac: 4840yd² }

/// Length cubed; `L` is the litre's other symbol.
~volume: { ml: 1cm³, cl: 10ml, l: 1000ml, L: 1l, hL: 100l }

/// Length per duration.
~speed: { mph: 1mi/h, kn: 1nmi/h }

/// Per duration; `bpm` counts beats a minute.
~frequency: { Hz: 1s⁻¹, kHz: 1000Hz, MHz: 1000kHz, GHz: 1000MHz, bpm: 1min⁻¹ }

/// Mass times length per duration squared; the pound-force is a pound under standard gravity.
~force: { N: 1kg·m/s², kN: 1000N, lbf: 1lb * 980665m/s² / 100000 }

/// Force times length.
~energy: {
  J: 1N·m, kJ: 1000J, MJ: 1000kJ, Wh: 3600J, kWh: 1000Wh
  cal: 4184J / 1000, kcal: 1000cal
}

/// Force per area; the conventional millimetre of mercury is exactly 133.322387415 Pa.
~pressure: { Pa: 1N/m², kPa: 1000Pa, bar: 100_000Pa, atm: 101_325Pa, psi: 1lbf/in², mmHg: 133_322_387_415Pa / 1_000_000_000 }

// Gain, and the derived electrical measures; dBm, dBW and dBV are levels (SPEC §6.2).

/// Gain, in decibels: the difference of two levels, and what moves one.
~gain: { dB: 1 }

/// Energy per duration; `dBm` and `dBW` are levels above 1 mW and 1 W.
~power: {
  W: 1J/s, mW: 1W / 1000, kW: 1000W, MW: 1000kW
  dBm: { ref: 1mW, decade: 10dB }, dBW: { ref: 1W, decade: 10dB }
}

/// Power per current; `dBV` is a level above 1 V, at 20 dB a decade, since voltage is an amplitude.
~voltage: { V: 1W/A, mV: 1V / 1000, kV: 1000V, dBV: { ref: 1V, decade: 20dB } }

/// Voltage per current.
~resistance: { Ω: 1V/A, kΩ: 1000Ω, MΩ: 1000kΩ }
```

**`device`** — the contract of the device the implementation runs on (§10.5):

```treadle
// The standard library: the device (SPEC Appendix B).

/// The contract of the one oracle every implementation answers itself (SPEC §10.5).
$device: {
  /// The time now.
  now: #instant
  /// The time zone it is set to, by its IANA name.
  zone: #string
  /// Its language and region, by their BCP 47 tag.
  locale: #localeTag
  /// Its region, and the conventions it keeps there.
  region: {
    /// Its region, by its ISO 3166 code or its UN M.49 number; "" where it names none.
    code: "" | pattern`[A-Z]{2}|[0-9]{3}`
    /// The day its week begins on, from 1 for Monday to 7 for Sunday.
    firstDay: #int & 1..7
    /// The days of its weekend, numbered as `firstDay`.
    weekend: [...(#int & 1..7)]
    /// Whether it tells the time of day in 12 hours or 24.
    hours: 12 | 24
  }
}
```

## Appendix C. Error codes

An error's code names the kind of problem, in one vocabulary every implementation shares. Each row lists the problems a code names; the sections it cites say when each arises.

| code | the problem | see |
|---|---|---|
| `unterminated-string` | a string, a multiline string or a tagged literal with no closing delimiter; an interpolation not closed on the line it opens on | §2.5, §8.1 |
| `bad-escape` | an escape the language does not have; a malformed `\u`; a `\u{…}` past `10FFFF`, or naming a surrogate; a `\uXXXX` that leaves a lone surrogate | §2.5 |
| `bidi-control` | a bidirectional control character outside a string or a payload, comments included | §2.1 |
| `unexpected-character` | a character no name holds and the grammar does not use: a space that is not whitespace, a byte-order mark past the start, an invisible character that is no bidirectional control, a control character; a bare `` `…` `` with no tag | §2.1, §8.1 |
| `syntax` | text the grammar does not produce (Appendix A) that no other code names, such as: a missing separator; a key without its colon (`name`, `name?`, `name value`, `name { … }`); a path that begins with a computed key, or has a dot with no name after it (`(k).a: 1`, `a.: 1`); a binary operator, or the ternary's `?` or `:`, that awaits its right operand at the end of a line, or a line that begins with the ternary's `?` or `:`; a sign right after `..` or an arithmetic operator (`x + -3`, `x ^ -2`, `0..-1`); a unit with a second `/`, a power of zero, or a `·` that joins no two names; a number with an exponent or in another base (`1e6`, `1e-6`, `0xFF`, `0x`, `0b101`, `0o17`), or with a `_` that is not between two digits; a doc comment where no entry begins, or with no entry after it; a multiline string as a key; a quoted key that interpolates; a `*` on anything but an arm; an entry its container does not hold — a definition, a function or a conditional requirement in `[ ]`, an entry a template does not hold, a root-only entry below the root; a definition, a contract or an axis written with `=` or `?:`, and an edit of a field written in a definition or a contract; a name after a sigil, or a function's name, that is not an identifier; `each` anywhere but among a list's items; a `/…/` literal; a reserved form | §2.1, §2.2, §2.3, §2.4, §2.5, §2.6, §2.8, §3.4, §4.1, §6.1, §7.1, §7.2, §8.1, §9, §10.3, §12.2 |
| `reserved-name` | `true`, `false` or `null` as a key in any namespace, a parameter, or a comprehension's or an `each`'s variable; `_` as any key but a key rule's; a predeclared type declared | §2.3 |
| `unknown-name` | a name nothing binds; a field a value does not have, a reserved key's included; a name a unit's size may not read, a claim's or a host's, and a claim's name a contract reads, the standard library's `math` included; a literal holding only annotations, for a field no fragment declares; a conditional requirement for a field its shape does not declare, or requiring one; a field a contract does not name; an oracle no contract declares and the host does not hand in, or one a run does not answer | §2.3, §3.4, §3.5, §4.3, §4.4, §6.2, §7.3, §7.4, §10.2, §10.3, §10.4 |
| `duplicate-name` | two edits of one field in one literal; one parameter twice in a function, or one variable twice in a comprehension or an `each`, but for `_`; an axis declared twice in a bundle; two fragments of one name in one bundle | §2.2, §2.7, §6.1, §7.1, §7.2, §9 |
| `recursion` | a function that can reach itself, through the functions it calls by name or by a call that re-enters it, a fold's step included | §7.1, §7.5 |
| `arity` | a call with the wrong number of arguments, of a fold's step, a function a contract declares, or a call the host makes included | §7.1, §7.5, §10.3, §10.4 |
| `reference-cycle` | a value that depends on itself; a claim that contains itself; units sized in a circle | §3.2, §3.5, §6.2, §9, §10.4 |
| `unresolved-import` | a `use` the host cannot resolve | §2.8 |
| `self-import` | a bundle's `use` of itself | §2.8 |
| `conflict` | values that cannot meet: two different scalars, quantities, instants, colours, values of a host's tags or patterns given as data, numbers of different types included (`1 & 1.0`, `2.5W & 2500mW`); two different keys of an axis (`~pressure.kPa & ~pressure.Pa`); a quantity against a string, a boolean, `null` or an instant; a scalar, a quantity or an instant against a container; containers of different kinds; lists of different lengths; a function against anything but `_`, a constraint and itself | §3.3, §4.4, §5.3, §6.1, §6.2, §7.1, §8.2, §8.3, §9, §10.4 |
| `field-not-allowed` | a field that no shape the claim meets admits, in a claim, in an annotation or in a host's answer | §3.3, §4.2, §4.4, §9, §10.3 |
| `missing-required` | a required field nothing answered, as after `name = _`; a field an oracle's contract requires that neither the host's answer nor the contract gives, at a run | §3.5, §4.3, §9, §10.2, §10.3 |
| `host-failure` | a host that cannot answer: a call of a function it hands in, a field it computes when the field is read, or a payload its tag's parser reads; an answer that calls into the run it answers | §10.2, §10.4 |
| `type-mismatch` | a value of the wrong kind for where it is used: against a type, in an operator, as a condition, a key, an index, a range's bound or an argument, or where it is called, iterated or interpolated; a literal holding only annotations anywhere but a field's or a definition's value; two types that share no value, or constraints on different kinds of value; a computed key that makes a key rule, written with `?:` or `=`, or in a template; an axis of the wrong kind — a facet used as a type, or in an expression but to read its keys; a formula where load must know the value — a comprehension's source, a condition, a computed key; an argument a host's function cannot take, an answer that is not the function its contract declares, and a host's call of what is no function; a host value with no treadle meaning | §2.3, §2.5, §3.3, §3.4, §3.5, §4.2, §4.4, §5.3, §5.4, §6.1, §6.2, §6.3, §7.1, §7.2, §7.3, §7.4, §8.3, §10.2, §10.3, §10.4, §10.5, §12.6 |
| `out-of-range` | a number, a quantity or an instant outside its range, at load or at a run; a range that admits nothing, `5..3` or `1..2 & 3..4`; a position outside a list; division or remainder by zero, and an exact number a host makes with a zero denominator; a float result that is not finite; a logarithm of a number that is not positive; zero to a negative power; a power with no real value; an instant outside ±8,640,000,000,000,000 ms of the epoch | §3.3, §5.3, §5.4, §6.2, §7.4, §8.3, §9, §10.4, §12.6 |
| `pattern-mismatch` | a string its pattern does not match | §3.3, §8.2 |
| `no-disjunct` | a meet that no arm of a disjunction survives, where its choices of arms are not all refused by one code; a claim's disjunction each arm of which leaves a demand unanswered that another does not, or, at a run, holds what the run answers | §3.4, §10.4 |
| `undecided` | a claim's disjunction left with more than one arm and no default when the load is whole, or, for one an arm of which holds a formula, at a run | §3.4, §10.4 |
| `ambiguous-default` | more than one `*` in one disjunction; two different defaults that both survive a meet | §3.4 |
| `sequence-order` | two sequences that order their shared keys differently, or that each add keys nothing orders | §2.4, §3.3, §3.7 |
| `unknown-unit` | a unit no measure declares, in a quantity or read as a measure's key — `90s/n` reads `s/n` as one, `5−3` reads `−3` as one, and `40 + -3` reads `+` as one | §2.5, §6.1, §6.2 |
| `unit-mismatch` | a quantity against a bare number, or against a quantity of another dimension, where they meet, add, subtract or compare, and where a range is written or met; a measure used as a type against anything but a quantity of its dimension; a unit of another dimension read as a measure's key; a point or a level used as an amount — two added, an amount or a gain minus one, a level and a quantity of its own dimension added or subtracted, one multiplied, divided, on either side of `%`, raised to a power or used in a compound unit | §3.3, §5.3, §6.1, §6.2, §7.4, §7.5 |
| `unknown-axis` | an axis no fragment declares, selected, used as a type, read a key of, or tested by a key rule; a key a facet lacks, selected or read; or a measure's key, selected | §6.1, §6.2, §6.3 |
| `bad-axis` | an axis entry whose value neither declares nor selects, a selection that is not a string literal included; a measure with no unit, or with an entry that is not a plain unit, `name: size`; a facet's list that is empty, names a key twice or holds a key that is not a string; a unit whose name no number can be followed by; a size that is not a positive number or a positive quantity of the measure's dimension, or is a point or a level; a unit two measures declare; a struct unit that is neither `{ step, zero }` nor `{ ref, decade }`, or whose parts are not those §6.2 requires; an offset unit in a measure without a base unit; a derived measure whose units differ in dimension; a unit of another measure in a measure that is not derived | §6.1, §6.2, §6.3 |
| `conflicting-stamp` | a fragment that selects one facet twice, even the same key; a fragment whose directory and selection disagree | §6.3 |
| `pattern-syntax` | a pattern that does not parse; an escape in a pattern that writes a lone surrogate | §8.1, §8.2 |
| `pattern-refused` | a pattern construct §8.2's table refuses | §8.2 |
| `instant-syntax` | an instant payload the grammar of §8.3 does not produce; a date that does not exist | §8.3 |
| `color-syntax` | a colour payload the grammar of §8.4 does not produce | §8.4 |
| `unknown-tag` | a tag neither the language nor the load's host gives | §8.1 |
| `tag-syntax` | a payload a host's tag's parser gives no text for | §8.1 |
| `vocabulary-in-claim` | what belongs to shapes, written in a claim: `?` on a field or an annotation; a conditional requirement; a key rule; a list tail | §4.2, §4.3, §4.4 |
| `budget-steps` | the `steps` budget exhausted, by evaluation, by the size of what a load or a run exports, or by the size of an argument a call hands a host's function | §10.2, §11, §12.1 |
| `budget-string-length` | the `stringLength` budget exhausted | §11 |
| `budget-depth` | the `depth` budget exhausted, by source text, by evaluation or by a pattern's groups; what nests past the stack of an implementation whose host raised `depth` beyond it; and it may be a call that hands a host's function more arguments than the platform can pass it (§11) | §8.2, §11 |
| `budget-fields` | the `fields` budget exhausted | §11 |
| `budget-pattern-steps` | the `patternSteps` budget exhausted, by one pattern match | §8.2, §11 |
| `budget-pattern-program` | the `patternProgram` budget exhausted, by one compiled pattern | §8.2, §11 |
| `budget-number-bits` | the `numberBits` budget exhausted, by an exact number or by a unit's power | §5.1, §5.3, §5.4, §6.2, §11, §12.6 |
| `schema-mismatch` | a bundle with no `@schema` to read, none written or a budget having stopped its load; an `@schema` that is ⊥, or not a struct holding `id` and `version`; one that names an id or a version other than the host's | §12.4 |
