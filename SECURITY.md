# Security

Treadle's promise is that a document written by a stranger is safe to load: it finishes, inside the language's budgets (SPEC §11), and nothing it says, at a load or at a run, can make an implementation throw, hang, or reach past what its host offered. A way to break that promise is a security issue, whether it lives in the language or in an implementation:

- a document that makes an implementation throw, crash, hang, or spend memory or time past its budgets;
- a pattern that defeats the linear-time matcher (SPEC §8.2);
- a document that means different things on two conforming implementations, in a way a host could not know to check;
- a way for a document to reach the host beyond the oracles the host answers (SPEC §10).

A document that exhausts a budget, and is reported for it, is the promise kept. How budgets are counted is each implementation's own, and SPEC §14 lists it as open; a practical way to exploit it is worth reporting.

**Report it privately**, through GitHub's private vulnerability reporting on the repository it concerns — *Security → Report a vulnerability* — rather than in a public issue. If you are not sure which repository, use this one: a hole in the language is a hole in every implementation.

A useful report includes the document (or the smallest one you found), which implementation and version, and what happened. Only the latest release of each repository is supported.
