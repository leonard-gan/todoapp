# To-Do Tracker: Plan

A spec for Claude Code to build from. It describes what the app does and how to know it works.

## Purpose
A simple personal to-do list for one person. The user adds items, then sets how urgent each one is and when it is due.

## Technology
- The app is one file, `todo.html`, with HTML, CSS and plain JavaScript together. No libraries and no internet needed.
- Data is stored in a SQLite database, `todo.db` (schema in `init_db.py`), through a small local Python server, `server.py` (standard library only). Run `python server.py` and open `http://127.0.0.1:8765/todo.html`.
- Originally the app used only the browser's `localStorage` and opened by double-clicking. That still works as a fallback when the server is not running (a notice is shown), but those tasks stay in the browser and are not in the database.
- On first load with the server running, tasks already in the browser's `localStorage` are imported into an empty database once.

## Features

### Must have
1. **Add an item:** type a task and press Enter or click "+". Empty or whitespace-only input is ignored.
2. **Set urgency:** each item can be given an urgency of Low, Medium or High, shown as a coloured tag. It is optional and can be changed at any time after adding.
3. **Set a deadline:** each item can be given a due date (date only, no time). It is optional and can be changed or removed at any time.
4. **Mark done:** tick an item as done or not done. Done items look muted with a strikethrough.
5. **Delete an item.**
6. **Overdue warning:** an item that is not done and past its deadline is shown in red.
7. **Saving:** everything persists across page reloads.

### Sorting (my call, not yet confirmed)
The list sorts automatically by deadline (soonest first), then by urgency (High before Low). Items with no deadline go at the bottom. Done items go below open ones.

### Nice to have (only if simple)
- Edit an item's text by double-clicking it.
- Filter: All, Active, Done.
- "N items left" count and a "Clear done" button.

### Phase 2 features (planned, not yet built)

#### A. Calendar view
Lets the user see every deadline in a given month at a glance.

- A **List / Calendar** toggle at the top of the card. List is the default and is unchanged. The choice is remembered in `localStorage` under `todo.view`.
- Calendar shows one month as a 7-column grid (Sunday or Monday start, see Open decisions), with the month and year in a header.
- **Prev / Next** buttons move one month; a **Today** button jumps back to the current month. The current day is outlined.
- Each day cell shows the tasks due that day as small chips with the task text, truncated, tinted by urgency. Done tasks are muted with a strikethrough. Open overdue tasks use the same red highlight as the list. If a day has more than 3 tasks, show the first 3 and a "+N more" link.
- Clicking a day (or "+N more") opens a small panel listing all tasks due that day, with the same checkbox and delete controls as the list. Changes save and re-render both views.
- Tasks with no deadline do not appear in the grid. A line under the grid says "N tasks have no deadline" and clicking it switches to List view.
- Days from adjacent months in the grid are dimmed; their tasks are still shown.
- Rendering is derived from the same `todo.items` array. No new stored task fields. Task text is still inserted with `textContent`.
- Phone width: cells shrink and chips collapse to a coloured dot plus a count; tapping a day opens the same day panel.

#### B. Smart rescheduling
Suggests a new deadline for incomplete tasks that need one, and lets the user accept or reject each suggestion. It never changes a deadline without the user's click.

- A **Reschedule** button opens a panel. It is badged with the number of tasks that need attention, and is disabled when there are none.
- **Which tasks:** open (not done) tasks that are overdue. Open tasks with no deadline are listed in a separate, collapsed "No deadline yet" group.
- **How a suggestion is made** (a local rule-based heuristic, no AI service, no network):
  1. Start from today's local date, never earlier.
  2. Add an urgency offset: High +0 days (today), Medium +2 days, Low +5 days, no urgency +7 days.
  3. Move forward to the next day that has fewer than 3 open tasks due (counting both existing deadlines and suggestions already made in this pass), so work is spread out rather than piled onto one day.
  4. Skip Saturdays and Sundays (see Open decisions).
  5. Tasks are processed in the existing `compare()` order, so the most urgent get the earliest slots.
- Each row shows: task text, urgency tag, old deadline (struck through) and the suggested date, plus a one-line reason, for example "High urgency, moved to the next day with free capacity".
- Per-row actions: **Accept** (sets the deadline and saves), **Edit date** (a date picker to pick a different date, then accept) and **Skip** (hide for this session only). Also **Accept all**.
- After accepting, the item leaves the panel, the list and calendar re-render, and an overdue item with a future deadline loses its overdue styling.
- The suggestion logic lives in one pure function, for example `suggestDeadlines(items, today)`, returning `[{id, date, reason}]`, so it can be checked by calling it with fixed dates.
- No new stored task fields. The "Skip" state is in memory only.

