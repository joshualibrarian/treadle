# A tour of treadle

This is a short tour of treadle for someone who already knows JSON or YAML. It builds a recipe book a step at a time, each step adding an idea to the last and showing what comes out, and from step 7 a second document beside it: a service's configuration. The finished book is in [examples/recipes](examples/recipes/), and a grown-up service in [examples/service](examples/service/). [The README](README.md) says what treadle is for and why it is built the way it is; [the specification](SPEC.md) is the reference, and each step links to the sections that go further.

## Before you start

The steps run with the `treadle` command, which comes with [treadle-js](https://github.com/joshualibrarian/treadle-js). With Node 22.12 or later, `npm install --global treadle-js` puts it on your path. It has three commands:

```sh
treadle export kitchen    # print the document's value as JSON
treadle check kitchen     # print only what is wrong with it
treadle fmt kitchen       # rewrite its files in treadle's layout
```

To try the steps with nothing installed, paste them into the [playground](https://joshualibrarian.github.io/treadle-js/) instead; it answers no oracles, so step 9's answers need the command.

A path may be a file or a directory, and a directory's `.treadle` files load as one document. Each error begins with its code, one of the kinds of problem listed in SPEC's [Appendix C](SPEC.md#appendix-c-error-codes). The outputs below are as the command writes them to a pipe or a file, each error on one line; in a terminal it shows each with the line it points at and the mistake marked. Each file below begins with a comment naming it: keep it, since the places in the outputs count its line. `export` and `check` exit with 0 when the document has no errors and 1 when it has some, and `export` prints a value only when there are none.

## 1. A recipe as plain data

A treadle file is a series of fields, with no braces around them. Keys need no quotes, and a newline or a comma ends a field. Make a directory called `kitchen`, and save this in it:

```treadle
// kitchen/pancakes.treadle
pancakes: {
  name:        "Pancakes"
  serves:      4
  ingredients: [ flour: 200, milk: 300, eggs: 2, sugar: 1, butter: 20 ]
  steps: [
    mix:  { text: "Whisk the flour, milk, eggs and sugar into a smooth batter." }
    rest: { text: "Leave the batter to rest.", time: 30 }
    fry:  { text: "Fry a ladleful at a time in a little butter.", time: 3 }
  ]
  prep: 10
  cook: 15
}
```

```
$ treadle export kitchen
{
  "pancakes": {
    "name": "Pancakes",
    "serves": 4,
    "ingredients": {
      "flour": 200,
      …
}
```

Strings, numbers, `true`, `false` and `null` mean what they mean in JSON. So a JSON file is nearly a treadle file: take away its outer braces, write any number with an exponent, such as `1.5e3`, in full, write `${` in a string as `\${`, since `${` begins an interpolation (step 5), and write each key of an object once; quoted keys are fine. A key is a name, in any script: `größe`, `面粉` and `🍕` are all names, and a key that is not one, such as `"two words"`, is quoted.

There are three containers. A struct, `{ … }`, holds fields by name. A list, `[ … ]` with no names in it, holds items by position: `["breakfast", "sweet"]`. A sequence is written in square brackets too, but holds named fields, and its order is part of what it says: the steps happen in the order they are written. It exports as an object whose keys keep that order. ([§2.2](SPEC.md#22-fields), [§2.4](SPEC.md#24-containers))

The numbers are as bare as JSON would leave them: that the flour is in grams and the times in minutes is known only to the cook. Step 5 writes it down.

## 2. A shape

A field whose name begins with `#` is a definition: a shape that values are checked against. Add a second file:

```treadle
// kitchen/recipe.treadle
/// What every recipe in the book says. Its fields are required unless marked `?`.
#recipe: {
  name:        #string
  serves:      #int & 1..12
  ingredients: [ _: #number ]
  steps:       [ _: #step ]
  prep:        #int
  cook:        #int
}

#step: { text: #string, time?: #int }
```

and write the pancakes against it, by changing their line `pancakes: {` to `pancakes: #recipe & {`. They fit, and the export is as it was. `///` writes a doc comment, for the entry below it.

`#string` and `#int` are types, and a type is a value like any other. The language has `#int`, `#rational`, `#float`, `#string`, `#pattern`, `#instant`, `#color` and `#function` built in, and the standard library, which loads ahead of every document, adds `#bool`, `#number`, `#text` and a few more. `1..12` is a range. `&` is the meet: `a & b` is the value that is both `a` and `b`. So `#int & 1..12` is an integer from 1 to 12, and `#recipe & { … }` is a struct that must fit the shape. `_` means anything, as a name or as a value: as a field's name it stands for every field the shape does not name, so `[ _: #number ]` is a sequence of numbers under any names, and as a value it admits every value, so `{ _: _ }` admits any field holding anything. A definition describes other values and is not data itself, so the export leaves it out.

The structs a definition writes are closed: a field the shape does not name is refused. Misspell `serves`, and the check finds the mistake where it was made:

```
$ treadle check kitchen
missing-required: pancakes:2:1: pancakes.serves: has no value — its shape requires #int & 1..12
field-not-allowed: pancakes:4:3: pancakes.srves: its shape has no such field — it admits only `name`, `serves`, `ingredients`, `steps`, `prep`, `cook`
```

Each error is one line: its code, where it is, and what is wrong.

A definition's fields are also required, unless marked with `?`, as a step's `time` is. Each must be given somewhere in the document, and is judged once the whole document has loaded: leave out `name`, and the check reports it missing. A field that names a definition alone, `lunch: #recipe`, is a recipe with nothing written in it, so the check reports every field `#recipe` requires missing; a recipe is written `#recipe & { … }`. `serves: 20` is refused too, as outside `1..12`. ([§3.3](SPEC.md#33-the-meet), [§4.2](SPEC.md#42-what-a-shape-admits), [§4.3](SPEC.md#43-what-a-shape-demands))

## 3. Defaults, alternatives and composition

`|` writes alternatives — a *disjunction*, whose alternatives are its *arms* — and `*` marks the arm to take when nothing else chooses. Give `#recipe` a diet, after `serves`, and add a second shape after `#step`:

```treadle
diet: *"any" | "vegetarian" | "vegan"

/// Meet a recipe with it, and its diet is vegan.
#vegan: { diet: "vegan" }
```

Give the pancakes `diet: "vegetarian"`, after their `serves`, add a recipe that is vegan without saying so, and run `treadle fmt kitchen` to line the fields up again:

```treadle
// kitchen/scramble.treadle
scramble: #recipe & #vegan & {
  name:        "Tofu scramble"
  serves:      2
  ingredients: [ tofu: 300, oil: 1, turmeric: 1, spinach: 100 ]
  steps: [
    crumble: { text: "Crumble the tofu with your fingers." }
    fry:     { text: "Fry it in the oil with the turmeric.", time: 8 }
    wilt:    { text: "Stir in the spinach until it wilts.", time: 2 }
  ]
  prep: 5
  cook: 10
}
```

```
$ treadle export kitchen
…
  "scramble": {
    "name": "Tofu scramble",
    "serves": 2,
    "diet": "vegan",
…
```

A recipe that says nothing about its diet takes the default, `"any"`, and one whose diet no arm admits is refused. Misspell the pancakes' diet:

```
$ treadle check kitchen
conflict: pancakes:5:16: pancakes.diet: no arm of *"any" | "vegetarian" | "vegan" admits "vegatarian"
```

`#vegan` is a shape of one field, and the scramble is met with both shapes. A meet does not depend on the order or the grouping of what it joins, beyond the order of fields and the unit a quantity is written in, so composing shapes is just meeting them, and a scramble that said `diet: "vegetarian"` would be refused. An optional field has no default: the mix step has no time, and exports none. ([§3.4](SPEC.md#34-disjunctions-and-defaults))

## 4. Computing, exactly

Any value can be an expression, and any field can refer to another. Give `#recipe` a total, after `cook`, and scale the pancakes by hand for three:

```treadle
total: prep + cook
```

```treadle
// kitchen/tonight.treadle
tonight: {
  guests: 3
  eggs:   pancakes.ingredients.eggs * guests / pancakes.serves
  milk:   pancakes.ingredients.milk * guests / pancakes.serves
}
```

```
$ treadle export kitchen
{
  "pancakes": {
    …
    "total": 25
  },
  …
  "tonight": {
    "guests": 3,
    "eggs": "3/2",
    "milk": 225
  }
}
```

A shape can compute as well as constrain: `total` is worked out for each recipe met with `#recipe`, from its own `prep` and `cook`, so the scramble's is 15. References do not depend on the order of fields. A name is looked up in the struct where it is written and then in each struct around it: `guests` is tonight's own, and `pancakes` is found at the root, written in another file. A value may not need its own value: `a: b` beside `b: a` is reported as a reference cycle. ([§2.6](SPEC.md#26-expressions), [§3.5](SPEC.md#35-names-and-references))

A number without a decimal point is exact, and arithmetic on exact numbers stays exact: three people need exactly `3/2` eggs. A fraction exports as its text, which reads back as treadle, and so does a whole number past what a JavaScript number holds exactly; a host that wants the number itself asks its implementation's export for a numerator and a denominator. A decimal point marks a number as approximate, a float: with `guests: 3.0`, `eggs` is `1.5`, and floats round as they do everywhere, so `0.1 + 0.2` is not quite `0.3`. ([§5](SPEC.md#5-numbers), [§12.1](SPEC.md#121-export))

## 5. Quantities and units

A number written directly before a unit is a quantity: `200g`, `300ml`, `30min`. Give every amount and time in the book its unit. The pancakes have `200g` of flour, `300ml` of milk, `2` eggs, `1tbsp` of sugar and `20g` of butter; their steps take `30min` and `3min`, and their `prep` and `cook` are `10min` and `15min`. The scramble has `300g` of tofu, `1tbsp` of oil, `1tsp` of turmeric and `100g` of spinach, and its times are minutes too. In `recipe.treadle`, make the ingredients `[ _: #amount ]`, and `prep`, `cook` and a step's `time` `~duration`; then add, at the top, the spoons and cups the standard library does not have, and what an amount may be:

```treadle
/// A cook's spoons and cups, sized in millilitres, so they convert with every other volume.
~kitchen: { tsp: 5ml, tbsp: 15ml, cup: 250ml }

/// How much of an ingredient: a weight, a volume, or a count of whole things.
#amount: ~mass | ~volume | #number
```

```
$ treadle export kitchen
{
  "pancakes": {
    …
    "total": {
      "value": 25,
      "unit": "min"
    }
  },
…
```

A quantity exports as its number and its unit, and arithmetic keeps the units: the total is 25min, and tonight's milk 225ml. The units come from measures, which the standard library declares and a document may add to. A measure is one kind of *axis*: a way for one value to be written several ways. A measure's ways convert into each other; a *facet*'s, such as the languages of step 7, stand side by side. In a shape, `~duration` admits a duration in any unit, and nothing else, so a pancake `prep` left as `10` is refused:

```
$ treadle check kitchen
unit-mismatch: pancakes:12:9: pancakes.prep: 10 is not a quantity of `~duration`
```

`~kitchen` is the book's own measure, and its name is the book's to choose. Because its units are sized in millilitres, they are volumes, and convert with every other: `2cup` is exactly `500ml`, and `1tbsp + 1tsp` is four-thirds of a `tbsp`, since adding converts the right side into the left side's unit. Now a recipe in cups, with the oven it needs:

```treadle
/// Meet a recipe with it, and it says how hot the oven is.
#baked: { oven: ~temperature & 140°C..240°C }
```

```treadle
// kitchen/muffins.treadle
muffins: #recipe & #baked & {
  name:        "Blueberry muffins"
  serves:      12
  diet:        "vegetarian"
  ingredients: [ flour: 2cup, sugar: 150g, bakingPowder: 2tsp, milk: 1cup, eggs: 2, oil: 5tbsp, blueberries: 150g ]
  steps: [
    mix:  { text: "Stir the wet ingredients into the dry, then fold in the blueberries." }
    fill: { text: "Spoon the batter into a lined twelve-hole tin." }
    bake: { text: "Bake at ${oven} until golden.", time: 22min }
  ]
  oven: 200°C
  prep: 15min
  cook: 22min
}
```

`#baked` goes at the end of `recipe.treadle`. `${…}` writes a value into a string, so the bake step says `"Bake at 200°C until golden."`. A temperature is a point on a scale, and a range of them compares by place, whatever the unit: `oven: 400°F` is admitted, at about 204°C, and `oven: 500°F` is not:

```
$ treadle check kitchen
out-of-range: muffins:12:9: muffins.oven: 500°F is outside 140°C..240°C
```

Two points can be compared or subtracted, and their difference is an amount, in kelvin; an amount added to a point moves it, in the point's unit. So `0°F + (muffins.oven - 0°F)` is the oven in Fahrenheit, `392°F`: a document converts to a unit of its choosing by arithmetic, and the language has no form for it. ([§6.2](SPEC.md#62-measures-and-quantities), [§14](SPEC.md#14-open-problems))

## 6. A bundle of files

A document can be one file — a *fragment* — or several that load as one value — a *bundle*. Since step 2 the book has been a bundle: a directory of `.treadle` files is one, and its files share one root, so a name one file writes can be used in any other. The files are joined by the meet, so what they say together does not depend on their order (step 3), and two files that disagree are reported. Add `kitchen/party.treadle`, holding `pancakes: { serves: 12 }`:

```
$ treadle check kitchen
conflict: party:1:21: pancakes.serves: 12 and 4 are different values — to replace the other value, write `=` instead of `:`
```

A file that means to change what another said writes an edit, with `=` in place of `:`. Files load in the order of their names, so `party.treadle` comes after `pancakes.treadle`, and an edit replaces what came before it:

```treadle
// kitchen/party.treadle
pancakes: { serves = 12, cook = 20min }
```

Now the pancakes serve 12 and cook for 20min, and what reads them follows: their `total` is 30min, and tonight's three guests need half an egg. An edit is still checked against the shape, so `serves = 13` is refused as out of range. Delete `party.treadle` before going on. ([§2.7](SPEC.md#27-fragments-and-bundles), [§9](SPEC.md#9-editing))

## 7. Facets: languages and variants

A facet holds one value written several ways, side by side. Translation is one use of facets: the standard library declares the facet `~locale`, and text in several languages goes in files under `locale/`, where the directory names the facet and each file's name is a key on it.

In `recipe.treadle`, make a recipe's `name` and a step's `text` `#text`: one string, or one per language. Take the names and the steps' text out of the recipe files. Leave the pancakes' steps as `[ mix: {}, rest: { time: 30min }, fry: { time: 3min } ]`, the scramble's as `[ crumble: {}, fry: { time: 8min }, wilt: { time: 2min } ]`, and the muffins' as `[ mix: {}, fill: {}, bake: { time: 22min } ]`, and run `treadle fmt kitchen` to line them up. Add a pantry, to name what the recipes use:

```treadle
// kitchen/pantry.treadle
/// Everything the book cooks with, by the key a recipe uses; each locale file says what it is called.
#pantry: { _: #text }
pantry:  #pantry & {}
```

and write the English:

```treadle
// kitchen/locale/en.treadle
#recipe: {
  name:        { @name: { full: "Recipe" } }
  serves:      { @name: { full: "Serves" } }
  diet:        { @name: { full: "Suitable for" } }
  ingredients: { @name: { full: "Ingredients" } }
  steps:       { @name: { full: "Method" } }
  prep:        { @name: { full: "Preparation" } }
  cook:        { @name: { full: "Cooking" } }
  total:       { @name: { full: "Total time" } }
}

pantry: {
  flour: "plain flour", milk: "milk", eggs: "eggs", sugar: "caster sugar", butter: "butter"
  bakingPowder: "baking powder", oil: "sunflower oil", blueberries: "blueberries"
  tofu: "firm tofu", turmeric: "ground turmeric", spinach: "spinach"
}

pancakes: {
  name: "Pancakes"
  steps: [
    mix:  { text: "Whisk the flour, milk, eggs and sugar into a smooth batter." }
    rest: { text: "Leave the batter to rest." }
    fry:  { text: "Fry a ladleful at a time in a little butter." }
  ]
}

scramble: {
  name: "Tofu scramble"
  steps: [
    crumble: { text: "Crumble the tofu with your fingers." }
    fry:     { text: "Fry it in the oil with the turmeric." }
    wilt:    { text: "Stir in the spinach until it wilts." }
  ]
}

muffins: {
  name: "Blueberry muffins"
  steps: [
    mix:  { text: "Stir the wet ingredients into the dry, then fold in the blueberries." }
    fill: { text: "Spoon the batter into a lined twelve-hole tin." }
    bake: { text: "Bake at ${oven} until golden." }
  ]
}
```

The Spanish names the same things, and [examples/recipes](examples/recipes/) gives its steps too:

```treadle
// kitchen/locale/es.treadle
#recipe: {
  name:        { @name: { full: "Receta" } }
  serves:      { @name: { full: "Raciones" } }
  diet:        { @name: { full: "Apta para" } }
  ingredients: { @name: { full: "Ingredientes" } }
  steps:       { @name: { full: "Elaboración" } }
  prep:        { @name: { full: "Preparación" } }
  cook:        { @name: { full: "Cocción" } }
  total:       { @name: { full: "Tiempo total" } }
}

pantry: {
  flour: "harina", milk: "leche", eggs: "huevos", sugar: "azúcar", butter: "mantequilla"
  bakingPowder: "levadura química", oil: "aceite de girasol", blueberries: "arándanos"
  tofu: "tofu firme", turmeric: "cúrcuma molida", spinach: "espinacas"
}

pancakes: { name: "Tortitas" }
scramble: { name: "Revuelto de tofu" }
muffins:  { name: "Magdalenas de arándanos" }
```

```
$ treadle export kitchen
{
  "pantry": {
    "flour": {
      "en": "plain flour",
      "es": "harina"
    },
    …
  },
  "pancakes": {
    "name": {
      "en": "Pancakes",
      "es": "Tortitas"
    },
    "serves": 4,
    …
```

Each value a `locale/es` file writes is stamped with the key `es`, so the two names stand side by side, as `#text` allows. Had `pancakes.treadle` kept its name, the load would report a conflict: text written in no locale is every locale's, so a translation disagrees with it. The pantry holds only what the locale files give it, and its `_: #text` admits any ingredient's name.

The `#recipe` the locale files write labels its fields for a reader, as a form or a recipe card needs. A label is an *annotation*, `@name`, and braces that hold only annotations constrain nothing, so they meet any value and describe the field they are met into. An annotation describes; it is not data, so the export leaves it out, and a host reads it by reflection, as step 10 does.

A variant need only say where it differs. American English has other names for some of the pantry, and bakes in Fahrenheit, converted as in step 5:

```treadle
// kitchen/locale/en-US.treadle
pantry: { flour: "all-purpose flour", sugar: "granulated sugar", oil: "vegetable oil" }

muffins: {
  steps: [ bake: { text: "Bake at ${0°F + (oven - 0°F)} until golden." } ]
}
```

The muffins' bake step now holds `"en-US": "Bake at 392°F until golden."` beside the English. The host picks the variant for its reader: a reader of `en-US` gets the American flour and the English milk, and a reader of `es-MX` gets `es`. ([§6.3](SPEC.md#63-facets), [§6.4](SPEC.md#64-nesting-and-reading), [§4.4](SPEC.md#44-annotations))

### Facets of your own

The standard library's other facet, `~size`, holds a label's full, abbreviated and icon forms, and a document declares facets of its own for any other variation. A service's configuration varies by the environment it runs in. Start a second bundle, beside `kitchen`:

```treadle
// service/web.treadle
~env: ["dev", "stage", "prod"]

/// A service the cluster runs. Its replicas may differ in each environment.
#service: {
  name:     #string
  image:    #string
  port:     #int & 1..65535
  replicas: #int & 1..20 | { (~env): #int & 1..20 }
  memory:   ~data & 64MiB..16GiB
}

web: #service & {
  name:   "web"
  image:  "registry.example.org/web:1.4"
  port:   8080
  memory: 512MiB
}
```

and give each environment its replicas: `service/env/dev.treadle` holding `web: { replicas: 1 }`, `env/stage.treadle` `web: { replicas: 2 }`, and `env/prod.treadle` `web: { replicas: 6 }`.

```
$ treadle export service
{
  "web": {
    …
    "replicas": {
      "dev": 1,
      "stage": 2,
      "prod": 6
    },
    …
```

The directory `env/` names the facet `~env`, and the host picks the environment it deploys to, as it picks a reader's language. A facet does not type a field, so a field that may vary is typed as a map from the facet's keys: `{ (~env): #int & 1..20 }` admits a field for each environment, and no other. `|` binds more loosely than `&`, so `replicas` is one number from 1 to 20, or such a map. `~data` is the standard library's measure of bytes.

## 8. Functions and comprehensions

Scaling by hand, one ingredient at a time, will not last. Give every recipe the means to scale itself, by adding to `#recipe`, after `total`:

```treadle
/// The ingredients for `people`, scaled exactly from those for `serves`.
scaled(people): [ for name, amount in ingredients { (name): amount * people / serves } ]
/// How many whole batches feed `people`.
batches(people): math.ceil(people / serves)
/// What to buy for `people`, in whole batches, each item named as the pantry names it.
shopping(people): [ for name, quantity in ingredients { (name): { item: pantry[name], amount: quantity * batches(people) } } ]
```

and bake muffins for a party:

```treadle
// kitchen/tonight.treadle
tonight: {
  guests:  30
  exact:   muffins.scaled(guests)
  batches: muffins.batches(guests)
  buy:     muffins.shopping(guests)
}
```

```
$ treadle export kitchen
…
      "milk": {
        "value": "5/2",
        "unit": "cup"
      },
      …
    "batches": 3,
    "buy": {
      "flour": {
        "item": {
          "en": "plain flour",
          "en-US": "all-purpose flour",
          "es": "harina"
        },
…
```

A function is a field whose key names its parameters, and every recipe met with `#recipe` has these three, and each works on that recipe's own fields. A function is not data, so the export leaves it out. `for name, amount in ingredients { … }` writes its body once for each ingredient, and a computed key, `(name)`, names each field it writes. `scaled` is exact, so thirty need two and a half cups of milk. A tin holds twelve, so `batches` rounds up with the standard library's `math.ceil`, and `shopping` buys for whole batches, naming each item by `pantry[name]`, the pantry's field that `name` names.

`shopping` calls the amount `quantity` for a reason. A loop's names are found as any name is, nearest first, and inside `{ item: …, amount: … }` the nearest `amount` is the field being written. So were `shopping` to write `amount *` for its `quantity *`, `amount: amount * batches(people)` would need its own value:

```
$ treadle check kitchen
reference-cycle: recipe:23:89: tonight.buy.flour.amount: depends on itself
```

A function may not call itself, even in a way that would end, so `fact(n): n == 0 ? 1 : n * fact(n - 1)` is refused. A comprehension runs over finite data only, and everything a load can use up, from steps to the length of a string, has a budget. So every document finishes, whoever wrote it. ([§7](SPEC.md#7-computation), [§11](SPEC.md#11-safety-totality-and-budgets))

## 9. Oracles, the device and formulas

Some values only the program that reads the document can know: the address a cluster gives a service, a password, the time now. That program is the host. An oracle is a name the host answers, written with `$` wherever it is read, and its `$` contract says what the answer must look like. In `service/web.treadle`, declare what the cluster tells each service, after `~env`:

```treadle
/// What the cluster tells each service it runs. The host answers it, so the token is in no file.
$cluster: { host: #string, port: #int & 1..65535, token: #string }
```

give `#service` a URL, after `memory`, which each service works out from the cluster's answer:

```treadle
url: "https://${$cluster.host}:${$cluster.port}/${name}"
```

and give the web service a deadline to roll out by, at the end of the file:

```treadle
/// How the web service signs in to the cluster, and when its rollout must be done by.
rollout: {
  auth:     "Bearer ${$cluster.token}"
  deadline: $device.now + 10min
}
```

```
$ treadle export service
treadle: 3 formulas left out, waiting on $cluster and $device at a run; answer $cluster at load with --constants
{
  "web": {
…
```

`url`, `auth` and `deadline` are formulas. Each reads an oracle the load was not given, so it waits in the loaded value for a run, and the export, which makes no run, leaves it out. The host can run the formulas as often as it likes, and each answer is checked against its contract when a formula reads it. Nothing marks a value as a formula: it is one because of what it reads. `$device` is the one oracle every implementation answers itself: its time from the platform's clock, at a run, and its time zone, its locale and the week and hours of the locale's region from the platform's settings, at load.

A host can also answer an oracle at load, as a constant, and then what reads it is an ordinary value. The command's `--constants` takes the answers from a JSON file, here `service/cluster.json`, holding `{ "cluster": { "host": "example.org", "port": 443, "token": "stand-in" } }`, with a stand-in for the token that a real host keeps out of every file:

```
$ treadle export --constants service/cluster.json service
treadle: 1 formula left out, waiting on $device at a run
{
  "web": {
    …
    "url": "https://example.org:443/web"
  },
  "rollout": {
    "auth": "Bearer stand-in"
  }
}
```

`deadline` is still left out: it reads `$device.now`, which is answered at a run, and the command makes no run; step 10 makes one. The contract holds either way: a port of 80800 is refused as outside `1..65535`, and so is a read of a field the contract does not name, so a misspelt `$cluster.hots` is caught at load. An answer with no token leaves the token to a run, as an oracle the load is not given is left: `auth` waits for it, and a run with no token to give it reports the token missing.

The recipe book has a question for its host too: how many are eating tonight. Ask it, and when the muffins will be ready:

```treadle
// kitchen/tonight.treadle
/// The host says how many are eating.
$table: { guests: #int & 1..48 }

tonight: {
  exact:   muffins.scaled($table.guests)
  batches: muffins.batches($table.guests)
  buy:     muffins.shopping($table.guests)
  ready:   $device.now + muffins.total
}
```

and answer it from `kitchen/guests.json`, holding `{ "table": { "guests": 30 } }`:

```
$ treadle export --constants kitchen/guests.json kitchen
treadle: 1 formula left out, waiting on $device at a run
{
  …
  "tonight": {
    "exact": {
…
```

Without the answer, all four of tonight's fields wait for a run; with it, only `ready` does, and sixty guests are refused as outside `1..48`. ([§10](SPEC.md#10-the-host))

## 10. Loading from a program

In TypeScript, with treadle-js, a host that deploys the service answers `cluster` at load, taking the token from its own environment, so that the secret is written in no file:

```ts
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { annotationsOf, formatError, fragmentName, inspect, load, orderFragments, Run, resolveText, toHost, type Value, verify } from "treadle-js";

function loadBundle(directory: string, constants: Record<string, unknown>) {
  const paths = readdirSync(directory, { recursive: true, encoding: "utf8" }).filter((path) => path.endsWith(".treadle"));
  const fragments = paths.map((path) => ({
    name: fragmentName(path),
    path,
    source: readFileSync(join(directory, path), "utf8"),
  }));
  const evaluation = load(orderFragments(fragments), { constants });
  for (const error of verify(evaluation)) console.error(formatError(error));
  return evaluation;
}

const cluster = { host: "example.org", port: 443, token: process.env.CLUSTER_TOKEN };
const service = loadBundle("service", { cluster });
const { web } = toHost(service.root) as { web: { replicas: unknown; url: unknown } };
console.log({ replicas: web.replicas, url: web.url });
```

```
{
  replicas: { dev: 1, stage: 2, prod: 6 },
  url: 'https://example.org:443/web'
}
```

`fragmentName` names each file as the command does, `env/prod` for `env/prod.treadle`, `orderFragments` puts the fragments in the order of their names, and `load` puts the standard library in front of them. `verify` gives every error the load finds, the command's `check` among them: a host verifies a document where it takes it in. ([§12.2](SPEC.md#122-errors)) `toHost` exports a value as plain JavaScript data, the data the command prints as JSON, and the host prints two of the web service's fields: its replicas, one for each environment, and the URL it works out from the cluster's answer. A mistake, in the document or in what the host answers, comes back as an error, never as an exception: give the cluster a port of 80800, and the host prints the contract's complaint. Run it without `CLUSTER_TOKEN` set, and the token waits for a run, as in step 9, and the run below, which has none to give it, finds it missing. A host deploying to production reads `replicas.prod`.

`rollout.deadline` is still a formula, since the time is never read at load. A `Run` evaluates formulas with what that run's oracles answer, the device's time included. Add this to the end of the host:

```ts
const run = new Run(service);
const { rollout } = toHost(service.root, {
  formula: (formula) => toHost(run.evaluate(formula).value, { instant: (ms) => new Date(ms) }),
}) as { rollout: { deadline: Date } };
console.log(rollout.deadline);
```

```
…
  url: 'https://example.org:443/web'
}
2026-10-15T12:10:00.000Z
```

Export hands each formula it meets to `formula`, which here evaluates it at the run and gives its instant as a JavaScript `Date`. The deadline is ten minutes from the moment you run it, and a run reads the time once, so every formula in it sees the same time. The same host reads the recipe book for a reader in Mexico, in the reader's language:

```ts
const book = loadBundle("kitchen", { table: { guests: 30 } });
const reader = "es-MX";
const fieldOf = (value: Value | undefined, name: string) => (value?.kind === "struct" ? value.fields.get(name)?.value : undefined);
const muffins = fieldOf(book.root, "muffins");
const recipe = book.root.kind === "struct" ? book.root.definitions?.get("recipe")?.value : undefined;
console.log(resolveText(fieldOf(muffins, "name"), reader));
for (const field of ["serves", "prep", "cook", "total"]) {
  const label = fieldOf(fieldOf(annotationsOf(recipe, field), "name"), "full");
  console.log(`${resolveText(label, reader)}: ${inspect(fieldOf(muffins, field))}`);
}
```

```
…
Magdalenas de arándanos
Raciones: 12
Preparación: 15min
Cocción: 22min
Tiempo total: 37min
```

`resolveText` reads a text for a reader: `es-MX`, else `es`; a value no locale stamped serves every reader. A struct keeps its fields in a `Map`, `fields`, and its definitions apart in another, `definitions`, so `#recipe` is found there. The labels are annotations of its fields, which export leaves behind and `annotationsOf` reads, and `inspect` writes a value as treadle does, `15min`. The service's load, in Kotlin, with [treadle-jvm](https://github.com/joshualibrarian/treadle-jvm):

```kotlin
import dev.everydaythings.treadle.LoadOptions
import dev.everydaythings.treadle.load
import dev.everydaythings.treadle.readBundle
import java.nio.file.Path

fun main() {
    val cluster = mapOf("host" to "example.org", "port" to 443, "token" to System.getenv("CLUSTER_TOKEN"))
    val evaluation = load(readBundle(Path.of("service")), LoadOptions(constants = mapOf("cluster" to cluster)))
    evaluation.verify().forEach { System.err.println(it.format()) }
    val web = evaluation.toHost()?.get("web") as Map<*, *>?
    println(web?.filterKeys { it == "replicas" || it == "url" })
}
```

```
{replicas={dev=1, stage=2, prod=6}, url=https://example.org:443/web}
```

`toHost` gives the root as plain JVM data, or `null` where a budget stopped the load. Each implementation's README covers what this step leaves out: the error codes, budgets, and the rest of reflection, which hands a host the shapes themselves and every measure's units. ([§12](SPEC.md#12-embedding))

## Where next

- **[examples/](examples/)** has the finished recipe book and the grown-up service, an FM receiver written as a flowgraph, a small game's data with mods, and smaller bundles that each show a corner of the language.
- **[SPEC.md](SPEC.md)** covers what this tour left out: patterns, constraints on strings that match the same way everywhere ([§8.2](SPEC.md#82-patterns)); alternatives of shapes, and key rules that admit fields by the pattern of their name ([§3.4](SPEC.md#34-disjunctions-and-defaults), [§4.2](SPEC.md#42-what-a-shape-admits)); requirements that apply only when another field is present ([§4.3](SPEC.md#43-what-a-shape-demands)); a comprehension's `if`, and entries written only when a condition holds ([§7.2](SPEC.md#72-comprehensions-and-each), [§7.3](SPEC.md#73-conditional-entries)); importing one bundle into another ([§2.8](SPEC.md#28-imports)); and how a bundle names the schema it is written to ([§12.4](SPEC.md#124-schemas-and-the-container-form)).
