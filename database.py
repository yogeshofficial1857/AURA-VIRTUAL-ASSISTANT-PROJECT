import os
import sqlite3
from datetime import datetime, timedelta

import predictor

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Vercel only allows writing to /tmp
if os.environ.get("VERCEL"):
    DB_PATH = "/tmp/aura.db"
else:
    DB_PATH = os.path.join(BASE_DIR, "database", "aura.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chapters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    number INTEGER NOT NULL,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS checklist_columns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chapter_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chapter_id INTEGER NOT NULL,
    column_id INTEGER NOT NULL,
    done INTEGER NOT NULL DEFAULT 0,
    UNIQUE (chapter_id, column_id),
    FOREIGN KEY (chapter_id) REFERENCES chapters(id) ON DELETE CASCADE,
    FOREIGN KEY (column_id) REFERENCES checklist_columns(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    current_marks REAL NOT NULL,
    attendance REAL NOT NULL,
    study_hours REAL NOT NULL,
    assignment REAL NOT NULL,
    previous_marks REAL NOT NULL,
    knn_result REAL NOT NULL,
    lr_result REAL NOT NULL,
    avg_result REAL NOT NULL,
    level TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_message TEXT NOT NULL,
    reply TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
"""

SAMPLE_SUBJECTS = [
    {
        "name": "Physics",
        "columns": ["NCERT", "Notes", "DPP", "PYQs", "Revision"],
        "chapters": [
            "Units and Measurements", "Motion in a Straight Line", "Motion in a Plane",
            "Laws of Motion", "Work, Energy and Power", "System of Particles",
            "Gravitation", "Mechanical Properties of Solids", "Thermodynamics",
        ],
        "ticks": [5, 5, 5, 4, 3, 3, 2, 1, 0],
    },
    {
        "name": "Chemistry",
        "columns": ["NCERT", "Notes", "DPP", "PYQs", "Revision"],
        "chapters": [
            "Some Basic Concepts of Chemistry", "Structure of Atom", "Classification of Elements",
            "Chemical Bonding", "Thermodynamics", "Equilibrium", "Redox Reactions",
            "Organic Chemistry Basics", "Hydrocarbons",
        ],
        "ticks": [5, 5, 4, 4, 3, 2, 2, 0, 0],
    },
    {
        "name": "Mathematics",
        "columns": ["NCERT", "Notes", "Practice Sheet", "PYQs"],
        "chapters": [
            "Sets", "Relations and Functions", "Trigonometric Functions", "Complex Numbers",
            "Linear Inequalities", "Permutations and Combinations", "Binomial Theorem",
            "Sequences and Series",
        ],
        "ticks": [4, 4, 4, 3, 2, 2, 1, 0],
    },
    {
        "name": "Computer Science",
        "columns": ["Notes", "Lab Practice", "Assignment", "Revision"],
        "chapters": [
            "Introduction to Python", "Data Types and Operators", "Conditional Statements",
            "Loops", "Lists and Tuples", "Dictionaries", "Functions", "File Handling",
            "Introduction to SQL",
        ],
        "ticks": [4, 4, 4, 3, 3, 2, 1, 0, 0],
    },
    {
        "name": "English",
        "columns": ["Reading", "Notes", "Practice", "Revision"],
        "chapters": [
            "Reading Comprehension", "Tenses and Voice", "Letter Writing", "Essay Writing",
            "Prose: Lesson 1", "Prose: Lesson 2", "Poetry: Lesson 1", "Poetry: Lesson 2",
        ],
        "ticks": [4, 4, 3, 3, 2, 1, 0, 0],
    },
]

# current marks, attendance, study hours, assignment, previous marks
SAMPLE_PREDICTIONS = [
    [78, 85, 4, 80, 75],
    [55, 65, 2, 60, 52],
    [90, 94, 6, 92, 88],
    [66, 72, 3, 65, 62],
]


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def query_all(sql, params=()):
    conn = get_connection()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows


def query_one(sql, params=()):
    conn = get_connection()
    row = conn.execute(sql, params).fetchone()
    conn.close()
    return row


def run_sql(sql, params=()):
    conn = get_connection()
    cursor = conn.execute(sql, params)
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return new_id


def now_text(hours_ago=0):
    moment = datetime.now() - timedelta(hours=hours_ago)
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def init_db():
    folder = os.path.dirname(DB_PATH)
    if not os.path.exists(folder):
        os.makedirs(folder)

    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()

    row = query_one("SELECT COUNT(*) AS total FROM subjects")
    if row["total"] == 0:
        seed_data()


def seed_data():
    conn = get_connection()

    for s in range(len(SAMPLE_SUBJECTS)):
        item = SAMPLE_SUBJECTS[s]
        when = now_text(s * 6 + 3)
        cursor = conn.execute(
            "INSERT INTO subjects (name, created_at, updated_at) VALUES (?, ?, ?)",
            (item["name"], when, when),
        )
        subject_id = cursor.lastrowid

        column_ids = []
        for column_name in item["columns"]:
            cursor = conn.execute(
                "INSERT INTO checklist_columns (subject_id, name) VALUES (?, ?)",
                (subject_id, column_name),
            )
            column_ids.append(cursor.lastrowid)

        for c in range(len(item["chapters"])):
            cursor = conn.execute(
                "INSERT INTO chapters (subject_id, number, title, created_at) VALUES (?, ?, ?, ?)",
                (subject_id, c + 1, item["chapters"][c], when),
            )
            chapter_id = cursor.lastrowid
            ticks = item["ticks"][c]
            for k in range(len(column_ids)):
                if k < ticks:
                    done = 1
                else:
                    done = 0
                conn.execute(
                    "INSERT INTO chapter_progress (chapter_id, column_id, done) VALUES (?, ?, ?)",
                    (chapter_id, column_ids[k], done),
                )

    for p in range(len(SAMPLE_PREDICTIONS)):
        values = SAMPLE_PREDICTIONS[p]
        knn = predictor.knn_predict(values)
        lr = predictor.linear_regression_predict(values)["prediction"]
        average = round((knn + lr) / 2, 1)
        level = predictor.performance_level(average)
        conn.execute(
            "INSERT INTO predictions (current_marks, attendance, study_hours, assignment, "
            "previous_marks, knn_result, lr_result, avg_result, level, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (values[0], values[1], values[2], values[3], values[4],
             knn, lr, average, level, now_text(30 - p * 7)),
        )

    conn.execute(
        "INSERT INTO chat_history (user_message, reply, created_at) VALUES (?, ?, ?)",
        ("hello", "Hello! I am AURA, your study assistant. What would you like to do?", now_text(5)),
    )
    conn.execute(
        "INSERT INTO chat_history (user_message, reply, created_at) VALUES (?, ?, ?)",
        ("set a timer for 25 minutes", "Timer set for 25 minutes. Stay focused.", now_text(4)),
    )

    conn.execute(
        "INSERT INTO reminders (text, done, created_at) VALUES (?, 0, ?)",
        ("Revise Physics chapter 4", now_text(8)),
    )
    conn.execute(
        "INSERT INTO reminders (text, done, created_at) VALUES (?, 0, ?)",
        ("Submit Computer Science lab file", now_text(2)),
    )

    conn.commit()
    conn.close()
