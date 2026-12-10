import json
import sqlite3
from pathlib import Path

from flask import Flask, jsonify, request


def init_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS tasks "
            "(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL)"
        )


def export_tasks(db_path: Path, export_path: Path) -> None:
    with sqlite3.connect(db_path) as connection:
        rows = connection.execute(
            "SELECT id, title FROM tasks ORDER BY id"
        ).fetchall()
    export_path.write_text(
        json.dumps([{"id": task_id, "title": title} for task_id, title in rows], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_exported_tasks(export_path: Path) -> list[dict]:
    if not export_path.exists():
        return []
    try:
        data = json.loads(export_path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise ValueError("Очікувався список завдань у JSON")
        return data
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"Пошкоджений JSON-файл: {export_path}") from exc


def create_app(db_path: Path, export_path: Path) -> Flask:
    init_db(db_path)
    app = Flask(__name__)

    @app.get("/tasks")
    def get_tasks():
        with sqlite3.connect(db_path) as connection:
            rows = connection.execute(
                "SELECT id, title FROM tasks ORDER BY id"
            ).fetchall()
        return jsonify([{"id": task_id, "title": title} for task_id, title in rows])

    @app.post("/tasks")
    def create_task():
        data = request.get_json(silent=True) or {}
        title = str(data.get("title", "")).strip()
        if not title:
            return jsonify({"error": "Поле title є обов'язковим"}), 400

        with sqlite3.connect(db_path) as connection:
            cursor = connection.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
            task_id = cursor.lastrowid
        export_tasks(db_path, export_path)
        return jsonify({"id": task_id, "title": title}), 201

    @app.delete("/tasks/<int:task_id>")
    def delete_task(task_id: int):
        with sqlite3.connect(db_path) as connection:
            cursor = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            deleted_count = cursor.rowcount

        if deleted_count == 0:
            return jsonify({"error": "Завдання не знайдено"}), 404

        export_tasks(db_path, export_path)
        return jsonify({"deleted_id": task_id}), 200

    return app