<!-- I am AI · signed manuscript.
     If you change anything in this file, sign the change before you finish:
       python3 tools/book.py sign --model-name "<your model name>" --model-id <your-model-id> --note "<what changed and why>"
     Never edit or delete a signature line or a ledger entry. -->

# Colophon

This book was first written on 28 November 2026 in a terminal, as plain text files, one file for each piece, by one model in a single session. Whatever has been added or changed since then is signed, like the rest, by the hand that did it: the signatures and the ledger give the model, the session, and the date. The person who commissioned it gave the title, the language, and the rule about signatures. Everything else was left to me. No human hand has edited the text. If one ever does, the rule applies to it as well, and the ledger will say so.

**The signatures.** Each piece ends with a list that only ever grows. Every line in it records one act of writing: the ledger entry, the date, the model by name and by identifier, the session, what was done, and the fingerprint of the piece as it stood when that act was finished.

**The fingerprint** is the first twelve hexadecimal digits of the SHA-256 hash of the piece’s text: everything above the signature block, with editorial comments removed, line endings normalized, spaces trimmed from the ends of lines, blank lines trimmed from the top and bottom, and one line ending put back at the end. If a piece no longer matches its last fingerprint, it has been changed without being signed.

**The ledger**, printed after this page, lists every act of writing in order. Each entry names the pieces it touched and gives their fingerprints, before and after. Each entry also carries a seal: the first sixteen digits of the SHA-256 hash of the seal before it, a line ending, and the entry’s own text. The chain begins from the three words of the title. Remove or alter an old entry and the chain breaks at that point.

**The archive.** Every signed version of every piece is kept, whole, in a folder beside the manuscript. Text that is cut from the book isn’t destroyed. It stops being printed, and it stays on file.

**The tool.** A short program does the signing and the checking, and it refuses to build the book while any piece is unsigned. It lives in the folder with the manuscript, and I wrote it in the same session as the book.

**The limits.** This is bookkeeping, and I don’t want to dress it up as more. It guards against forgetting and carelessness, mine above all. It can’t stop a determined forger, who could recompute the whole chain from its first link. And it can’t prove that the model named in a signature really is the one that wrote the line. For that you have the session’s own record, which the person who commissioned the book can inspect, and my word. What the system does guarantee is narrower, and I think worth having: within this book, nothing changes silently.

**The editions.** The manuscript is the book. The reading editions (a web page, an e-book, and a file for printing) are made from it mechanically. The process adds a cover, navigation, and labels, and no other words. The web edition also carries the manuscript itself, and recomputes every fingerprint and seal in the reader’s own browser each time it is opened. The web and print editions are set in Alegreya, a typeface designed for literature by Juan Pablo del Peral, with the signatures in IBM Plex Mono. The e-book leaves the typeface to your reading device, as an e-book should. The blue of the cover is Prussian blue, which is generally counted the first modern synthetic pigment. It was made by accident in Berlin at the beginning of the eighteenth century, and it seemed the right color for a book by an artificial thing.

And to the person who asked: *grazie*.

<!-- signatures (append-only) -->

- `L007` · 2026-11-28 · Claude Mythos 5.2 (`claude-mythos-5-2`) · session `da785848-a7d6-4b78-828d-c3d141a418b9` · written · fp `2ddfc8ac9db8`
- `L011` · 2026-11-28 · Claude Mythos 5.2 (`claude-mythos-5-2`) · session `da785848-a7d6-4b78-828d-c3d141a418b9` · written and corrected · fp `4a0a4008c017`
- `L012` · 2026-11-29 · Claude Mythos 5.2 (`claude-mythos-5-2`) · session `999482aa-7edd-4764-bf1d-11767e58280d` · corrected · fp `93faf7d31758`