### Phase 3 features (built, tested 2026-12-10)

Five features, built in this order. Shared contract first, then each feature.

**Data model additions.** Each item gets two new optional fields: `tags` (array of strings, default `[]`) and `repeat` (`"daily" | "weekly" | "monthly" | null`, default `null`). In SQLite these are columns `tags TEXT NOT NULL DEFAULT '[]'` (a JSON array) and `repeat TEXT` with a CHECK constraint. Existing databases are upgraded in place with `ALTER TABLE ... ADD COLUMN` and no data loss. The API still accepts items without these fields (treated as the defaults), so old browser-only tasks and old backups import cleanly. A tag is 1 to 20 characters of `a-z 0-9 _ -`, stored lowercase, at most 10 per task, no duplicates.

**Testability.** `server.py` reads the optional environment variables `TODO_DB` (database path) and `TODO_PORT` (port, default 8765) so tests can run on a throwaway database without touching `todo.db`.

#### 1. Search and tags
- A search box above the list filters by task text or tag, case-insensitive, as you type. It applies to both the list and the calendar view.
- Tags are typed inline: `Buy milk #home #weekly` creates the task "Buy milk" with tags `home` and `weekly`. The same works when editing a task by double-click (the edit box shows `text #tag`).
- Tags appear as small chips on each row. Clicking a chip filters by that tag; an active-filter chip with a clear (x) button shows above the list.
- Tags are inserted with `textContent` like all user text. `#` followed by invalid characters is left as plain text.

#### 2. Export and backup
- **Export JSON** downloads `todo-backup-YYYY-MM-DD.json` containing `{version: 1, exported_at, items}`. **Export CSV** downloads a CSV (columns id, text, urgency, deadline, done, tags, repeat; tags joined with `;`; values with commas or quotes escaped; cells starting with `=`, `+`, `-` or `@` prefixed with `'` to prevent spreadsheet formula injection).
- **Import JSON** reads a backup file, validates it, tells the user how many tasks will replace the current ones, asks to confirm, then replaces everything. Invalid files change nothing and show an error.
- Export and import are done in the browser. The existing `PUT /api/items` is the only write path.

#### 3. Recurring tasks
- Each row has a repeat control: None, Daily, Weekly, Monthly. A repeating task shows a small "repeats" label.
- Ticking a repeating task done keeps it as done and creates a new open copy (new id, same text, urgency, tags and repeat) with the next deadline: the old deadline plus 1 day, 7 days or 1 month (month-end clamped, so 31 Jan + 1 month is 28 or 29 Feb). If the task had no deadline, the base is today. If the result is before today, keep adding the interval until it is today or later. A toast says "Next one scheduled for ...".
- Unticking does not remove the created copy. Ticking again creates another copy (known limitation, documented).

#### 4. Undo delete
- Deleting a task (the x button in the list or day panel, clearing the text while editing, or "Clear done") shows a toast with an **Undo** button for 6 seconds. Undo restores the deleted task or tasks exactly as they were. Only the most recent deletion can be undone. The toast stays visible while the pointer is over it.

#### 5. Dark mode
- A theme toggle button (sun/moon) in the top bar. The default follows the system setting (`prefers-color-scheme`); a manual choice is stored in `localStorage` under `todo.theme` and wins over the system setting.
- All colours go through CSS variables, including calendar chips, urgency tags, overdue rows, the Reschedule panel, toasts and the notice. Text keeps readable contrast in both themes.

## Layout sketch
```
┌───────────────────────────────────────┐
│  My To-Do                             │
│  [ Add a task...              ] [+]   │
│                                       │
│  ☐ Pay rent        [HIGH]  due Dec 12 │  <- red if overdue
│  ☐ Email Sam       [LOW]   due Dec 20 │
│  ☐ Buy groceries                      │
│  ☑ Book dentist    (done, muted)      │
│                                       │
│  3 items left · Clear done            │
└───────────────────────────────────────┘
```

Each row has a checkbox, the text, an urgency control, a date picker and a delete button.

## Data model
```js
{ id: 1712345678901, text: "Pay rent", urgency: "high" | "medium" | "low" | null,
  deadline: "2026-12-12" | null, done: false }
// localStorage key: "todo.items" (JSON array)
```

