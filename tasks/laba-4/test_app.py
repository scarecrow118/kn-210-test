import json
import sqlite3

import pytest

from app import create_app, export_tasks, init_db, load_exported_tasks


@pytest.fixture
def resources(tmp_path):
    db_path = tmp_path / "tasks.db"
    export_path = tmp_path / "tasks.json"
    app = create_app(db_path, export_path)
    return app.test_client(), db_path, export_path


# --- Тестування файлів ---

def test_export_empty_tasks(tmp_path):
    db_path = tmp_path / "empty.db"
    export_path = tmp_path / "empty.json"
    init_db(db_path)

    export_tasks(db_path, export_path)

    assert export_path.exists()
    assert json.loads(export_path.read_text(encoding="utf-8")) == []


def test_corrupted_json_file(tmp_path):
    export_path = tmp_path / "corrupted.json"
    export_path.write_text("{broken_json: [1, 2,", encoding="utf-8")

    with pytest.raises(ValueError, match="Пошкоджений JSON-файл"):
        load_exported_tasks(export_path)


# --- Тестування бази даних ---

def test_tasks_order_in_db(resources):
    client, db_path, _ = resources

    client.post("/tasks", json={"title": "Перше завдання"})
    client.post("/tasks", json={"title": "Друге завдання"})

    with sqlite3.connect(db_path) as connection:
        rows = connection.execute(
            "SELECT id, title FROM tasks ORDER BY id"
        ).fetchall()

    assert rows == [(1, "Перше завдання"), (2, "Друге завдання")]


# --- Тестування вебзастосунку ---

def test_create_task(resources):
    client, db_path, export_path = resources

    response = client.post("/tasks", json={"title": "Вивчити pytest"})

    assert response.status_code == 201
    assert response.get_json() == {"id": 1, "title": "Вивчити pytest"}

    with sqlite3.connect(db_path) as connection:
        row = connection.execute("SELECT title FROM tasks").fetchone()
    assert row == ("Вивчити pytest",)

    exported = json.loads(export_path.read_text(encoding="utf-8"))
    assert exported == [{"id": 1, "title": "Вивчити pytest"}]


def test_get_tasks(resources):
    client, _, _ = resources
    client.post("/tasks", json={"title": "Перше завдання"})
    client.post("/tasks", json={"title": "Друге завдання"})

    response = client.get("/tasks")

    assert response.status_code == 200
    assert [task["title"] for task in response.get_json()] == [
        "Перше завдання",
        "Друге завдання",
    ]


def test_create_task_requires_title(resources):
    client, _, export_path = resources

    response_missing = client.post("/tasks", json={})
    response_blank = client.post("/tasks", json={"title": "   "})

    assert response_missing.status_code == 400
    assert response_blank.status_code == 400
    assert "error" in response_missing.get_json()
    assert not export_path.exists()


def test_delete_task(resources):
    client, db_path, export_path = resources
    client.post("/tasks", json={"title": "Перше завдання"})
    client.post("/tasks", json={"title": "Друге завдання"})

    response = client.delete("/tasks/1")

    assert response.status_code == 200
    assert response.get_json() == {"deleted_id": 1}

    with sqlite3.connect(db_path) as connection:
        rows = connection.execute("SELECT id, title FROM tasks ORDER BY id").fetchall()
    assert rows == [(2, "Друге завдання")]

    exported = json.loads(export_path.read_text(encoding="utf-8"))
    assert exported == [{"id": 2, "title": "Друге завдання"}]


def test_delete_nonexistent_task(resources):
    client, _, _ = resources

    response = client.delete("/tasks/999")

    assert response.status_code == 404
    assert "error" in response.get_json()