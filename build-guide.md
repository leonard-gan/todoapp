# To-Do Tracker: Step-by-Step Build Guide

What gets developed: one file, `todo.html`, using plain HTML, CSS and JavaScript. Data is saved in the browser's `localStorage`. No libraries, no server.

## Data model
Each task is an object. The whole list is an array saved as JSON under one key.

```js
{ id: 1712345678901, text: "Buy groceries", done: false }
// localStorage key: "todo.items"
// Current filter: "all" | "active" | "done" (kept in memory only)
```

## Step 1: Create the file skeleton
- Create `todo.html` in the ToDo folder.
- Add the basic HTML5 structure with `<meta name="viewport">` for phone screens.
- Add an empty `<style>` and `<script>` block.
- **Done when:** opening the file shows a blank page titled "My To-Do" with no console errors.

## Step 2: Build the page structure (HTML)
- Heading: "My To-Do".
- A form with a text input and a "+" add button.
- Three filter buttons: All, Active, Done.
- An empty `<ul id="list">`.
- A footer with an "N items left" label and a "Clear done" button.
- **Done when:** all elements appear on the page, unstyled.

## Step 3: Style it (CSS)
- Centre a card about 480px wide, with a light background and rounded corners.
- Make the input and add button sit on one row.
- Style the filter buttons, with a clear highlight on the active one.
- Style list rows: checkbox, text, delete button on the right.
- Show done tasks with strikethrough and muted colour.
- Use a media query so it fills the screen on phones.
- **Done when:** the layout matches the sketch in `plan.md` on desktop and at phone width.

## Step 4: Load and save (JavaScript)
- `load()`: read `todo.items` from `localStorage`, parse it, and fall back to an empty array on missing or invalid data.
- `save()`: write the array back as JSON after every change.
- **Done when:** items stored by hand in the browser console show up after a reload.

## Step 5: Render the list
- `render()` clears the `<ul>` and rebuilds the rows from the array, applying the current filter.
- Update the "N items left" count (tasks not done).
- Show a short "Nothing here yet" message when the filtered list is empty.
- Use `textContent`, not `innerHTML`, when inserting task text, so typed text can't inject HTML.
- **Done when:** changing the stored data and calling `render()` updates the screen.

## Step 6: Add a task
- On form submit: stop the page reload, trim the text, ignore empty input.
- Push `{ id: Date.now(), text, done: false }`, save, render, clear the input and refocus it.
- **Done when:** typing a task and pressing Enter or clicking "+" adds it, and it survives a reload.

## Step 7: Toggle done and delete
- Use one click listener on the `<ul>` (event delegation).
- Clicking a checkbox flips `done`.
- Clicking the delete button removes the task.
- Save and render after each action.
- **Done when:** ticking and deleting work and persist after a reload.

## Step 8: Edit a task
- Double-click the text to turn it into an input.
- Enter or blur saves the edit. Escape cancels it. An empty result deletes the task.
- **Done when:** the text changes, persists, and Escape restores the original.

## Step 9: Filters and "Clear done"
- Clicking All, Active or Done sets the filter, highlights that button, and re-renders.
- "Clear done" removes every task where `done` is true.
- **Done when:** each filter shows the right tasks and the count stays correct.

## Step 10: Test checklist (manual, in the browser)
- [ ] Add 3 tasks, including one with symbols such as `<b>test</b>`. It shows as plain text.
- [ ] Empty or whitespace-only input is ignored.
- [ ] Tick one task, and the count drops by one.
- [ ] Edit a task, then press Escape, and it keeps the original text.
- [ ] Delete a task.
- [ ] Switch between All, Active and Done.
- [ ] "Clear done" removes only done tasks.
- [ ] Reload the page, and everything is still there.
- [ ] Narrow the window to phone width, and the layout still works.
- [ ] No errors in the browser console.

## Out of scope for now
- Sync across devices (the data stays in one browser on one computer).
- Due dates, categories, drag-to-reorder.
- Optional later add-on: Export / Import list as a JSON file.
