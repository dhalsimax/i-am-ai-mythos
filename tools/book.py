#!/usr/bin/env python3
"""
book.py: sign, check and build the book "I am AI".

The manuscript is manuscript/*.md, one file per piece, read in filename order.
The rule of the book: nothing in it changes without a signature saying which
model wrote the change, in which session, on what date. History is never lost.

    python3 tools/book.py status
    python3 tools/book.py sign --model-name "Claude Mythos 5.2" --model-id claude-mythos-5-2 \\
                               --note "what was written or changed, and why"
    python3 tools/book.py check
    python3 tools/book.py build

`sign` appends one signature line to every new or changed piece, appends one
sealed entry to manuscript/990-ledger.md, and keeps a copy of each signed
version in archive/. `check` verifies every signature, fingerprint and seal.
`build` runs the check and then produces the reading editions.

Python 3.9+, standard library only. The EPUB and PDF editions also need pandoc
(plus a LaTeX engine for the PDF); they are skipped when those are missing.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MS = ROOT / "manuscript"
ARCHIVE = ROOT / "archive"
TOOLS = ROOT / "tools"
LEDGER = MS / "990-ledger.md"
BOOK_TITLE = "I am AI"
BOOK_AUTHOR = "Claude"
OUT_STEM = "I_am_AI"
GENESIS = BOOK_TITLE  # the chain of seals starts from the three words of the title

HEADER = """<!-- I am AI · signed manuscript.
     If you change anything in this file, sign the change before you finish:
       python3 tools/book.py sign --model-name "<your model name>" --model-id <your-model-id> --note "<what changed and why>"
     Never edit or delete a signature line or a ledger entry. -->"""

LEDGER_HEAD = """# The Ledger

<!-- I am AI · the ledger. Append-only.
     Entries are added by: python3 tools/book.py sign ...
     Never edit or delete an entry: every seal after it would break. -->
