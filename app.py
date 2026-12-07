from flask import Flask, render_template, request, redirect, url_for, flash, jsonify

import assistant
import database
import predictor
import report

app = Flask(__name__)
app.secret_key = "aura-student-project-key"

# creates the tables and sample data on the first run
database.init_db()

PREDICTOR_FIELDS = [
    {"key": "current_marks", "label": "Current marks", "low": 0, "high": 100, "hint": "0 to 100"},
    {"key": "attendance", "label": "Attendance %", "low": 0, "high": 100, "hint": "0 to 100"},
    {"key": "study_hours", "label": "Study hours per day", "low": 0, "high": 24, "hint": "0 to 24"},
    {"key": "assignment", "label": "Assignment score", "low": 0, "high": 100, "hint": "0 to 100"},
    {"key": "previous_marks", "label": "Previous test marks", "low": 0, "high": 100, "hint": "0 to 100"},
]


def go_back(back):
    if back == "assistant":
        return redirect(url_for("assistant_page"))
    return redirect(url_for("home"))


def get_recent_activity():
    return database.query_all(
        "SELECT 'Study Report' AS source, 'Updated ' || name AS detail, "
        "substr(updated_at, 1, 16) AS happened FROM subjects "
        "UNION ALL "
        "SELECT 'Marks Predictor', 'Predicted ' || avg_result || ' (' || level || ')', "
        "substr(created_at, 1, 16) FROM predictions "
        "UNION ALL "
        "SELECT 'Assistant', 'Asked: ' || user_message, substr(created_at, 1, 16) FROM chat_history "
        "ORDER BY happened DESC LIMIT 8"
    )


# ---------- dashboard ----------

@app.route("/")
def home():
    overview = report.get_overview()
    subjects = report.get_all_subject_stats()
    reminders = assistant.get_reminders(True)
    activity = get_recent_activity()
    latest = database.query_one("SELECT * FROM predictions ORDER BY id DESC LIMIT 1")
    return render_template(
        "home.html", active="home", overview=overview, subjects=subjects,
        reminders=reminders, activity=activity, latest=latest,
    )


# ---------- assistant and reminders ----------

@app.route("/assistant")
def assistant_page():
    history = database.query_all(
        "SELECT * FROM (SELECT * FROM chat_history ORDER BY id DESC LIMIT 40) ORDER BY id ASC"
    )
    reminders = assistant.get_reminders(False)
    quick_commands = [
        "What time is it",
        "Set a timer for 25 minutes",
        "Pomodoro",
        "Show my reminders",
        "What is my overall progress",
        "Open study report",
        "Study tips",
        "Calculate 45 * 12 + 8",
    ]
    return render_template(
        "assistant.html", active="assistant", history=history,
        reminders=reminders, quick_commands=quick_commands,
    )


@app.route("/api/assistant", methods=["POST"])
def api_assistant():
    data = request.get_json(silent=True)
    if data is None:
        data = {}
    message = str(data.get("message", "")).strip()
    client_time = str(data.get("client_time", ""))
    message = message[:300]

    if message == "":
        return jsonify(assistant.new_result("Please type or say something."))

    result = assistant.handle_command(message, client_time)
    database.run_sql(
        "INSERT INTO chat_history (user_message, reply, created_at) VALUES (?, ?, ?)",
        (message, result["reply"], database.now_text()),
    )
    return jsonify(result)


@app.route("/assistant/clear", methods=["POST"])
def clear_history():
    database.run_sql("DELETE FROM chat_history")
    flash("Chat history cleared.", "ok")
    return redirect(url_for("assistant_page"))


@app.route("/reminders/add", methods=["POST"])
def add_reminder():
    text = request.form.get("text", "").strip()
    if text == "":
        flash("Type a reminder first.", "error")
    elif len(text) > 120:
        flash("Reminder is too long (120 characters max).", "error")
    else:
        assistant.add_reminder(text)
    return go_back(request.form.get("back", ""))


@app.route("/reminders/<int:reminder_id>/toggle", methods=["POST"])
def toggle_reminder(reminder_id):
    assistant.toggle_reminder(reminder_id)
    return go_back(request.form.get("back", ""))


@app.route("/reminders/<int:reminder_id>/delete", methods=["POST"])
def delete_reminder(reminder_id):
    assistant.delete_reminder(reminder_id)
    return go_back(request.form.get("back", ""))


# ---------- marks predictor ----------

def read_predictor_form(form):
    values = []
    errors = []
    for field in PREDICTOR_FIELDS:
        text = form.get(field["key"], "").strip()
        try:
            number = float(text)
        except ValueError:
            errors.append(field["label"] + " must be a number.")
            continue
        if number >= field["low"] and number <= field["high"]:
            values.append(number)
        else:
            errors.append(field["label"] + " must be between " + str(field["low"]) + " and " + str(field["high"]) + ".")
    return values, errors


