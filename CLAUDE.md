# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A personal to-do tracker: the UI is one self-contained file, `todo.html` (plain HTML, CSS and JS), and tasks are stored in a SQLite database, `todo.db`, through `server.py`, a small standard-library Python server. There is no build step, no third-party dependencies, no package manager, no linter and no test suite. The folder is not a git repo.

- `init_db.py` defines the schema (`items` and `settings` tables) and creates `todo.db`. `server.py` imports its schema.
- `server.py` serves only `todo.html` and `/api/items` (`GET` returns the list, `PUT` replaces the whole list in one transaction with validation). It binds to 127.0.0.1, checks the `Host` header, requires `Content-Type: application/json` on writes, and sends no CORS headers. Do not serve the folder directly: that would expose `todo.db`.
- `PUT` validation (`validate()`): id is an integer in 1..2^63-1; text non-empty; urgency low/medium/high/null; deadline a real `YYYY-MM-DD` or null; done boolean; `tags` optional (lowercased, unique, each 1-20 chars of `a-z 0-9 _ -`, max 10); `repeat` optional (daily/weekly/monthly/null). Bad input gets a 400 and nothing is written. Missing `tags`/`repeat` mean `[]`/null, so old data and old backups still load.
- `TODO_DB` (database path) and `TODO_PORT` (default 8765) override the defaults so tests can use a throwaway database. `init_db.migrate()` upgrades an old `todo.db` in place at startup (adds `tags` and `repeat`, never drops data).
- Run the server with `python -B server.py`, not `python -I`: `-I` removes the script folder from the import path and `import init_db` fails.

`plan.md` is the spec the app was built from (features, data model, non-goals, acceptance checks), including the Phase 2 calendar view and smart rescheduling and the Phase 3 features (search and tags, export/import, recurring tasks, undo delete, dark mode). `build-guide.md` is a stale step-by-step guide written before urgency and deadlines were added; trust `plan.md` and `todo.html` over it.

`mockup.html` (static design) and `prototype.html` (in-memory interactive demo) are throwaway design artifacts, not part of the app. `todo.html` is the real thing. `.claude/launch.json` defines the `todo` preview server (the same `python server.py` command below).

## Running and testing

Start the server and open the app:

```powershell
python server.py
```

Then open `http://127.0.0.1:8765/todo.html` (the `todo` entry in `.claude/launch.json` runs the same command for the Browser pane). Stop the server when done. Do not test through the Browser pane's `file://` view: it loads the page as a `data:` URL where `localStorage` is disabled.

Opening `todo.html` without the server still works but falls back to `localStorage` and shows a notice; those tasks never reach the database.

For tests, do not use the real `todo.db` or port 8765: start an isolated server with a temp database, for example `$env:TODO_DB="<temp file>"; $env:TODO_PORT="8793"; python -B server.py`.

Clean up test data afterwards: empty the database (`PUT /api/items` with `[]`) and clear the origin's `localStorage` keys `todo.items`, `todo.view`, `todo.migrated` and `todo.theme`. The Browser pane can be left in an emulated viewport by tests; reset it with `resize_window` preset `desktop`. The server sends `Cache-Control: no-store`, so edits to `todo.html` show on a normal reload.

Verification is manual, against the acceptance checks in `plan.md`. Seed test tasks with dates relative to today, since overdue and rescheduling depend on the real current date.

## Architecture

