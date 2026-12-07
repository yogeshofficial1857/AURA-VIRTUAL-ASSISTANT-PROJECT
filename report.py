import database as db

STARTER_COLUMNS = ["Notes", "Practice", "Revision"]


def percent(done, total):
    if total == 0:
        return 0
    return round(done * 100 / total)


def touch_subject(subject_id):
    db.run_sql("UPDATE subjects SET updated_at = ? WHERE id = ?", (db.now_text(), subject_id))


def get_subject_stats(subject_id):
    subject = db.query_one("SELECT * FROM subjects WHERE id = ?", (subject_id,))
    if subject is None:
        return None

    chapters = db.query_all("SELECT id FROM chapters WHERE subject_id = ?", (subject_id,))
    columns = db.query_all("SELECT id FROM checklist_columns WHERE subject_id = ?", (subject_id,))
    total_chapters = len(chapters)
    total_columns = len(columns)

    # ticks per chapter, used to find fully completed chapters
    tick_rows = db.query_all(
        "SELECT chapter_id, COUNT(*) AS ticks FROM chapter_progress "
        "WHERE done = 1 AND chapter_id IN (SELECT id FROM chapters WHERE subject_id = ?) "
        "GROUP BY chapter_id",
        (subject_id,),
    )
    done_tasks = 0
    completed = 0
    for row in tick_rows:
        done_tasks = done_tasks + row["ticks"]
        if total_columns > 0 and row["ticks"] >= total_columns:
            completed = completed + 1

    total_tasks = total_chapters * total_columns
    return {
        "id": subject["id"],
        "name": subject["name"],
        "total_chapters": total_chapters,
        "completed_chapters": completed,
        "remaining_chapters": total_chapters - completed,
        "total_tasks": total_tasks,
        "done_tasks": done_tasks,
        "pending_tasks": total_tasks - done_tasks,
        "percent": percent(done_tasks, total_tasks),
    }


def get_all_subject_stats():
    rows = db.query_all("SELECT id FROM subjects ORDER BY id")
    result = []
    for row in rows:
        result.append(get_subject_stats(row["id"]))
    return result


def get_overview():
    stats = get_all_subject_stats()
    total_chapters = 0
    done_tasks = 0
    total_tasks = 0
    for item in stats:
        total_chapters = total_chapters + item["total_chapters"]
        done_tasks = done_tasks + item["done_tasks"]
        total_tasks = total_tasks + item["total_tasks"]
    return {
        "total_subjects": len(stats),
        "total_chapters": total_chapters,
        "done_tasks": done_tasks,
        "pending_tasks": total_tasks - done_tasks,
        "total_tasks": total_tasks,
        "percent": percent(done_tasks, total_tasks),
    }


def find_subject_by_name(name):
    subjects = db.query_all("SELECT * FROM subjects ORDER BY id")
    for subject in subjects:
        if subject["name"].lower() == name.lower():
            return subject
    return None


def add_subject(name):
    name = name.strip()
    if name == "":
        return False, "Enter a subject name."
    if len(name) > 40:
        return False, "Subject name is too long (40 characters max)."
    if find_subject_by_name(name) is not None:
        return False, "That subject already exists."

    when = db.now_text()
    subject_id = db.run_sql(
        "INSERT INTO subjects (name, created_at, updated_at) VALUES (?, ?, ?)",
        (name, when, when),
    )
    for column_name in STARTER_COLUMNS:
        db.run_sql(
            "INSERT INTO checklist_columns (subject_id, name) VALUES (?, ?)",
            (subject_id, column_name),
        )
    return True, "Subject added: " + name + "."


def delete_subject(subject_id):
    db.run_sql("DELETE FROM subjects WHERE id = ?", (subject_id,))


def add_chapter(subject_id, number_text, title):
    title = title.strip()
    number_text = number_text.strip()
    if title == "":
        return False, "Enter a chapter title."
    if len(title) > 80:
        return False, "Chapter title is too long (80 characters max)."

    if number_text == "":
        row = db.query_one("SELECT MAX(number) AS biggest FROM chapters WHERE subject_id = ?", (subject_id,))
        if row["biggest"] is None:
            number = 1
        else:
            number = row["biggest"] + 1
    else:
        if not number_text.isdigit() or int(number_text) < 1:
            return False, "Chapter number must be a whole number above 0."
        number = int(number_text)

    db.run_sql(
        "INSERT INTO chapters (subject_id, number, title, created_at) VALUES (?, ?, ?, ?)",
        (subject_id, number, title, db.now_text()),
    )
    touch_subject(subject_id)
    return True, "Chapter " + str(number) + " added: " + title + "."


