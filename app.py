import os
import json
import sqlite3
import csv
import io
from datetime import datetime

from dotenv import load_dotenv
load_dotenv()

from flask import Flask, request, jsonify, send_from_directory, Response

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

# paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "tasks.db")
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = Flask(__name__, static_folder=STATIC_DIR, static_url_path="")

# using groq's llama model for task extraction
MODEL = "llama-3.3-70b-versatile"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    db = get_db()
    db.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            description TEXT NOT NULL,
            owner TEXT,
            due_date TEXT,
            priority TEXT DEFAULT 'medium',
            status TEXT DEFAULT 'todo',
            created_at TEXT
        )
    """)
    db.commit()
    db.close()


def row_to_dict(row):
    return {
        "id": row["id"],
        "description": row["description"],
        "owner": row["owner"],
        "due_date": row["due_date"],
        "priority": row["priority"],
        "status": row["status"],
        "created_at": row["created_at"],
    }


# --- routes ---

@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/api/extract", methods=["POST"])
def extract_tasks():
    data = request.get_json(force=True) or {}
    text = (data.get("text") or "").strip()
    if not text:
        return jsonify({"error": "No text provided"}), 400

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key or OpenAI is None:
        return jsonify({
            "error": "GROQ_API_KEY not set. Add it to your .env file or set it as an environment variable."
        }), 500

    today = datetime.now().strftime("%Y-%m-%d")

    prompt = f"""You extract actionable tasks from meeting notes or task descriptions.
Today's date is {today}.

Return ONLY a JSON array (no markdown, no prose, no code fences) of task objects with these fields:
- "description": string, a clear concise task description
- "owner": string or null, the person responsible if mentioned
- "due_date": string in YYYY-MM-DD format or null. Convert relative dates like "next Friday" based on today.
- "priority": one of "low", "medium", "high". Use urgency cues (ASAP -> high, "when you can" -> low). Default medium.

If there are no tasks, return an empty array [].
"""

    try:
        client = OpenAI(api_key=api_key, base_url="https://api.groq.com/openai/v1")
        resp = client.chat.completions.create(
            model=MODEL,
            max_tokens=2000,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": text},
            ],
        )
        raw = (resp.choices[0].message.content or "").strip()

        # sometimes the model wraps it in code fences anyway
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        tasks = json.loads(raw)
        if not isinstance(tasks, list):
            raise ValueError("Expected a JSON array from the model")

        # clean up and validate each task
        result = []
        for t in tasks:
            result.append({
                "description": t.get("description", "").strip(),
                "owner": t.get("owner") or None,
                "due_date": t.get("due_date") or None,
                "priority": t.get("priority") if t.get("priority") in ("low", "medium", "high") else "medium",
            })
        return jsonify({"tasks": result})

    except json.JSONDecodeError:
        return jsonify({"error": "Couldn't parse model output as JSON. Try rephrasing your notes."}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    owner = request.args.get("owner")
    status = request.args.get("status")
    priority = request.args.get("priority")

    q = "SELECT * FROM tasks WHERE 1=1"
    params = []
    if owner:
        q += " AND owner = ?"
        params.append(owner)
    if status:
        q += " AND status = ?"
        params.append(status)
    if priority:
        q += " AND priority = ?"
        params.append(priority)
    q += " ORDER BY id DESC"

    db = get_db()
    rows = db.execute(q, params).fetchall()
    db.close()
    return jsonify([row_to_dict(r) for r in rows])


@app.route("/api/tasks", methods=["POST"])
def create_tasks():
    data = request.get_json(force=True) or {}
    tasks = data.get("tasks")
    if tasks is None:
        tasks = [data]  # support single task creation too

    db = get_db()
    ids = []
    for t in tasks:
        desc = (t.get("description") or "").strip()
        if not desc:
            continue
        cur = db.execute(
            "INSERT INTO tasks (description, owner, due_date, priority, status, created_at) VALUES (?,?,?,?,?,?)",
            (
                desc,
                t.get("owner") or None,
                t.get("due_date") or None,
                t.get("priority") or "medium",
                t.get("status") or "todo",
                datetime.now().isoformat(),
            ),
        )
        ids.append(cur.lastrowid)
    db.commit()

    if ids:
        placeholders = ",".join("?" * len(ids))
        rows = db.execute(f"SELECT * FROM tasks WHERE id IN ({placeholders})", ids).fetchall()
    else:
        rows = []
    db.close()
    return jsonify([row_to_dict(r) for r in rows]), 201


@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def update_task(task_id):
    data = request.get_json(force=True) or {}
    allowed = ["description", "owner", "due_date", "priority", "status"]
    updates = {k: data[k] for k in allowed if k in data}
    if not updates:
        return jsonify({"error": "Nothing to update"}), 400

    db = get_db()
    set_clause = ", ".join(f"{k} = ?" for k in updates)
    db.execute(f"UPDATE tasks SET {set_clause} WHERE id = ?", list(updates.values()) + [task_id])
    db.commit()

    row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    db.close()
    if not row:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(row_to_dict(row))


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    db = get_db()
    db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    db.commit()
    db.close()
    return jsonify({"deleted": task_id})


@app.route("/api/tasks/export", methods=["GET"])
def export_csv():
    db = get_db()
    rows = db.execute("SELECT * FROM tasks ORDER BY id").fetchall()
    db.close()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["ID", "Description", "Owner", "Due Date", "Priority", "Status", "Created At"])
    for r in rows:
        writer.writerow([
            r["id"], r["description"], r["owner"] or "", r["due_date"] or "",
            r["priority"], r["status"], r["created_at"]
        ])

    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=tasks_export.csv"},
    )


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