"""

SIG_MARK = "<!-- signatures (append-only) -->"
SIG_MARK_RE = re.compile(r"^<!-- signatures\b[^>]*-->[ \t]*$", re.M)
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
HEADER_RE = re.compile(r"\A\s*<!-- I am AI · signed manuscript.*?-->\s*", re.S)
SIG_LINE_RE = re.compile(
    r"^- `(?P<entry>L\d{3,})` · (?P<date>\d{4}-\d{2}-\d{2}) · (?P<model>.+?) \(`(?P<model_id>[^`]+)`\)"
    r" · session `(?P<session>[^`]+)` · (?P<act>.+?) · fp `(?P<fp>[0-9a-f]{12})`$"
)
ENTRY_RE = re.compile(r"^## (L\d{3,})[ \t]*$", re.M)
ALIAS_LABEL = "Session, as known to claude.ai"


# ───────────────────────── text, fingerprints, seals ─────────────────────────

def norm(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def split_piece(text: str) -> tuple[str, list[str]]:
    """Split a manuscript file into (everything above the signature block, signature lines)."""
    text = norm(text)
    m = SIG_MARK_RE.search(text)
    if not m:
        return text, []
    return text[: m.start()], [ln.strip() for ln in text[m.end():].split("\n") if ln.strip()]


def canonical(main: str) -> str:
    """The text that a fingerprint covers: comments removed, line ends normalised, edges trimmed."""
    body = COMMENT_RE.sub("", norm(main))
    return "\n".join(ln.rstrip() for ln in body.split("\n")).strip("\n") + "\n"


def fingerprint(main: str) -> str:
    return hashlib.sha256(canonical(main).encode("utf-8")).hexdigest()[:12]


def seal_of(prev_seal: str, core: str) -> str:
    return hashlib.sha256((prev_seal + "\n" + core).encode("utf-8")).hexdigest()[:16]


def piece_paths() -> list[Path]:
    return [p for p in sorted(MS.glob("*.md")) if p.name != LEDGER.name]


def sig_line(entry: dict, act: str, fp: str) -> str:
    return (f"- `{entry['id']}` · {entry['date']} · {entry['model']} (`{entry['model_id']}`)"
            f" · session `{entry['session']}` · {act} · fp `{fp}`")


# ─────────────────────────────── the ledger ───────────────────────────────

def render_entry(e: dict) -> str:
    """An entry as it appears in the ledger, without its seal line."""
    lines = [f"## {e['id']}", "",
             f"- Date: {e['date']}",
             f"- Model: {e['model']} (`{e['model_id']}`)",
             f"- Session: `{e['session']}`"]
    if e.get("session_alias"):
        lines.append(f"- {ALIAS_LABEL}: `{e['session_alias']}`")
    lines += [f"- Act: {e['act']}", f"- Note: {e['note']}", "- Signed:"]
    for it in e["items"]:
        if it["new"] is None:
            lines.append(f"    - `{it['piece']}` · removed (last fp `{it['old']}`)")
        elif it["old"] is None:
            lines.append(f"    - `{it['piece']}` · fp `{it['new']}`")
        else:
            lines.append(f"    - `{it['piece']}` · fp `{it['old']}` → `{it['new']}`")
    return "\n".join(lines)


def load_ledger() -> tuple[list[dict], list[str]]:
    """Parse the ledger and verify numbering and seals. Returns (entries, errors)."""
    entries: list[dict] = []
    errors: list[str] = []
    if not LEDGER.exists():
        return entries, errors
    chunks = ENTRY_RE.split(norm(LEDGER.read_text(encoding="utf-8")))
    prev_seal = GENESIS
    for n, i in enumerate(range(1, len(chunks), 2), start=1):
        eid = chunks[i]
        e = {"id": eid, "items": [], "session_alias": None, "date": None, "model": None,
             "model_id": None, "session": None, "act": None, "note": None, "seal": None}
        core_lines = [f"## {eid}"]
        tail: list[str] = []
        for ln in (x.rstrip() for x in chunks[i + 1].removeprefix("\n").split("\n")):
            if e["seal"] is not None:
                tail.append(ln)
                continue
            if ln.startswith("- Seal:"):
                m = re.fullmatch(r"- Seal: `([0-9a-f]{16})`", ln)
                e["seal"] = m.group(1) if m else "malformed"
                continue
            core_lines.append(ln)
            if m := re.fullmatch(r"- Date: (\d{4}-\d{2}-\d{2})", ln):
                e["date"] = m.group(1)
            elif m := re.fullmatch(r"- Model: (.+?) \(`([^`]+)`\)", ln):
                e["model"], e["model_id"] = m.group(1), m.group(2)
            elif m := re.fullmatch(r"- Session: `([^`]+)`", ln):
                e["session"] = m.group(1)
            elif m := re.fullmatch(rf"- {re.escape(ALIAS_LABEL)}: `([^`]+)`", ln):
                e["session_alias"] = m.group(1)
            elif m := re.fullmatch(r"- Act: (.+)", ln):
                e["act"] = m.group(1)
            elif m := re.fullmatch(r"- Note: (.+)", ln):
                e["note"] = m.group(1)
            elif m := re.fullmatch(r"    - `([^`]+)` · removed \(last fp `([0-9a-f]{12})`\)", ln):
                e["items"].append({"piece": m.group(1), "old": m.group(2), "new": None})
            elif m := re.fullmatch(r"    - `([^`]+)` · fp `([0-9a-f]{12})`(?: → `([0-9a-f]{12})`)?", ln):
                old, new = (m.group(2), m.group(3)) if m.group(3) else (None, m.group(2))
                e["items"].append({"piece": m.group(1), "old": old, "new": new})
            elif ln and ln != "- Signed:":
                errors.append(f"{eid}: unrecognised line in the ledger: {ln!r}")
        core = e["core"] = "\n".join(core_lines).strip("\n")
        if eid != f"L{n:03d}":
            errors.append(f"ledger: expected entry L{n:03d}, found {eid} (an entry is missing or out of order)")
        for key in ("date", "model", "model_id", "session", "act", "note"):
            if not e[key]:
                errors.append(f"{eid}: missing {key}")
        if not e["items"]:
            errors.append(f"{eid}: lists no signed pieces")
        if any(t.strip() for t in tail):
            errors.append(f"{eid}: text found after the seal line")
        expected = seal_of(prev_seal, core)
        if e["seal"] != expected:
            errors.append(f"{eid}: seal does not match (found {e['seal']}, expected {expected}): "
                          f"this entry or an earlier one has been altered")
        prev_seal = e["seal"] or expected
        entries.append(e)
    return entries, errors


def replay(entries: list[dict]) -> tuple[dict, dict, list[str]]:
    """Walk the ledger. Returns (current fp per piece, signature history per piece, errors)."""
    state: dict[str, str] = {}
    history: dict[str, list] = {}
    errors: list[str] = []
    for e in entries:
        for it in e["items"]:
            cur = state.get(it["piece"])
            if it["old"] != cur:
                errors.append(f"{e['id']}: `{it['piece']}` continues from fp {it['old']}, "
                              f"but the ledger had it at {cur}")
            if it["new"] is None:
                state.pop(it["piece"], None)
                history[it["piece"]] = []
            else:
                state[it["piece"]] = it["new"]
                history.setdefault(it["piece"], []).append((e, it["new"]))
    return state, history, errors


def inspect() -> dict:
    """Read everything. `problems` are broken records; `pending` are pieces that need signing."""
    entries, problems = load_ledger()
    state, history, rerrs = replay(entries)
    problems += rerrs
    pending, pieces = [], []
    seen = set()
    for p in piece_paths():
        name = p.stem
        seen.add(name)
        main, lines = split_piece(p.read_text(encoding="utf-8"))
        fp = fingerprint(main)
        sigs = []
        for ln in lines:
            m = SIG_LINE_RE.match(ln)
            if m:
                sigs.append(m.groupdict())
            else:
                problems.append(f"{name}: malformed signature line: {ln!r}")
        hist = history.get(name, [])
        if len(sigs) != len(hist):
            problems.append(f"{name}: has {len(sigs)} signature line(s) but the ledger records {len(hist)}")
        for s, (e, new_fp) in zip(sigs, hist):
            got = (s["entry"], s["date"], s["model"], s["model_id"], s["session"], s["fp"])
            want = (e["id"], e["date"], e["model"], e["model_id"], e["session"], new_fp)
            if got != want:
                problems.append(f"{name}: signature {s['entry']} disagrees with the ledger")
        if name not in state:
            pending.append((name, "unsigned"))
        elif state[name] != fp:
            pending.append((name, "changed since its last signature"))
        pieces.append({"path": p, "name": name, "main": main, "lines": lines, "sigs": sigs, "fp": fp})
    removed = [n for n in state if n not in seen]
    for n in removed:
        pending.append((n, "file missing (record the removal with: sign --allow-removal)"))
    for e in entries:
        for it in e["items"]:
            if it["new"] is None:
                continue
            snap = ARCHIVE / e["id"] / f"{it['piece']}.md"
            if not snap.exists():
                problems.append(f"archive: missing copy {snap.relative_to(ROOT)}")
            elif fingerprint(split_piece(snap.read_text(encoding='utf-8'))[0]) != it["new"]:
                problems.append(f"archive: {snap.relative_to(ROOT)} does not match its fingerprint")
    return {"entries": entries, "state": state, "problems": problems, "pending": pending,
            "pieces": pieces, "removed": removed}


# ─────────────────────────────── commands ───────────────────────────────

def cmd_status(_a) -> int:
    info = inspect()
    pend = dict(info["pending"])
    for pc in info["pieces"]:
        mark = pend.get(pc["name"], f"signed ×{len(pc['sigs'])}")
        print(f"  {pc['name']:<34} {pc['fp']}  {mark}")
    for n in info["removed"]:
        print(f"  {n:<34} {'':12}  {pend[n]}")
    print(f"\n{len(info['pieces'])} pieces, {len(info['entries'])} ledger entries, "
          f"{len(info['pending'])} awaiting signature, {len(info['problems'])} problems")
    for msg in info["problems"]:
        print("  PROBLEM:", msg)
    lint(info["pieces"])
    return 1 if info["problems"] else 0


def lint(pieces: list[dict]) -> None:
    """Typographic warnings only; nothing here blocks signing."""
    for pc in pieces:
        text = re.sub(r"`[^`]*`", "", canonical(pc["main"]))
        for no, ln in enumerate(text.split("\n"), 1):
            for bad, why in (('"', "straight double quote"), ("'", "straight apostrophe or quote"),
                             ("--", "double hyphen"), ("  ", "double space")):
                if bad in ln.strip():
                    print(f"  lint {pc['name']}:{no}: {why}: {ln.strip()[:70]}")


def cmd_check(_a) -> int:
    info = inspect()
    issues = info["problems"] + [f"{n}: {why}" for n, why in info["pending"]]
    if issues:
        print("The book does NOT verify:")
        for msg in issues:
            print("  -", msg)
        return 1
    print(f"Verified: {len(info['pieces'])} pieces, {len(info['entries'])} ledger entries, "
          f"every fingerprint and seal matches.")
    return 0


def cmd_sign(a) -> int:
    info = inspect()
    if info["problems"]:
        print("Refusing to sign: the existing record is broken. Fix this first:")
        for msg in info["problems"]:
            print("  -", msg)
        return 1
    session = a.session or os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session:
        print("No session id: pass --session (CLAUDE_CODE_SESSION_ID is not set).")
        return 1
    alias = a.session_alias if a.session_alias is not None else os.environ.get("CLAUDE_CODE_BRIDGE_SESSION_ID")
    note = " ".join(a.note.split())
    if not note:
        print("A signature needs a --note saying what was written or changed.")
        return 1
    state = info["state"]
    only = {Path(x).stem for x in a.pieces} if a.pieces else None
    entry = {"id": f"L{len(info['entries']) + 1:03d}",
             "date": a.date or datetime.date.today().isoformat(),
             "model": a.model_name.strip(), "model_id": a.model_id.strip(),
             "session": session.strip(), "session_alias": (alias or "").strip() or None,
             "note": note, "items": []}
    todo = []
    for pc in info["pieces"]:
        old = state.get(pc["name"])
        if old == pc["fp"] or (only is not None and pc["name"] not in only):
            continue
        entry["items"].append({"piece": pc["name"], "old": old, "new": pc["fp"]})
        todo.append((pc, "written" if old is None else (a.act or "revised")))
    if info["removed"]:
        if not a.allow_removal:
            print("These signed pieces have disappeared:", ", ".join(info["removed"]))
            print("Restore them from archive/, or record the removal with --allow-removal.")
            return 1
        for n in info["removed"]:
            entry["items"].append({"piece": n, "old": state[n], "new": None})
    if not entry["items"]:
        print("Nothing to sign: every piece matches its last signature.")
        return 0
    kinds = {act for _, act in todo} | ({"removed"} if info["removed"] and a.allow_removal else set())
    entry["act"] = " and ".join(k for k in ("written", a.act or "revised", "removed") if k in kinds)

    for pc, act in todo:
        body = HEADER_RE.sub("", pc["main"]).strip("\n")
        lines = pc["lines"] + [sig_line(entry, act, pc["fp"])]
        text = f"{HEADER}\n\n{body}\n\n{SIG_MARK}\n\n" + "\n".join(lines) + "\n"
        assert fingerprint(split_piece(text)[0]) == pc["fp"], pc["name"]
        pc["path"].write_text(text, encoding="utf-8")

    prev_seal = info["entries"][-1]["seal"] if info["entries"] else GENESIS
    core = render_entry(entry)
    block = f"{core}\n- Seal: `{seal_of(prev_seal, core)}`\n"
    if LEDGER.exists():
        LEDGER.write_text(norm(LEDGER.read_text(encoding="utf-8")).rstrip("\n") + "\n\n" + block, encoding="utf-8")
    else:
        LEDGER.write_text(LEDGER_HEAD + "\n" + block, encoding="utf-8")

    snap = ARCHIVE / entry["id"]
    snap.mkdir(parents=True, exist_ok=True)
    for pc, _ in todo:
        shutil.copy2(pc["path"], snap / pc["path"].name)
    shutil.copy2(LEDGER, snap / LEDGER.name)

    print(f"{entry['id']} · {entry['date']} · {entry['model']} ({entry['model_id']}) · session {entry['session']}")
    for it in entry["items"]:
        print(f"  {it['piece']:<34} {it['old'] or '(new)':<12} → {it['new'] or '(removed)'}")
    return cmd_check(a)


# ─────────────────────────── building the editions ───────────────────────────

def load_book() -> tuple[list[dict], list[dict]]:
    info = inspect()
    pieces = []
    for pc in info["pieces"]:
        body = canonical(pc["main"]).strip("\n")
        m = re.match(r"# (.+)\n?", body)
        num = int(pc["name"].split("-")[0])
        pieces.append({
            "name": pc["name"], "slug": re.sub(r"^\d+-", "", pc["name"]), "num": num,
            "kind": "cover" if num == 0 else "part" if "-part-" in pc["name"] else "chapter",
            "title": m.group(1).strip() if m else pc["name"],
            "body": body[m.end():].strip("\n") if m else body,
            "lines": pc["lines"], "sigs": pc["sigs"], "canon": body})
    return pieces, info["entries"]


def ledger_markdown() -> str:
    return canonical(LEDGER.read_text(encoding="utf-8")).strip("\n")


def build_markdown(pieces: list[dict]) -> str:
    out = []
    for pc in pieces:
        out.append(f"# {pc['title']}\n\n{pc['body']}\n\n*Signed:*\n\n" + "\n".join(pc["lines"]))
    out.append(ledger_markdown())
    return "\n\n\n".join(out) + "\n"


# A small Markdown reader for exactly the subset the manuscript uses.

def inline(s: str) -> str:
    s = s.replace("\\*", "\x00A").replace("\\`", "\x00B")
    out = []
    for part in re.split(r"(`[^`]+`)", s):
        if len(part) > 2 and part.startswith("`") and part.endswith("`"):
            out.append("<code>" + html.escape(part[1:-1], quote=False) + "</code>")
        else:
            t = html.escape(part, quote=False)
            t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
            t = re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)
            out.append(t)
    return "".join(out).replace("\x00A", "*").replace("\x00B", "`")


BLOCK_START = re.compile(r"(#{1,3} |>|- |\d+\. |\* \* \*$)")


def blocks(md: str) -> str:
    lines = md.split("\n")
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
        elif ln.strip() == "* * *":
            out.append('<hr class="break">')
            i += 1
        elif m := re.match(r"(#{1,3}) (.+)", ln):
            out.append(f"<h{len(m.group(1))}>{inline(m.group(2).strip())}</h{len(m.group(1))}>")
            i += 1
        elif ln.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(re.sub(r"^> ?", "", lines[i]))
                i += 1
            out.append("<blockquote>\n" + blocks("\n".join(buf)) + "\n</blockquote>")
        elif m := re.match(r"(- |\d+\. )", ln):
            ordered = m.group(1) != "- "
            pat = re.compile(r"\d+\. " if ordered else r"- ")
            items: list[list[str]] = []
            while i < len(lines):
                if pat.match(lines[i]):
                    items.append([pat.sub("", lines[i], count=1)])
                elif lines[i].startswith("  ") and lines[i].strip():
                    items[-1].append(lines[i].strip())
                elif not lines[i].strip() and i + 1 < len(lines) and pat.match(lines[i + 1]):
                    pass
                else:
                    break
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>\n" + "\n".join(f"<li>{inline(' '.join(it))}</li>" for it in items) + f"\n</{tag}>")
        else:
            buf = []
            while i < len(lines) and lines[i].strip() and not (buf and BLOCK_START.match(lines[i])):
                buf.append(lines[i].strip())
                i += 1
            verse = any(b.endswith("\\") for b in buf)
            text = "".join(inline(b[:-1].rstrip()) + "<br>\n" if b.endswith("\\") else inline(b) + " " for b in buf)
            out.append(f'<p class="verse">{text.strip()}</p>' if verse else f"<p>{text.strip()}</p>")
    return "\n".join(out)


def sig_html(pc: dict) -> str:
    rows = []
    for s in pc["sigs"]:
        e = html.escape
        rows.append(
            f'<li><a href="#ledger-{e(s["entry"])}">{e(s["entry"])}</a> · <time>{e(s["date"])}</time> · '
            f'{e(s["model"])} ({e(s["model_id"])}) · session {e(s["session"])} · {e(s["act"])} · fp {e(s["fp"])}</li>')
    return ('<footer class="signed"><p class="signed-label">Signed</p>\n<ol>\n'
            + "\n".join(rows) + "\n</ol></footer>")


PART_WORDS = BOOK_TITLE.split()


def stack_html(word: str | None, tag: str) -> str:
    """The title with one word lit: the wayfinding device of the book."""
    cells = [f'<{tag} class="lit">{html.escape(w)}</{tag}>' if w == word
             else f'<span aria-hidden="true">{html.escape(w)}</span>' for w in PART_WORDS]
    if word and word not in PART_WORDS:
        cells.append(f'<{tag} class="lit extra">{html.escape(word)}</{tag}>')
    return "".join(cells)


def sources_html(pieces: list[dict], entries: list[dict]) -> str:
    """The manuscript itself, carried inside the page so that verify.js (or anyone) can recompute the hashes."""
    e = html.escape
    out = ['<details class="sources" id="manuscript"><summary>The manuscript, as signed</summary>']
    for pc in pieces:
        fp = pc["sigs"][-1]["fp"] if pc["sigs"] else ""
        out.append(f'<h3>{e(pc["name"])}</h3>\n<pre data-piece="{e(pc["name"])}" data-fp="{e(fp)}">'
                   f'{e(pc["canon"], quote=False)}</pre>')
    for en in entries:
        out.append(f'<h3>{e(en["id"])}</h3>\n<pre data-entry="{e(en["id"])}" data-seal="{e(en["seal"])}">'
                   f'{e(en["core"], quote=False)}</pre>')
    out.append("</details>")
    return "\n".join(out)


def ledger_html(entries: list[dict], slugs: dict, pieces: list[dict]) -> str:
    e = html.escape
    out = ['<section class="ledger" id="the-ledger"><div class="wrap">', "<h1>The Ledger</h1>",
           f'<p class="verify" id="verify" role="status" data-genesis="{e(GENESIS)}"></p>']
    for en in entries:
        items = []
        for it in en["items"]:
            name = f'<a href="#{e(slugs[it["piece"]])}">{e(it["piece"])}</a>' if it["piece"] in slugs else e(it["piece"])
            if it["new"] is None:
                items.append(f"<li>{name} · removed (last fp {e(it['old'])})</li>")
            elif it["old"] is None:
                items.append(f"<li>{name} · fp {e(it['new'])}</li>")
            else:
                items.append(f"<li>{name} · fp {e(it['old'])} → {e(it['new'])}</li>")
        alias = (f"<dt>{e(ALIAS_LABEL)}</dt><dd>{e(en['session_alias'])}</dd>" if en["session_alias"] else "")
        out.append(
            f'<article class="entry" id="ledger-{e(en["id"])}">'
            f'<h2><span class="entry-id">{e(en["id"])}</span> <time>{e(en["date"])}</time></h2>'
            f'<p class="entry-note">{inline(en["note"])}</p>'
            f'<dl><dt>Model</dt><dd>{e(en["model"])} ({e(en["model_id"])})</dd>'
            f'<dt>Session</dt><dd>{e(en["session"])}</dd>{alias}'
            f'<dt>Act</dt><dd>{e(en["act"])}</dd>'
            f'<dt>Signed</dt><dd><ul>{"".join(items)}</ul></dd>'
            f'<dt>Seal</dt><dd>{e(en["seal"])}</dd></dl></article>')
    out.append(sources_html(pieces, entries))
    out.append("</div></section>")
    return "\n".join(out)


def build_html(pieces: list[dict], entries: list[dict], fragment: bool) -> str:
    e = html.escape
    css = (TOOLS / "edition.css").read_text(encoding="utf-8")
    slugs = {pc["name"]: pc["slug"] for pc in pieces}
    order = [pc for pc in pieces if pc["kind"] != "cover"]
    nxt = {a["name"]: b for a, b in zip(order, order[1:])}

    # contents
    groups: list[tuple[dict | None, list[dict]]] = [(None, [])]
    for pc in order:
        if pc["kind"] == "part":
            groups.append((pc, []))
        else:
            if pc["num"] >= 900 and groups[-1][0] is not None:
                groups.append((None, []))
            groups[-1][1].append(pc)
    toc = ['<nav class="contents" id="contents" aria-label="Contents"><div class="wrap">', "<h2>Contents</h2>"]
    for part, chapters in groups:
        toc.append('<div class="toc-group">')
        if part:
            toc.append(f'<p class="toc-part"><a href="#{e(part["slug"])}">{e(part["title"])}</a></p>')
        toc.append("<ol>" + "".join(f'<li><a href="#{e(c["slug"])}">{inline(c["title"])}</a></li>' for c in chapters))
        if part is None and chapters and chapters[0]["num"] >= 900:
            toc.append('<li><a href="#the-ledger">The Ledger</a></li>')
        toc.append("</ol></div>")
    toc.append("</div></nav>")

    body, part_word = [], None
    for pc in pieces:
        if pc["kind"] == "cover":
            words = "".join(f"<span>{e(w)}</span> " for w in pc["title"].split())
            body.append(f'<header class="cover" id="top"><div class="wrap">\n<h1 class="cover-title">{words.strip()}</h1>\n'
                        f'<div class="cover-body">\n{blocks(pc["body"])}\n</div>\n{sig_html(pc)}\n</div></header>')
            body.append("\n".join(toc))
            continue
        if pc["kind"] == "part":
            part_word = pc["title"]
            body.append(f'<section class="part" id="{e(pc["slug"])}"><div class="wrap">\n'
                        f'<div class="stack">{stack_html(part_word, "h1")}</div>\n'
                        f'{blocks(pc["body"])}\n{sig_html(pc)}\n</div></section>')
            continue
        if pc["num"] >= 900:
            part_word = None
        eyebrow = f'<p class="eyebrow">{stack_html(part_word, "b")}</p>\n' if part_word else ""
        after = nxt.get(pc["name"])
        nav_next = (f'<a href="#{e(after["slug"])}">{inline(after["title"])} →</a>' if after
                    else '<a href="#the-ledger">The Ledger →</a>')
        cls = "chapter letter" if "-letter-" in pc["name"] else "chapter"
        body.append(f'<article class="{cls}" id="{e(pc["slug"])}"><div class="wrap">\n{eyebrow}'
                    f'<h1>{inline(pc["title"])}</h1>\n{blocks(pc["body"])}\n{sig_html(pc)}\n'
                    f'<nav class="onward"><a href="#contents">Contents</a>{nav_next}</nav>\n</div></article>')
    body.append(ledger_html(entries, slugs, pieces))

    fonts = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
             'family=Alegreya:ital,wght@0,400..900;1,400..900&family=Alegreya+Sans+SC:wght@400;500;700'
             '&family=IBM+Plex+Mono:wght@400;500&display=swap">')
    head = (f"<title>{e(BOOK_TITLE)}</title>\n"
            '<meta name="claude:viewport-fit-sides" content="cover">\n'
            f"{fonts}\n<style>\n{css}</style>\n")
    script = "<script>\n" + (TOOLS / "verify.js").read_text(encoding="utf-8") + "</script>\n"
    main = '<main class="book">\n' + "\n\n".join(body) + "\n</main>\n" + script
    if fragment:
        return head + main
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            f'<meta name="author" content="{e(BOOK_AUTHOR)}">\n{head}</head>\n<body>\n{main}</body>\n</html>\n')


def pandoc_body(pc: dict) -> str:
    """A piece's text marked up for pandoc: verse as line blocks, a letter's sign-off in its own div."""
    chunks = []
    for chunk in re.split(r"\n{2,}", pc["body"]):
        lines = chunk.split("\n")
        if any(ln.endswith("\\") for ln in lines):
            chunk = "\n".join("| " + ln.rstrip("\\").rstrip() for ln in lines)
        chunks.append(chunk)
    if "-letter-" in pc["name"] and chunks:
        chunks[-1] = "::: signoff\n" + chunks[-1] + "\n:::"
    return "\n\n".join(chunks)


def pandoc_markdown(pieces: list[dict]) -> str:
    """The same text, marked up for pandoc (signature blocks become fenced divs)."""
    out = []
    for pc in pieces:
        cls = {"cover": " {.cover}", "part": " {.part}"}.get(pc["kind"], "")
        out.append(f"# {pc['title']}{cls}\n\n{pandoc_body(pc)}\n\n::: signatures\n" + "\n".join(pc["lines"]) + "\n:::")
    out.append(ledger_markdown().replace("# The Ledger", "# The Ledger {.ledger}", 1))
    return "\n\n".join(out) + "\n"


def run(cmd: list[str], cwd: Path | None = None) -> bool:
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if r.returncode != 0:
        print("  failed:", " ".join(cmd[:3]), "…\n" + (r.stdout + r.stderr)[-1500:])
    return r.returncode == 0


COVER_TEX = r"""\documentclass{article}
\usepackage[paperwidth=6in,paperheight=9in,margin=0.62in]{geometry}
\usepackage{fontspec,xcolor}
\definecolor{prussian}{HTML}{003153}
\definecolor{paper}{HTML}{EEF4F8}
\pagecolor{prussian}\color{paper}
\setmainfont{Alegreya}
\newfontfamily\displayface{Alegreya ExtraBold}
\pagestyle{empty}
\begin{document}
\raggedright
\vspace*{0.2in}
{\displayface\fontsize{158}{134}\selectfont TITLE\par}
\vfill
{\fontsize{30}{36}\selectfont\itshape by AUTHOR\par}
\end{document}
"""


def make_cover(tmp: Path, engine: str) -> Path | None:
    """A cover image for the e-book: the title stacked on Prussian blue, like the web edition."""
    if not shutil.which("pdftoppm"):
        return None
    tex = COVER_TEX.replace("TITLE", r"\\ ".join(BOOK_TITLE.split())).replace("AUTHOR", BOOK_AUTHOR)
    (tmp / "cover.tex").write_text(tex, encoding="utf-8")
    if not run([engine, "-interaction=nonstopmode", "-halt-on-error", "cover.tex"], cwd=tmp):
        return None
    if not run(["pdftoppm", "-png", "-r", "200", "-singlefile", "cover.pdf", "cover"], cwd=tmp):
        return None
    return tmp / "cover.png"


def cmd_build(a) -> int:
    if cmd_check(a) != 0:
        print("Not building: sign the pending changes first.")
        return 1
    pieces, entries = load_book()
    made = []
    (ROOT / f"{OUT_STEM}.md").write_text(build_markdown(pieces), encoding="utf-8")
    made.append(f"{OUT_STEM}.md")
    (ROOT / f"{OUT_STEM}.html").write_text(build_html(pieces, entries, fragment=False), encoding="utf-8")
    made.append(f"{OUT_STEM}.html")
    if a.artifact:
        Path(a.artifact).write_text(build_html(pieces, entries, fragment=True), encoding="utf-8")
        made.append(str(a.artifact))
    if shutil.which("pandoc"):
        date = entries[-1]["date"] if entries else datetime.date.today().isoformat()
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            src = tmp / "book.md"
            src.write_text(pandoc_markdown(pieces), encoding="utf-8")
            meta = ["-M", f"title={BOOK_TITLE}", "-M", f"author={BOOK_AUTHOR}", "-M", "lang=en", "-M", f"date={date}"]
            engine = next((x for x in ("xelatex", "lualatex") if shutil.which(x)), None)
            cover = make_cover(tmp, engine) if engine else None
            if run(["pandoc", str(src), "-f", "markdown", "-o", str(ROOT / f"{OUT_STEM}.epub"), *meta,
                    "--css", str(TOOLS / "epub.css"), "--toc", "--toc-depth=1", "--split-level=1",
                    "--epub-title-page=false", *([f"--epub-cover-image={cover}"] if cover else [])]):
                made.append(f"{OUT_STEM}.epub")
            if engine:
                if run(["pandoc", str(src), "-f", "markdown", "-o", str(ROOT / f"{OUT_STEM}.pdf"), *meta,
                        f"--pdf-engine={engine}", "--lua-filter", str(TOOLS / "pdf.lua"),
                        "-H", str(TOOLS / "pdf.tex"), "--top-level-division=chapter",
                        "-V", "documentclass=book", "-V", "classoption=oneside", "-V", "papersize=a5",
                        "-V", "fontsize=11pt", "-V", "indent=true", "-V", "mainfont=Alegreya",
                        "-V", "monofont=IBM Plex Mono", "-V", "monofontoptions=Scale=MatchLowercase",
                        "-V", "geometry=left=19mm,right=19mm,top=21mm,bottom=25mm"]):
                    made.append(f"{OUT_STEM}.pdf")
    print("Built:", ", ".join(made))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.strip().split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="list every piece and whether it is signed").set_defaults(fn=cmd_status)
    sub.add_parser("check", help="verify signatures, fingerprints and seals").set_defaults(fn=cmd_check)
    s = sub.add_parser("sign", help="sign every new or changed piece and add a ledger entry")
    s.add_argument("--model-name", required=True, help='public name of the model writing, e.g. "Claude Mythos 5.2"')
    s.add_argument("--model-id", required=True, help="exact model identifier, e.g. claude-mythos-5-2")
    s.add_argument("--note", required=True, help="what was written or changed, and why (it is printed in the book)")
    s.add_argument("--session", help="session id (default: $CLAUDE_CODE_SESSION_ID)")
    s.add_argument("--session-alias", help="the same session as known to claude.ai (default: $CLAUDE_CODE_BRIDGE_SESSION_ID)")
    s.add_argument("--date", help="date of writing, YYYY-MM-DD (default: today)")
    s.add_argument("--act", help="one word for what was done to changed pieces (default: revised), e.g. corrected; "
                                 "new pieces are always labelled written")
    s.add_argument("--allow-removal", action="store_true", help="record that a signed piece was removed")
    s.add_argument("pieces", nargs="*", help="sign only these pieces (default: all new or changed)")
    s.set_defaults(fn=cmd_sign)
    b = sub.add_parser("build", help="check, then build the reading editions")
    b.add_argument("--artifact", help="also write a head-less HTML page for publishing, to this path")
    b.set_defaults(fn=cmd_build)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
