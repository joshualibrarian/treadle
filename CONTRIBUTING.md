# Contributing to treadle

This repository is the language — SPEC.md, the standard library in `core/`, and the conformance suite in `conformance/`. It contains no implementation, so a change here is a change to what treadle means, and it is judged that way. To propose one, open an issue that says what should change and why. A question about what a document should mean belongs here; a bug in how one implementation behaves belongs on that implementation's repository.

A contribution comes in under the MIT licence, as everything here is; there is nothing to sign.

## What a change needs

- **SPEC says it first.** Behaviour is treadle's once SPEC.md states it, and an implementation that does something SPEC does not say is ahead of the language and sets no precedent.
- **What it leaves open, stated.** A question a change leaves undecided is marked **Open** where it arises and joins the open problems in SPEC §14, rather than being decided by default. The issue that proposes changing an existing rule says what it replaces and why; the spec itself states only the rule.
- **Conformance data with it.** Whatever a rule decides that data can check belongs in `conformance/`: a pattern case in `patterns.tsv`, a document case in `documents/`, in the folder of the section it pins ([conformance/README.md](conformance/README.md) says how to write one). That is how two implementations are held to one meaning. An example in README.md is a case in `documents/readme/` too, as an error TUTORIAL.md shows is in `documents/tutorial/`, and each changes with its case.
- **Every implementation follows.** A language change lands in both treadle-js and treadle-jvm before either releases on it.
- **The tutorial and examples/ follow.** TUTORIAL.md and the bundles in `examples/` show the language as it is, so a change that moves what they show changes them with it; both implementations load every example, and run the tutorial's host, in their tests.
- **The checks pass.** CI runs the scripts in `.github/scripts/` — `conformance/documents/` laid out as its README says, `patterns.tsv` well-formed, each README.md example a case, the errors each README.md and TUTORIAL.md output shows one case's errors, all of them, by code and path, SPEC Appendix B printing `core/`, and every path `.gitattributes` and `.gitignore` name present — and each runs from the repository's root, as `python3 .github/scripts/check_documents.py` does.

## Versions

An implementation's pin is its conformance claim (below), so a language change is committed and tagged here first, and only then do the implementations move their pins, regenerate what they embed from `core/`, and pass `conformance/`.

Before it is tagged, a change can be tried on both: treadle-jvm builds against a working tree of this repository instead of its pin, and treadle-js runs a working tree's conformance suite. Each one's CONTRIBUTING.md says how.

## Implementing treadle

A new implementation needs nothing from this repository but a tag. It pins one as a git submodule (`spec/`, by convention), embeds `core/` in its own package, and runs `conformance/` in its tests — the way test262 or the JSON Schema test suite is consumed. The pin is its claim: "treadle-js 0.11 implements treadle 0.11". Its users never need this repository, because the standard library is inside the package they installed.

## How an error is worded

The language fixes an error's code and path, or, for an error in a source text, its fragment; its wording, where it points and the notes it carries are each implementation's own (SPEC §12.2). treadle-js and treadle-jvm word their messages by these rules, so that they read alike:

- **The shape is `[path: ]what is wrong[ — what to do]`.** One clause says what is wrong; at most one, after ` — `, says how to put it right, or the one fact that makes the error make sense. Lowercase, no full stop. A path leads when the error is about a field's value: `pancakes.serves`, `#recipe.tags[…]`, `steps[2]`, `x.@name`; an error the standard library's text raises leads with the function's path, `` `math.floor`: ``.
- **A path names fields as the document writes them.** A facet's stamp adds no step: `y.b`, never `y.es.b`.
- **Never restate the code.** The output leads with it: no "unknown name …", "reference cycle —", "not allowed here".
- **Values as treadle writes them, names and syntax in backticks.** `"leek"`, `20°C`, `` instant`2026-03-01T09:30:00Z` ``; `` `serves` ``, `` `#recipe` ``, `` `=` ``. Text that holds a backtick is fenced as Markdown fences it, with one backtick more than the longest run inside and a space within each fence: ``` `` ...pattern`a` `` ```. A container is described, not printed: `{ kind, size }`, `a list of 3`, and a list with a tail by its items and its tail, `a list of #string`, `a list of 1, then #int`. A character that cannot be seen is named by its code point, U+200B, and written inside a value as treadle escapes it, `"x\u{200B}y"`. Long quoted text is clipped to 200 characters.
- **SPEC's words** — arm, meet, claim, shape, facet, edit, oracle — and no SPEC citations, no lecture: a fact earns its place only if the author can act on it.
- **Where it points:** at the value the fragment that introduced the error wrote (for a conflict between two claims or two shapes of different fragments, the later one's; where a shape, or a constraint another claim writes, refuses a value, the value's); a refused field at its key; a syntax error at the token where the text leaves the grammar. Notes point at the other places the author may need, such as `the other value` and `the shape`.
- **Hints only where they hold.** A hint is offered only where following it fixes the error: "— to replace the other value, write `=` instead of `:`" at a claim's field written with `:` against a value another entry wrote as data (SPEC §9), and "— what decides a container's fields sees only those written under a literal name" where an `if`, a comprehension or a computed key gives the name that was not found.
- **Each arm's reason.** `no-disjunct` names, for each arm, its first fault in the claim's field order, for a list's arms as for a struct's, the arm named by its definition, as the error's head writes it, or else by its position: `` #tin refuses `lid`, #tray has no `lid` ``, `` arm 1 has no `kid` ``. One reason stands for all where every arm has it, `` no arm has `lable` ``; where the arms are the claim's, the reason is the shape's refusal, `` #pan refuses `rim` ``; where no arm answers a demand, it is what each lacks, `` #circle lacks `radius` ``; and an arm refused by its kind, or a scalar arm, has no reason. The error carries the note `the arms`, at the disjunction, unless it is at the disjunction itself.