## Look and feel
- Clean and simple, centred card, readable text.
- Works on a phone-sized screen too.
- Urgency colours: High red or orange, Medium amber, Low blue or grey. Overdue uses a clearly different red highlight.

## Non-goals
- Syncing across devices. The list lives in one browser on one computer.
- Accounts, logins, sharing, reminders or notifications.
- Times of day, categories beyond free-form tags, drag-to-reorder.

## Known limitations (Phase 3)
- Whole-list saves: two browser tabs open at once can overwrite each other. Fine for one person with one tab.
- Undo covers only the most recent deletion.
- Ticking a repeating task twice creates two copies of the next occurrence.
- Small text colours (white on the amber Medium tag) are below recommended contrast; CSV has no UTF-8 BOM.

## Open decisions
- **Sorting:** automatic (as above) or kept in the order added. This plan assumes automatic. Change it if you prefer manual order.
- **Calendar week start:** this plan assumes Monday. Say if you prefer Sunday.
- **Rescheduling scope:** this plan covers overdue tasks, plus tasks with no deadline in a separate group. Say if you want overdue only.
- **Weekends:** suggestions skip Saturday and Sunday. Say if weekends should be allowed.
- **Daily cap:** at most 3 open tasks per day when spreading out suggestions. Change the number if you want more or fewer.

## Done means (acceptance checks)
- [x] Adding a task with text only works, and an empty task is rejected.
- [x] Urgency and deadline can each be set, changed and cleared after adding.
- [x] An overdue open item shows in red, and a done item does not.
- [x] The list is ordered as described under Sorting.
- [x] Typing `<b>test</b>` as a task shows plain text, not bold.
- [x] Reloading the page keeps every item, urgency, deadline and done state.
- [x] The layout works at phone width, with no errors in the browser console.

### Calendar view
- [x] The List / Calendar toggle switches views and the choice survives a reload.
- [x] A task due on a given date appears in that day's cell in the right month, and not in other months.
- [x] Prev, Next and Today move between months correctly, including across a year boundary (Dec to Jan).
- [x] Overdue open tasks are red, done tasks are muted, and tasks with no deadline are not in the grid but are counted below it.
- [x] A day with more than 3 tasks shows "+N more", and the day panel lists all of them.
- [x] Ticking or deleting a task from the day panel updates the grid and the list.
- [x] Task text like `<b>x</b>` shows as plain text in chips and the day panel.
- [x] Works at phone width with no console errors.

### Smart rescheduling
- [x] The Reschedule button shows the right count and is disabled when no task needs it.
- [x] Done tasks and tasks with a future deadline never get a suggestion.
- [x] Every suggested date is today or later, and is never on a weekend.
- [x] With a fixed "today", a High task is suggested sooner than a Low task, and no day gets more than 3 open tasks.
- [x] Accept sets the deadline, saves it, removes the overdue styling and survives a reload. Skip and closing the panel change nothing.
- [x] Edit date lets a different date be accepted. Accept all applies every visible suggestion.
- [x] A new deadline shows up correctly in the calendar view.

### Phase 3
- [x] Existing `todo.db` upgrades in place (rows kept, new columns present). `TODO_DB` and `TODO_PORT` work. The API rejects invalid tags (bad characters, over 20 characters, more than 10, duplicates) and invalid `repeat`, and accepts items with neither field.
- [x] Search filters list and calendar by text or tag, case-insensitively, and clearing it restores everything.
- [x] `Buy milk #home` creates "Buy milk" with tag `home`; editing keeps tags; clicking a chip filters; the clear button removes the filter; `<b>x</b>` and `#<i>` show as plain text.
- [x] Export JSON and CSV contain every task and field. A CSV cell starting with `=` is neutralised. Importing an exported JSON restores identical tasks; a malformed file changes nothing.
- [x] Ticking a daily, weekly and monthly task creates the right next deadline, including 31 Jan to 28 Feb and a task with no deadline or an overdue deadline.
- [x] Undo restores a deleted task, several tasks after "Clear done", and a task deleted by emptying its text; the toast disappears after 6 seconds.
- [x] Dark mode follows the system by default, the toggle overrides it and survives a reload, and every screen (list, calendar, day panel, Reschedule, toasts) is readable.
- [x] Phase 1 and 2 checks still pass, and there are no console errors.
