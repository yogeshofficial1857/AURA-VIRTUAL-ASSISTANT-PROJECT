# AURA - Student Virtual Assistant

A small Flask app for students: a command and voice assistant, a marks predictor,
and a chapter by chapter study report. Everything runs locally with plain Python and SQLite.
No paid or online AI service is used.

## Run locally

```
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 in your browser. The database (`database/aura.db`) and the
sample data are created automatically on the first run. Delete the file to start fresh.

Voice input works in Chrome and Edge (browser Web Speech API). Typing works everywhere.

## Pages

- Dashboard: totals, subject progress, pending reminders, recent activity
- Assistant: text and voice commands, study timer, reminders, chat history
- Marks Predictor: manual KNN and linear regression over 25 built-in records
- Study Report: subjects, chapters and your own checklist columns
- About: project overview and team

## Files

- `app.py` - Flask routes
- `assistant.py` - assistant commands and built-in answers
- `predictor.py` - KNN and linear regression
- `report.py` - study report logic
- `database.py` - tables and sample data
- `templates/`, `static/` - pages, CSS, and `assistant.js` for the Assistant page

## Deploy on Vercel

Push the folder to GitHub and import it in Vercel. `vercel.json` sends every request to `app.py`.
On Vercel the database lives in `/tmp`, so data is reset when the server restarts.