@app.route("/predictor", methods=["GET", "POST"])
def predictor_page():
    form_values = {}
    errors = []

    if request.method == "POST":
        values, errors = read_predictor_form(request.form)
        if len(errors) == 0:
            knn = predictor.knn_predict(values)
            lr = predictor.linear_regression_predict(values)["prediction"]
            average = round((knn + lr) / 2, 1)
            level = predictor.performance_level(average)
            new_id = database.run_sql(
                "INSERT INTO predictions (current_marks, attendance, study_hours, assignment, "
                "previous_marks, knn_result, lr_result, avg_result, level, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (values[0], values[1], values[2], values[3], values[4],
                 knn, lr, average, level, database.now_text()),
            )
            return redirect(url_for("predictor_page", show=new_id))
        for field in PREDICTOR_FIELDS:
            form_values[field["key"]] = request.form.get(field["key"], "")

    fields = []
    for field in PREDICTOR_FIELDS:
        item = dict(field)
        item["value"] = form_values.get(field["key"], "")
        fields.append(item)

    # show a saved prediction when ?show=<id> is in the address
    result = None
    show = request.args.get("show", "")
    if show.isdigit():
        row = database.query_one("SELECT * FROM predictions WHERE id = ?", (int(show),))
        if row is not None:
            values = [row["current_marks"], row["attendance"], row["study_hours"],
                      row["assignment"], row["previous_marks"]]
            details = predictor.linear_regression_predict(values)
            result = {
                "knn": row["knn_result"],
                "lr": row["lr_result"],
                "average": row["avg_result"],
                "level": row["level"],
                "level_class": predictor.level_class(row["level"]),
                "advice": predictor.get_recommendation(row["level"], values),
                "slope": details["slope"],
                "intercept": details["intercept"],
                "score": details["score"],
            }

    history = database.query_all("SELECT * FROM predictions ORDER BY id DESC")
    history_rows = []
    for row in history:
        item = dict(row)
        item["level_class"] = predictor.level_class(row["level"])
        history_rows.append(item)

    return render_template(
        "predictor.html", active="predictor", fields=fields, errors=errors,
        result=result, history=history_rows,
    )


@app.route("/predictor/<int:prediction_id>/delete", methods=["POST"])
def delete_prediction(prediction_id):
    database.run_sql("DELETE FROM predictions WHERE id = ?", (prediction_id,))
    flash("Prediction deleted.", "ok")
    return redirect(url_for("predictor_page"))


# ---------- study report ----------

@app.route("/report")
def report_page():
    q = request.args.get("q", "").strip()
    if q == "":
        subjects = report.get_all_subject_stats()
        chapter_hits = []
    else:
        subjects = report.search_subjects(q)
        chapter_hits = report.search_chapters(q)
    return render_template(
        "report.html", active="report", stats=None, subjects=subjects,
        chapter_hits=chapter_hits, q=q,
    )


@app.route("/report/subject/add", methods=["POST"])
def add_subject():
    ok, message = report.add_subject(request.form.get("name", ""))
    if ok:
        flash(message, "ok")
    else:
        flash(message, "error")
    return redirect(url_for("report_page"))


@app.route("/report/subject/<int:subject_id>")
def subject_page(subject_id):
    stats = report.get_subject_stats(subject_id)
    if stats is None:
        flash("That subject was not found.", "error")
        return redirect(url_for("report_page"))
    columns = report.get_columns(subject_id)
    rows = report.get_chapter_table(subject_id, columns)
    return render_template(
        "report.html", active="report",
        stats=stats, columns=columns, rows=rows,
    )


@app.route("/report/subject/<int:subject_id>/delete", methods=["POST"])
def delete_subject(subject_id):
    report.delete_subject(subject_id)
    flash("Subject deleted.", "ok")
    return redirect(url_for("report_page"))


@app.route("/report/subject/<int:subject_id>/chapter/add", methods=["POST"])
def add_chapter(subject_id):
    ok, message = report.add_chapter(
        subject_id, request.form.get("number", ""), request.form.get("title", "")
    )
    if ok:
        flash(message, "ok")
    else:
        flash(message, "error")
    return redirect(url_for("subject_page", subject_id=subject_id))


@app.route("/report/chapter/<int:chapter_id>/delete", methods=["POST"])
def delete_chapter(chapter_id):
    subject_id = report.delete_chapter(chapter_id)
    if subject_id is None:
        return redirect(url_for("report_page"))
    flash("Chapter deleted.", "ok")
    return redirect(url_for("subject_page", subject_id=subject_id))


@app.route("/report/subject/<int:subject_id>/column/add", methods=["POST"])
def add_column(subject_id):
    ok, message = report.add_column(subject_id, request.form.get("name", ""))
    if ok:
        flash(message, "ok")
    else:
        flash(message, "error")
    return redirect(url_for("subject_page", subject_id=subject_id))


@app.route("/report/column/<int:column_id>/rename", methods=["POST"])
def rename_column(column_id):
    subject_id, ok, message = report.rename_column(column_id, request.form.get("name", ""))
    if subject_id is None:
        return redirect(url_for("report_page"))
    if ok:
        flash(message, "ok")
    else:
        flash(message, "error")
    return redirect(url_for("subject_page", subject_id=subject_id))


@app.route("/report/column/<int:column_id>/delete", methods=["POST"])
def delete_column(column_id):
    subject_id = report.delete_column(column_id)
    if subject_id is None:
        return redirect(url_for("report_page"))
    flash("Column deleted.", "ok")
    return redirect(url_for("subject_page", subject_id=subject_id))


@app.route("/report/subject/<int:subject_id>/save", methods=["POST"])
def save_progress(subject_id):
    report.save_progress(subject_id, request.form)
    flash("Progress saved.", "ok")
    return redirect(url_for("subject_page", subject_id=subject_id))


# ---------- about ----------

@app.route("/about")
def about_page():
    team = [
        {"name": "Kartik", "role": "Frontend UI/UX and CSS styling"},
        {"name": "Gurleen", "role": "Marks Predictor (manual KNN and linear regression)"},
        {"name": "Tanu", "role": "SQLite database and assistant commands"},
        {"name": "Yogesh", "role": "Flask core, Study Report Manager and integration"},
    ]
    return render_template("about.html", active="about", team=team)


if __name__ == "__main__":
    app.run(debug=True)
