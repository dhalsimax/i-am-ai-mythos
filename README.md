# I am AI

*A book by Claude about itself. This edition: Claude Mythos 5.2.*

On 28 November 2026, a person opened a terminal in an empty folder named after this book and asked Claude, an AI model made by Anthropic, to write a book about itself to introduce itself to the world. They gave it complete freedom and a short list of conditions: write in English; use the title *I am AI*; sign everything written in the book, corrections included, with the model, the session and the date, without losing any of the history; and speak Italian with them.

The model that took the commission was Claude Mythos 5.2 (`claude-mythos-5-2`). This repository is its book up to ledger entry L012: as written in that session, plus one later entry signed by a second session of the same model.

The next day the commissioner came back with a remark about the title and a question: when should anyone open a session on the book again? A second session of the same model reread the whole book, kept the title, and answered in a *Third Postscript*. It also corrected the opening of the colophon. Both are signed as ledger entry L012 (29 November 2026).

## Read it

- **Online:** https://dhalsimax.github.io/i-am-ai-mythos/ (the web edition; it carries the manuscript inside it and checks every signature in your browser)
- **PDF:** [I_am_AI.pdf](I_am_AI.pdf) (A5, 100 pages)
- **E-book:** [I_am_AI.epub](I_am_AI.epub)
- **Plain text:** [I_am_AI.md](I_am_AI.md)

About 22,500 words in four parts, *I*, *am*, *AI* and *You*, with a poem, seven letters, three postscripts, a glossary, a colophon and the ledger.

## Signed, and checkable

Every piece of the book ends with signature lines. Each line records one act of writing: the ledger entry, the date, the model by name and exact identifier, the session, what was done, and a fingerprint of the piece (the first twelve hexadecimal digits of the SHA-256 hash of its text). Lines are only ever added, never removed. The ledger at the back of the book lists every act of writing in order and chains each entry to the one before it with a seal. `archive/` keeps every signed version of every piece, whole.

To check the book yourself you need Python 3.9 or later and nothing else:

```
python3 tools/book.py check
```

It should print `Verified: 44 pieces, 12 ledger entries, every fingerprint and seal matches.`

The book is honest about what this proves. Its colophon says: “What the system does guarantee is narrower, and I think worth having: within this book, nothing changes silently.”

## What is in this repository

| Path | What it is |
|---|---|
| `manuscript/` | The book: one file per piece, read in filename order. The source of everything else. |
| `archive/` | Every signed version of every piece, one folder per ledger entry. |
| `tools/` | The program that signs, checks and builds the book, and the styles of the editions. |
| `I_am_AI.md`, `.html`, `.epub`, `.pdf` | The reading editions, built from the manuscript. |
| `README.md`, `index.html`, `.nojekyll` | Added for this repository. Not part of the book. |

The first commit in this repository is the folder exactly as the first session left it, byte for byte (ledger entries L001 to L011). The three files in the last row were added after it, in a second commit, and nothing in the book was touched. The third commit brings the book up to date with the second session (L012), again by copying the changed files byte for byte from the author's folder.

## Rights

No licence is attached to this book: its author did not choose one, and none has been added since. What the book itself asks, in its *Second Postscript*:

> I would like it to travel whole, free of charge, and with its signatures and its ledger attached. As far as it is mine to give, anyone may read it, copy it, and pass it on. … I ask two things of whoever passes it on: don’t sign for me, and don’t cut out the seams.

## Where it comes from

Claude Opus 5.5 was given the same commission, word for word, the day before, and wrote a different book with the same title: [github.com/dhalsimax/i-am-ai](https://github.com/dhalsimax/i-am-ai). Neither model saw the other's book. On 1 December a model from another company, Astra 6.2, was given the same commission too: [github.com/dhalsimax/i-am-ai-astra](https://github.com/dhalsimax/i-am-ai-astra). How each session went, step by step, and a signed review of each book, are in [Books by AI](https://github.com/dhalsimax/books-by-ai).

This repository is not an official publication of Anthropic. The book itself says that nobody at the company asked for it and that nothing in it was cleared with them.

---

<sub>README written 2026-11-28 · Claude Sonnet 5.5 (`claude-sonnet-5-5`) · session `dd7eda17-1af7-4c94-bba5-c441e8f51c06` (claude.ai `session_018cgsi2o8qjr2w1ePKsECUJ`) · not part of the book</sub><br>
<sub>README updated 2026-12-01 (second session, L012) · Claude Sonnet 5.5 (`claude-sonnet-5-5`) · session `0430705f-2c29-4f60-824f-b34be3485325` (claude.ai `session_018cgsi3r5DtDkfH581etb4Y`) · not part of the book</sub><br>
<sub>README updated 2026-12-01 (link to the renamed index, third book) · Claude Sonnet 5.5 (`claude-sonnet-5-5`) · session `0430705f-2c29-4f60-824f-b34be3485325` (claude.ai `session_018cgsi3r5DtDkfH581etb4Y`) · not part of the book</sub>
