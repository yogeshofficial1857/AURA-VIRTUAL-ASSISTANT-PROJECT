import urllib.parse
from datetime import datetime

import database as db
import report

# answers for simple student questions, keys are lowercase without punctuation
ANSWERS = {
    "hello": "Hello! I am AURA, your study assistant. What would you like to do?",
    "hi": "Hi! I am AURA. Ask me for a timer, a reminder, your progress or some study tips.",
    "hey": "Hey! What are we studying today?",
    "good morning": "Good morning! Pick one subject and finish one checklist item before noon.",
    "good evening": "Good evening! A short revision of today's topics will help them stick.",
    "good night": "Good night. Sleep well, a rested mind remembers more.",
    "bye": "Bye! Come back when you are ready to study again.",
    "thank you": "You are welcome.",
    "thanks": "You are welcome.",
    "who are you": "I am AURA, a student assistant built by a first-semester team. I run on simple Python rules, not an online AI service.",
    "what can you do": (
        "Here is what I understand:\n"
        "- time and date: what time is it, today's date\n"
        "- timers: set a timer for 25 minutes, pomodoro\n"
        "- reminders: remind me to revise physics, show my reminders\n"
        "- study report: what is my overall progress, check physics progress, add subject biology, add chapter optics to physics\n"
        "- opening pages: open dashboard, open study report, open marks predictor\n"
        "- websites: open youtube, open google, search python loops\n"
        "- calculator: calculate 45 * 12 + 8, what is 25% of 400\n"
        "- questions: study tips, exam tips, motivation, python, html, css, flask, sqlite"
    ),
    "help": "Say 'what can you do' to see every command I understand.",
    "study tips": (
        "1. Study in blocks of 25 minutes with a 5 minute break.\n"
        "2. Start with the hardest subject while you are fresh.\n"
        "3. Write notes in your own words.\n"
        "4. Revise the same day, then again after a week."
    ),
    "exam tips": (
        "1. Read the whole paper first and plan your time.\n"
        "2. Answer the questions you know best first.\n"
        "3. Show your steps in numerical questions.\n"
        "4. Keep the last 10 minutes to check your answers."
    ),
    "motivation": "Small steps count. Finish one chapter task today and tick it off. Progress builds confidence.",
    "how to stay motivated": "Set small daily goals, tick them off in the Study Report, take short breaks and reward yourself after a good session.",
    "how to study": "Make a daily plan, study one topic at a time, use a timer, write short notes and test yourself without looking at the book.",
    "how to score good marks": "Cover the full syllabus, practise previous year papers, revise regularly, attend classes and write neat, complete answers.",
    "python": "Python is a beginner friendly programming language. It uses indentation to group code, and the backend of this project is written in it.",
    "html": "HTML is the markup language of web pages. Tags like h1, p, table and form describe the structure of a page.",
    "css": "CSS styles HTML pages: colours, spacing, fonts and layout. You select an element and write properties for it.",
    "flask": "Flask is a small Python web framework. You write a function for each route and return a page with render_template.",
    "sqlite": "SQLite is a small database that lives in one file. Python can use it with the built-in sqlite3 module.",
}

PAGES = [
    ["dashboard", "/", "Dashboard"],
    ["home", "/", "Dashboard"],
    ["assistant", "/assistant", "Assistant"],
    ["predictor", "/predictor", "Marks Predictor"],
    ["marks", "/predictor", "Marks Predictor"],
    ["report", "/report", "Study Report"],
    ["study", "/report", "Study Report"],
    ["about", "/about", "About"],
]

WEBSITES = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
    "wikipedia": "https://www.wikipedia.org",
    "w3schools": "https://www.w3schools.com",
}


def new_result(text):
    return {
        "reply": text,
        "url": "",
        "new_tab": False,
        "timer_seconds": 0,
        "timer_label": "",
        "stop_timer": False,
        "refresh_reminders": False,
    }


def clean_text(text):
    # lowercase, drop apostrophes, turn other punctuation into spaces
    result = ""
    for ch in text.lower():
        if ch.isalnum():
            result = result + ch
        elif ch == "'" or ch == "\u2019":
            result = result + ""
        else:
            result = result + " "
    return " ".join(result.split())


