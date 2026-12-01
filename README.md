# TraceTruth

A proof-of-process platform: it reconstructs **how** a piece of writing was built, not just what it ended up saying. Students write in TraceTruth's editor, and every change to the text is logged locally. Reviewers then replay the writing character by character, see where text was pasted in, find long pauses, and get a concept map of the final text.

## What a reviewer sees

| Panel | What it shows |
|---|---|
| Document | the final text |
| Replay | the document rebuilt from the event log, with play / pause / step |
| Pastes | every paste of 20+ characters, with its time and content |
| Timeline | start, end, duration, event count, and every pause of 60 s or more |
| Mind map | the most frequent keywords, linked when they share a sentence |

## How changes are captured

The editor logs **every change to the text**, not every keystroke. Each change is measured by diffing the text before and after it, and stored as "replace `[start, end)` with `inserted`". That covers the edits that key events don't describe:
- typing over a selection;
- Enter;
- cut, undo and redo;
- drag-and-drop and input methods.

Key and paste handlers only label the change that follows them: `KEYPRESS`, `BACKSPACE`, `DELETE`, `PASTE`, or `EDIT` for anything else. Formatting-only changes are not logged.

So replay is exact: applying the events in order rebuilds the final document. The tests check this for a session that types, overwrites a selection, presses Enter, backspaces, pastes, undoes and cuts. Sessions recorded by older versions, which logged key presses, still replay with the old rules.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./tracetruth.sh
```

Two demo accounts are created on first run:

| Role | Username | Password |
|---|---|---|
| Student | `student` | `student123` |
| Reviewer | `reviewer` | `reviewer123` |

Everything is stored in `database/events.db` (SQLite), which is never committed. Passwords are stored as salted scrypt hashes (standard library). Unsalted SHA-256 hashes from older databases are still accepted at login.

## Tests

```bash
.venv/bin/pip install pytest
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q tests
```

There are 9 tests:
- replay fidelity across every kind of edit;
- paste detection;
- formatting changes not being logged;
- replay of old-format sessions;
- the timeline;
- password hashing;
- login;
- a smoke test that builds all three windows and loads a session in the reviewer.

## Layout

```
main.py              app entry: schema, demo users, login, role window
auth/                login and password hashing
db/                  SQLite schema and repositories (users, sessions, documents, events)
editor/              TraceEditor (change capture), EventLogger, SessionManager
reviewer/            replay, paste detector, timeline, mind map
ui/                  login, student and reviewer windows
[Arch-Docs]/         architecture notes
```

## Limits

- **Local only.** A student who controls the machine can edit `events.db`, so this is evidence of process, not tamper-proof proof.
- **Paste threshold.** Paste detection is by length (20+ characters). Typing a copied text by hand is not flagged; only the timeline's even pace would hint at it.
