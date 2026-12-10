"""Tiny local server for the To-Do app: serves todo.html and stores tasks in todo.db.

Run:   python server.py        (env TODO_DB = database path, TODO_PORT = port)
Open:  http://127.0.0.1:8765/todo.html

API (JSON, local only):
  GET /api/items   -> [{id, text, urgency, deadline, done, tags, repeat}, ...]
  PUT /api/items   -> replaces the whole list with the array you send

Only todo.html and /api/items are served, so todo.db itself is never exposed.
"""
import json
import os
import re
import sqlite3
import sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.dont_write_bytecode = True
import init_db  # noqa: E402  (shares the schema with init_db.py)

HOST, PORT = "127.0.0.1", int(os.environ.get("TODO_PORT") or 8765)
ROOT = Path(__file__).parent
ALLOWED_HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
MAX_BODY = 5 * 1024 * 1024
MAX_ID = 2**63 - 1
URGENCIES = {None, "low", "medium", "high"}
REPEATS = {None, "daily", "weekly", "monthly"}
TAG_RE = re.compile(r"^[a-z0-9_-]{1,20}$")
MAX_TAGS = 10
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def connect():
    con = sqlite3.connect(init_db.DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def validate(item):
    """Return a clean (id, text, urgency, deadline, done, tags_json, repeat) tuple or raise ValueError."""
    if not isinstance(item, dict):
        raise ValueError("item must be an object")
    item_id, text = item.get("id"), item.get("text")
    urgency, deadline, done = item.get("urgency"), item.get("deadline"), item.get("done")
    if not isinstance(item_id, int) or isinstance(item_id, bool):
        raise ValueError("id must be an integer")
    if not 0 < item_id <= MAX_ID:
        raise ValueError("id must be between 1 and 2^63-1")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text must be a non-empty string")
    if urgency not in URGENCIES:
        raise ValueError("urgency must be low, medium, high or null")
    if deadline is not None:
        if not isinstance(deadline, str) or not DATE_RE.match(deadline):
            raise ValueError("deadline must be YYYY-MM-DD or null")
        datetime.strptime(deadline, "%Y-%m-%d")  # rejects 2026-13-45
    if not isinstance(done, bool):
        raise ValueError("done must be true or false")
    tags = item.get("tags")
    if tags is None:
        tags = []
    if not isinstance(tags, list):
        raise ValueError("tags must be an array of strings")
    clean = []
    for t in tags:
        if not isinstance(t, str):
            raise ValueError("each tag must be a string")
        t = t.lower()
        if not TAG_RE.fullmatch(t):
            raise ValueError("a tag is 1-20 characters of a-z 0-9 _ -")
        if t in clean:
            raise ValueError("duplicate tags")
        clean.append(t)
    if len(clean) > MAX_TAGS:
        raise ValueError(f"at most {MAX_TAGS} tags per task")
    repeat = item.get("repeat")
    if not (repeat is None or (isinstance(repeat, str) and repeat in REPEATS)):
        raise ValueError("repeat must be daily, weekly, monthly or null")
    return (item_id, text.strip(), urgency, deadline, int(done), json.dumps(clean), repeat)


class Handler(BaseHTTPRequestHandler):
    server_version = "TodoServer"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.command, self.path))

    def send_json(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if self.close_connection:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def host_ok(self):
        # Blocks DNS-rebinding: only our own origin may talk to the API.
        if self.headers.get("Host") in ALLOWED_HOSTS:
            return True
        self.send_json(403, {"error": "bad host"})
        return False

    def do_GET(self):
        if not self.host_ok():
            return
        path = self.path.split("?")[0]
        if path in ("/", "/todo.html"):
            body = (ROOT / "todo.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/items":
            with connect() as con:
                rows = con.execute("SELECT id, text, urgency, deadline, done, tags, repeat FROM items ORDER BY id").fetchall()
            self.send_json(200, [
                {"id": r["id"], "text": r["text"], "urgency": r["urgency"],
                 "deadline": r["deadline"], "done": bool(r["done"]),
                 "tags": json.loads(r["tags"] or "[]"), "repeat": r["repeat"]} for r in rows
            ])
        else:
            self.send_json(404, {"error": "not found"})

    def do_PUT(self):
        if not self.host_ok():
            return
        if self.path.split("?")[0] != "/api/items":
            return self.send_json(404, {"error": "not found"})
        # Requiring JSON forces browsers to preflight cross-site requests, which we never answer.
        if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
            return self.send_json(415, {"error": "send application/json"})
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            self.close_connection = True  # unread body must not be parsed as the next request
            return self.send_json(400, {"error": "bad Content-Length"})
        if length > MAX_BODY:
            self.close_connection = True
            # Discard the (bounded) unread body so closing the socket does not reset the connection
            # before the client has read our reply.
            left = min(length, 8 * MAX_BODY)
            while left > 0:
                chunk = self.rfile.read(min(65536, left))
                if not chunk:
                    break
                left -= len(chunk)
            return self.send_json(413, {"error": "too large"})
        try:
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, list):
                raise ValueError("body must be an array")
            rows = [validate(i) for i in data]
            if len({r[0] for r in rows}) != len(rows):
                raise ValueError("duplicate ids")
        except (ValueError, json.JSONDecodeError) as e:
            return self.send_json(400, {"error": str(e)})
        except (RecursionError, OverflowError):
            return self.send_json(400, {"error": "invalid JSON body"})
        with connect() as con:  # one transaction: all or nothing
            con.execute("DELETE FROM items")
            con.executemany("INSERT INTO items (id, text, urgency, deadline, done, tags, repeat) VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        self.send_json(200, {"saved": len(rows)})


def main():
    with connect() as con:
        con.executescript(init_db.SCHEMA)
        init_db.migrate(con)
    print(f"To-Do server: http://{HOST}:{PORT}/todo.html  (database: {init_db.DB_PATH.name})")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