def get_now(client_time):
    if client_time != "":
        try:
            return datetime.strptime(client_time, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            pass
    return datetime.now()


# ---------- reminders (also used by app.py) ----------

def get_reminders(pending_only):
    if pending_only:
        return db.query_all("SELECT * FROM reminders WHERE done = 0 ORDER BY id DESC")
    return db.query_all("SELECT * FROM reminders ORDER BY done ASC, id DESC")


def add_reminder(text):
    db.run_sql(
        "INSERT INTO reminders (text, done, created_at) VALUES (?, 0, ?)",
        (text, db.now_text()),
    )


def toggle_reminder(reminder_id):
    row = db.query_one("SELECT done FROM reminders WHERE id = ?", (reminder_id,))
    if row is None:
        return
    if row["done"] == 1:
        new_value = 0
    else:
        new_value = 1
    db.run_sql("UPDATE reminders SET done = ? WHERE id = ?", (new_value, reminder_id))


def delete_reminder(reminder_id):
    db.run_sql("DELETE FROM reminders WHERE id = ?", (reminder_id,))


# ---------- timer ----------

def read_duration(words):
    # returns the first number and the unit word that follows it
    for i in range(len(words)):
        digits = ""
        rest = ""
        for ch in words[i]:
            if ch.isdigit() and rest == "":
                digits = digits + ch
            else:
                rest = rest + ch
        if digits != "":
            unit_word = rest
            if unit_word == "" and i + 1 < len(words):
                unit_word = words[i + 1]
            return int(digits), unit_word
    return 0, ""


def try_timer(clean, lower, now):
    words = clean.split()
    if "timer" not in words and "pomodoro" not in words and "countdown" not in words:
        return None

    result = new_result("")
    if "stop" in words or "cancel" in words:
        result["reply"] = "Timer stopped."
        result["stop_timer"] = True
        return result

    if "pomodoro" in words:
        result["reply"] = "Pomodoro started: 25 minutes of focus. Take a 5 minute break when it ends."
        result["timer_seconds"] = 25 * 60
        result["timer_label"] = "Pomodoro, 25 minutes"
        return result

    number, unit_word = read_duration(words)
    if number == 0:
        result["reply"] = "For how long? Try: set a timer for 25 minutes."
        return result

    if unit_word.startswith("sec"):
        unit = "second"
        multiplier = 1
    elif unit_word.startswith("h"):
        unit = "hour"
        multiplier = 3600
    else:
        unit = "minute"
        multiplier = 60

    seconds = number * multiplier
    if seconds > 24 * 3600:
        result["reply"] = "That is longer than a day. Please choose a shorter timer."
        return result

    label = str(number) + " " + unit
    if number != 1:
        label = label + "s"
    result["reply"] = "Timer set for " + label + ". Stay focused."
    result["timer_seconds"] = seconds
    result["timer_label"] = label
    return result


# ---------- reminders ----------

def try_reminders(clean, lower, now):
    prefixes = ["remind me to ", "remind me ", "add reminder to ", "add reminder ", "set reminder to ", "set reminder "]
    for prefix in prefixes:
        if clean.startswith(prefix):
            task = clean[len(prefix):].strip()
            if task == "":
                return new_result("What should I remind you about?")
            task = task[0].upper() + task[1:]
            add_reminder(task)
            result = new_result("Reminder saved: " + task + ".")
            result["refresh_reminders"] = True
            return result

    words = clean.split()
    if "reminders" in words or clean == "reminder":
        pending = get_reminders(True)
        if len(pending) == 0:
            return new_result("You have no pending reminders.")
        text = "You have " + str(len(pending)) + " pending reminder(s):"
        number = 1
        for item in pending:
            text = text + "\n" + str(number) + ". " + item["text"]
            number = number + 1
        return new_result(text)
    return None


# ---------- study report ----------

def find_subject_in_text(clean):
    padded = " " + clean + " "
    subjects = db.query_all("SELECT * FROM subjects ORDER BY id")
    for subject in subjects:
        if " " + subject["name"].lower() + " " in padded:
            return subject
    return None


def try_report(clean, lower, now):
    words = clean.split()

    if clean.startswith("add subject"):
        name = clean[len("add subject"):].strip()
        if name == "":
            return new_result("Which subject? Try: add subject biology.")
        ok, message = report.add_subject(name.title())
        return new_result(message)

    if clean.startswith("add chapter"):
        rest = clean[len("add chapter"):].strip()
        if rest == "":
            return new_result("Try: add chapter optics to physics.")
        subjects = db.query_all("SELECT * FROM subjects ORDER BY id")
        for subject in subjects:
            for joiner in ["to", "in", "for"]:
                ending = " " + joiner + " " + subject["name"].lower()
                if clean.endswith(ending):
                    title = clean[len("add chapter"):len(clean) - len(ending)].strip()
                    if title == "":
                        return new_result("Give the chapter a name, like: add chapter optics to physics.")
                    ok, message = report.add_chapter(subject["id"], "", title.title())
                    return new_result(message + " (" + subject["name"] + ")")
        return new_result("I could not find that subject. Say 'show subjects' to see the list.")

    if "subjects" in words and len(words) <= 4:
        stats = report.get_all_subject_stats()
        if len(stats) == 0:
            return new_result("You have no subjects yet. Try: add subject biology.")
        text = "Your subjects:"
        for item in stats:
            text = text + "\n- " + item["name"] + ": " + str(item["percent"]) + "% done"
        return new_result(text)

    if "progress" in words:
        subject = find_subject_in_text(clean)
        if subject is not None:
            item = report.get_subject_stats(subject["id"])
            text = (item["name"] + ": " + str(item["percent"]) + "% of the checklist is done. "
                    + str(item["completed_chapters"]) + " of " + str(item["total_chapters"])
                    + " chapters are fully complete.")
            return new_result(text)
        overview = report.get_overview()
        text = ("Overall progress is " + str(overview["percent"]) + "%. "
                + str(overview["done_tasks"]) + " checklist items are done and "
                + str(overview["pending_tasks"]) + " are pending across "
                + str(overview["total_subjects"]) + " subjects and "
                + str(overview["total_chapters"]) + " chapters.")
        return new_result(text)
    return None


# ---------- calculator ----------

def read_number(text):
    if text == "":
        return None
    for ch in text:
        if not (ch.isdigit() or ch == "."):
            return None
    try:
        return float(text)
    except ValueError:
        return None


def format_number(value):
    if value == int(value):
        return str(int(value))
    return str(round(value, 4))


def tokenize_math(expression):
    tokens = []
    number = ""
    for ch in expression:
        if ch.isdigit() or ch == ".":
            number = number + ch
        elif ch == " ":
            if number != "":
                tokens.append(number)
                number = ""
        elif ch in "+-*/":
            if number != "":
                tokens.append(number)
                number = ""
            tokens.append(ch)
        else:
            return None
    if number != "":
        tokens.append(number)
    return tokens


def calculate(tokens):
    # returns (ok, value or message); no eval, just two passes
    numbers = []
    operators = []
    expect_number = True
    sign = 1
    for token in tokens:
        if expect_number:
            if token == "-":
                sign = -sign
            elif token == "+" or token == "*" or token == "/":
                return False, "I could not read that sum."
            else:
                value = read_number(token)
                if value is None:
                    return False, "I could not read that sum."
                numbers.append(sign * value)
                sign = 1
                expect_number = False
        else:
            if token == "+" or token == "-" or token == "*" or token == "/":
                operators.append(token)
                expect_number = True
            else:
                return False, "I could not read that sum."
    if expect_number or len(numbers) == 0:
        return False, "I could not read that sum."

    # first pass: multiply and divide
    values = [numbers[0]]
    low_ops = []
    for i in range(len(operators)):
        op = operators[i]
        right = numbers[i + 1]
        if op == "*":
            values[len(values) - 1] = values[len(values) - 1] * right
        elif op == "/":
            if right == 0:
                return False, "I cannot divide by zero."
            values[len(values) - 1] = values[len(values) - 1] / right
        else:
            low_ops.append(op)
            values.append(right)

    # second pass: add and subtract
    answer = values[0]
    for i in range(len(low_ops)):
        if low_ops[i] == "+":
            answer = answer + values[i + 1]
        else:
            answer = answer - values[i + 1]

    if abs(answer) > 1e15:
        return False, "That number is too large for me."
    return True, answer


def try_calculator(clean, lower, now):
    text = lower.replace("%", " percent ").replace("?", " ").replace(",", "")
    words = text.split()

    # percentage: "what is 25% of 400"
    if "percent" in words and "of" in words:
        i = words.index("percent")
        j = words.index("of")
        if i >= 1 and j + 1 < len(words):
            a = read_number(words[i - 1])
            b = read_number(words[j + 1])
            if a is not None and b is not None:
                answer = a * b / 100
                return new_result(format_number(a) + "% of " + format_number(b) + " is " + format_number(answer) + ".")

    # remove words like "calculate" or "what is" from the front
    lead_words = ["calculate", "calc", "solve", "compute", "evaluate", "what", "what's", "whats",
                  "is", "the", "answer", "of", "find", "tell", "me", "value"]
    while len(words) > 0 and words[0] in lead_words:
        words = words[1:]

    # turn spoken operators into symbols
    new_words = []
    for word in words:
        if word == "plus":
            new_words.append("+")
        elif word == "minus":
            new_words.append("-")
        elif word == "times" or word == "x" or word == "multiply" or word == "multiplied":
            new_words.append("*")
        elif word == "divided" or word == "divide":
            new_words.append("/")
        elif word == "by":
            continue
        else:
            new_words.append(word)
    expression = " ".join(new_words)

    has_digit = False
    for ch in expression:
        if ch.isdigit():
            has_digit = True
    if not has_digit:
        return None

    tokens = tokenize_math(expression)
    if tokens is None or len(tokens) < 3:
        return None

    ok, value = calculate(tokens)
    if not ok:
        return new_result(value)
    return new_result("The answer is " + format_number(value) + ".")


# ---------- opening pages and websites ----------

def try_navigation(clean, lower, now):
    prefixes = ["open ", "go to ", "take me to ", "launch "]
    target = ""
    found = False
    for prefix in prefixes:
        if clean.startswith(prefix):
            target = clean[len(prefix):].strip()
            found = True
            break
    if not found:
        return None

    for site in WEBSITES:
        if site in target:
            result = new_result("Opening " + site.title() + " in a new tab.")
            result["url"] = WEBSITES[site]
            result["new_tab"] = True
            return result

    for page in PAGES:
        if page[0] in target:
            result = new_result("Opening " + page[2] + ".")
            result["url"] = page[1]
            return result

    return new_result("I do not know how to open that. Try: open dashboard, open study report, open youtube.")


def try_search(clean, lower, now):
    for prefix in ["search for ", "search ", "google "]:
        if lower.startswith(prefix):
            query = lower[len(prefix):].strip()
            if query == "":
                return new_result("What should I search for?")
            result = new_result("Searching Google for: " + query)
            result["url"] = "https://www.google.com/search?q=" + urllib.parse.quote_plus(query)
            result["new_tab"] = True
            return result
    if lower.strip() == "search":
        return new_result("What should I search for? Try: search python loops.")
    return None


# ---------- time and date ----------

def try_time_date(clean, lower, now):
    words = clean.split()
    if len(words) > 6:
        return None
    if "time" in words:
        return new_result("It is " + now.strftime("%I:%M %p") + ".")
    if "date" in words or "today" in words or ("day" in words and "what" in words):
        return new_result("Today is " + now.strftime("%A, %d %B %Y") + ".")
    return None


# ---------- built-in answers ----------

def try_answers(clean, lower, now):
    padded = " " + clean + " "
    for key in ANSWERS:
        if " " + key + " " in padded:
            return new_result(ANSWERS[key])
    return None


HANDLERS = [
    try_timer,
    try_reminders,
    try_report,
    try_calculator,
    try_navigation,
    try_search,
    try_time_date,
    try_answers,
]


def handle_command(message, client_time=""):
    lower = message.strip().lower()
    clean = clean_text(lower)
    if clean == "":
        return new_result("Please type or say a command.")

    now = get_now(client_time)
    for handler in HANDLERS:
        result = handler(clean, lower, now)
        if result is not None:
            return result
    return new_result("I am not sure about that yet. Say 'what can you do' to see the commands I understand.")