def delete_chapter(chapter_id):
    chapter = db.query_one("SELECT subject_id FROM chapters WHERE id = ?", (chapter_id,))
    if chapter is None:
        return None
    db.run_sql("DELETE FROM chapters WHERE id = ?", (chapter_id,))
    touch_subject(chapter["subject_id"])
    return chapter["subject_id"]


def get_columns(subject_id):
    return db.query_all("SELECT * FROM checklist_columns WHERE subject_id = ? ORDER BY id", (subject_id,))


def column_name_taken(subject_id, name, skip_id):
    for column in get_columns(subject_id):
        if column["id"] != skip_id and column["name"].lower() == name.lower():
            return True
    return False


def add_column(subject_id, name):
    name = name.strip()
    if name == "":
        return False, "Enter a column name."
    if len(name) > 30:
        return False, "Column name is too long (30 characters max)."
    if column_name_taken(subject_id, name, 0):
        return False, "This subject already has that column."
    db.run_sql("INSERT INTO checklist_columns (subject_id, name) VALUES (?, ?)", (subject_id, name))
    touch_subject(subject_id)
    return True, "Column added: " + name + "."


def rename_column(column_id, name):
    name = name.strip()
    column = db.query_one("SELECT * FROM checklist_columns WHERE id = ?", (column_id,))
    if column is None:
        return None, False, "Column not found."
    if name == "":
        return column["subject_id"], False, "Enter a column name."
    if len(name) > 30:
        return column["subject_id"], False, "Column name is too long (30 characters max)."
    if column_name_taken(column["subject_id"], name, column_id):
        return column["subject_id"], False, "This subject already has that column."
    db.run_sql("UPDATE checklist_columns SET name = ? WHERE id = ?", (name, column_id))
    touch_subject(column["subject_id"])
    return column["subject_id"], True, "Column renamed to " + name + "."


def delete_column(column_id):
    column = db.query_one("SELECT * FROM checklist_columns WHERE id = ?", (column_id,))
    if column is None:
        return None
    db.run_sql("DELETE FROM checklist_columns WHERE id = ?", (column_id,))
    touch_subject(column["subject_id"])
    return column["subject_id"]


def get_chapter_table(subject_id, columns):
    chapters = db.query_all(
        "SELECT * FROM chapters WHERE subject_id = ? ORDER BY number, id", (subject_id,)
    )
    tick_rows = db.query_all(
        "SELECT chapter_id, column_id FROM chapter_progress "
        "WHERE done = 1 AND chapter_id IN (SELECT id FROM chapters WHERE subject_id = ?)",
        (subject_id,),
    )
    ticked = {}
    for tick in tick_rows:
        key = str(tick["chapter_id"]) + "-" + str(tick["column_id"])
        ticked[key] = True

    rows = []
    for chapter in chapters:
        cells = []
        done_count = 0
        for column in columns:
            key = str(chapter["id"]) + "-" + str(column["id"])
            is_done = key in ticked
            if is_done:
                done_count = done_count + 1
            cells.append({"field": "cell-" + key, "done": is_done})
        rows.append({
            "id": chapter["id"],
            "number": chapter["number"],
            "title": chapter["title"],
            "cells": cells,
            "done_count": done_count,
        })
    return rows


def save_progress(subject_id, form):
    chapters = db.query_all("SELECT id FROM chapters WHERE subject_id = ?", (subject_id,))
    columns = get_columns(subject_id)

    conn = db.get_connection()
    for chapter in chapters:
        for column in columns:
            field = "cell-" + str(chapter["id"]) + "-" + str(column["id"])
            if field in form:
                done = 1
            else:
                done = 0

            existing = conn.execute(
                "SELECT id FROM chapter_progress WHERE chapter_id = ? AND column_id = ?",
                (chapter["id"], column["id"]),
            ).fetchone()
            if existing is None:
                conn.execute(
                    "INSERT INTO chapter_progress (chapter_id, column_id, done) VALUES (?, ?, ?)",
                    (chapter["id"], column["id"], done),
                )
            else:
                conn.execute(
                    "UPDATE chapter_progress SET done = ? WHERE id = ?",
                    (done, existing["id"]),
                )
    conn.commit()
    conn.close()
    touch_subject(subject_id)


def search_subjects(text):
    rows = db.query_all(
        "SELECT id FROM subjects WHERE name LIKE ? ORDER BY id", ("%" + text + "%",)
    )
    result = []
    for row in rows:
        result.append(get_subject_stats(row["id"]))
    return result


def search_chapters(text):
    return db.query_all(
        "SELECT chapters.id, chapters.number, chapters.title, "
        "subjects.id AS subject_id, subjects.name AS subject_name "
        "FROM chapters JOIN subjects ON chapters.subject_id = subjects.id "
        "WHERE chapters.title LIKE ? ORDER BY subjects.name, chapters.number",
        ("%" + text + "%",),
    )