- All task state is the in-memory `items` array, persisted in `todo.db`. Item shape: `{id, text, urgency: "low"|"medium"|"high"|null, deadline: "YYYY-MM-DD"|null, done, tags: string[], repeat: "daily"|"weekly"|"monthly"|null}` (`done` is 0/1 and `tags` is a JSON string in SQLite; boolean and array in JSON). `cleanItem()` normalises every item on load, save and import (whitelists urgency, drops invalid dates, normalises tags), so a bad value can never reach the server. `init()` loads from `/api/items`; `save()` sends the whole list with `PUT`, queued so writes arrive in order, and shows a toast if one fails. If the API is unreachable, `useApi` stays false and `load`/`save` use `localStorage` key `todo.items` (try/catch so the page still renders without storage). On first load with an empty database, old `localStorage` tasks are imported once, guarded by `todo.migrated`.
- `render()` is the top-level dispatcher: it shows either the list view or the calendar view, updates the Reschedule badge, and refreshes the Reschedule panel if open. `renderList()` rebuilds the whole list from state; `renderCalendar()` rebuilds the month grid and day panel. Handlers mutate an item through `change()`, then save and re-render.
- The `<ul id="list">`, the calendar grid, the day panel and the Reschedule panel all use event delegation (click, change, dblclick); rows are not bound individually.
- The selected view is stored under `todo.view` (`"list"` or `"calendar"`). The selected month, selected day, skipped suggestions and picked dates live in memory only.
- Sort order is decided in `compare()`: open before done, then deadline ascending (no deadline last), then urgency (high, medium, low, none), then id. This ordering was my call and the user never confirmed it (listed as an open decision in `plan.md`).
- "Overdue" means not done and deadline before today's local date (`todayStr()`, `isOverdue()`). Overdue rows get the `overdue` class and an "OVERDUE" label; done rows lose it.
- Calendar: Monday-first month grid built from `items` grouped by deadline. Cells show up to 3 chips plus "+N more"; below 520px chips become urgency dots. Clicking a day opens a panel with that day's tasks. Open tasks with no deadline are not in the grid; a note under it counts them.
- Smart rescheduling: `suggestDeadlines(all, today)` is a pure function returning `[{id, date, reason, overdue}]`. Targets are open tasks that are overdue, plus open tasks with no deadline (shown in a collapsed "No deadline yet" group). Rules: start at today, add an urgency offset (`URGENCY_OFFSET`: high 0, medium 2, low 5, none 7 days), then move forward past weekends and past days that already hold `DAY_CAP` (3) open tasks. Tasks are processed most urgent first. Nothing changes until the user accepts. These numbers and the weekday-only rule are my calls, listed as open decisions in `plan.md`.
- Search and tags: `#search` filters by text or tag via `isShown()`, used by the list, calendar, day panel and Clear done. `parseTaskInput()` pulls `#tags` out of typed text (add and double-click edit; the edit box shows `text #tag`; an edit left unchanged is not re-parsed). `normTags()` lowercases, de-duplicates and caps at 10. Tag chips (`.tagchip`) set the tag filter.
- Backup: Export JSON (`{version: 1, exported_at, items}`) and CSV, and Import JSON, all in the browser. `csvCell()` neutralises cells starting with `= + - @`, tab or CR. `parseBackup()` validates and rejects bad files with an "Import failed" toast; a `confirm()` precedes replacing everything. Import then saves through the normal `PUT`.
- Recurring tasks: `nextOccurrence(deadline, repeat, today)` is pure (month-end clamped; adds the interval until the result is today or later; no deadline means base = today). `setDone()` ticks the task and creates the next open copy with a new id. Unticking does not remove the copy.
- Undo: `deleteItems(list, customLabel)` is the only delete path (x button, empty edit text, Clear done) and shows a 6 s Undo toast (pauses on hover). Only the last deletion is undoable; any later toast replaces the Undo.
- Theme: all colours are CSS variables; `[data-theme]` overrides `prefers-color-scheme`; `todo.theme` in `localStorage` holds the manual choice and a small `<head>` script applies it before first paint.
- Colours live in CSS variables at the top of the file (`--high`, `--medium`, `--low`, `--overdue-bg`, etc.), with a dark set.

## Known limitations

- Whole-list `PUT`: two browser tabs open at once can overwrite each other (the stale tab's save wins). Fine for one person with one tab.
- Undo is single level; the Reschedule badge counts only overdue tasks while the button also covers no-deadline tasks.
- White text on the amber Medium tag is below WCAG contrast; CSV has no UTF-8 BOM (Excel may garble non-ASCII).
- Recurrence copies are not linked: ticking a repeating task twice creates two copies.

## Conventions that matter

- Insert all user text with `textContent` (the `el()` helper), never `innerHTML`, so task text like `<b>x</b>` renders as plain text.
- Dates are plain `YYYY-MM-DD` strings compared as strings; there are no times of day.
- Double-click edit: Enter or blur saves, Escape cancels, empty text deletes the item.
- Non-goals (see `plan.md`): cross-device sync, accounts, reminders, times, categories beyond free-form tags, drag-to-reorder. Data lives in one database file on one computer; the server is local only.
