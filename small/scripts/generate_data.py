"""Generate a synthetic goal -> plan dataset in a compact JSON format for small models.

Design rules (so a ~100M model can learn them):
- The plan is a deterministic function of what the goal text says. Optional steps
  (login, deploy, publish, enclosure...) appear only when the goal asks for them;
  clarifying questions appear only when key info is missing from the goal.
- Task ids are t1..tN in order and depends_on only points to earlier tasks,
  so every plan is a valid DAG.
- Some subjects are held out of train/validation and only appear in test,
  to measure generalization to unseen goals.

Usage: python scripts/generate_data.py [--train 3000] [--val 200] [--test 200] [--seed 33]
"""
import argparse
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------- subjects
# (name, [features]) — first 2-3 features are the defaults when the goal names none.
WEB = [
    ("expense tracker", ["add and edit expenses", "category totals", "monthly report", "CSV export"]),
    ("recipe manager", ["save recipes", "search by ingredient", "shopping list", "weekly meal planner"]),
    ("personal blog", ["write and publish posts", "tag pages", "comments", "RSS feed"]),
    ("event booking site", ["event listings", "seat booking", "booking confirmation emails", "admin dashboard"]),
    ("inventory dashboard", ["product list", "low-stock alerts", "supplier records", "sales chart"]),
    ("quiz app", ["question bank", "timed quizzes", "score history", "leaderboard"]),
    ("URL shortener", ["short link creation", "redirects", "click statistics", "link expiry"]),
    ("job board", ["job listings", "search filters", "application form", "employer dashboard"]),
    ("portfolio website", ["project gallery", "about page", "contact form", "blog section"]),
    ("note-taking app", ["create and edit notes", "tags", "full-text search", "markdown preview"]),
    ("library catalog", ["book catalog", "borrow requests", "due-date reminders", "member accounts"]),
    ("restaurant ordering site", ["menu page", "cart and checkout", "order tracking", "kitchen view"]),
    ("hotel booking site", ["room listings", "date availability search", "booking form", "booking history"]),
    ("online poll app", ["create polls", "voting", "live results", "share links"]),
]
WEB_TEST = [
    ("classroom attendance tracker", ["mark attendance", "class reports", "absence alerts", "CSV export"]),
    ("gym membership portal", ["member sign-up", "class schedule", "payment history", "trainer profiles"]),
]

MOBILE = [
    ("habit tracker", ["daily check-ins", "streak counter", "reminders", "progress charts"]),
    ("fitness log", ["workout logging", "exercise library", "progress charts", "rest timer"]),
    ("water intake reminder", ["intake logging", "hourly reminders", "daily goal", "weekly summary"]),
    ("flashcard app", ["create decks", "spaced repetition", "study sessions", "progress stats"]),
    ("budget app", ["income and expense entry", "monthly budget", "spending charts", "bill reminders"]),
    ("weather app", ["current weather", "7-day forecast", "saved cities", "rain alerts"]),
    ("podcast player", ["podcast search", "episode downloads", "playback controls", "sleep timer"]),
    ("to-do list app", ["add and complete tasks", "due dates", "reminders", "task categories"]),
    ("expense splitter", ["group creation", "shared expenses", "balance calculation", "settle-up records"]),
    ("reading tracker", ["book list", "reading progress", "reading goals", "notes and highlights"]),
    ("meditation timer", ["timer sessions", "ambient sounds", "session history", "daily reminders"]),
    ("recipe app", ["recipe list", "ingredient search", "favorites", "cooking timer"]),
]
MOBILE_TEST = [
    ("pet care tracker", ["feeding log", "vet visit reminders", "weight chart", "multiple pets"]),
    ("bus timetable app", ["route search", "live arrival times", "favorite stops", "offline timetable"]),
]
PLATFORMS = ["Android", "iOS", "Flutter", "React Native"]

LEARN = [
    ("Python", ["variables and data types", "conditions and loops", "functions", "lists and dictionaries", "file handling"]),
    ("JavaScript", ["variables and types", "functions", "arrays and objects", "DOM manipulation", "async and fetch"]),
    ("SQL", ["SELECT queries", "filtering and sorting", "joins", "grouping and aggregates", "indexes"]),
    ("Git", ["commits and history", "branches", "merging", "remotes and pull requests", "resolving conflicts"]),
    ("React", ["components and JSX", "props and state", "event handling", "hooks", "fetching data"]),
    ("Docker", ["images and containers", "Dockerfiles", "volumes", "networking", "Docker Compose"]),
    ("the Linux command line", ["navigating files", "file permissions", "pipes and redirection", "processes", "shell scripts"]),
    ("data structures", ["arrays and lists", "stacks and queues", "hash maps", "trees", "graphs"]),
    ("machine learning basics", ["data preparation", "linear regression", "classification", "model evaluation", "overfitting and regularization"]),
    ("Java", ["syntax and types", "classes and objects", "collections", "exceptions", "file I/O"]),
    ("C programming", ["variables and types", "control flow", "functions", "pointers", "memory management"]),
    ("statistics", ["descriptive statistics", "probability", "distributions", "hypothesis testing", "regression"]),
    ("Excel", ["formulas", "sorting and filtering", "lookup functions", "pivot tables", "charts"]),
    ("TypeScript", ["basic types", "interfaces", "generics", "modules", "type narrowing"]),
]
LEARN_TEST = [
    ("Rust", ["ownership and borrowing", "structs and enums", "error handling", "traits", "collections"]),
    ("Kotlin", ["variables and null safety", "functions", "classes", "collections", "coroutines"]),
]
LEVELS = {"beginner": "with no prior experience", "intermediate": "beyond the basics"}

AI = [
    ("spam email classifier", "labeled emails", "text"),
    ("movie recommender", "user ratings", "tabular"),
    ("traffic sign classifier", "traffic sign images", "image"),
    ("plant disease image classifier", "leaf images", "image"),
    ("product review sentiment analyzer", "product reviews", "text"),
    ("house price predictor", "house sale records", "tabular"),
    ("handwritten digit recognizer", "digit images", "image"),
    ("customer churn predictor", "customer records", "tabular"),
    ("face mask detector", "photos of people", "image"),
    ("news topic classifier", "news articles", "text"),
    ("sales forecasting model", "past sales data", "tabular"),
    ("music genre classifier", "audio clips", "audio"),
]
AI_TEST = [
    ("fake news detector", "news headlines", "text"),
    ("crop yield predictor", "farm and weather records", "tabular"),
]

RESEARCH = [
    "how sleep hours affect exam scores among students",
    "the speed of different sorting algorithms",
    "CNNs versus vision transformers on small image datasets",
    "social media usage among college students",
    "energy use of household appliances",
    "the effect of data augmentation on small datasets",
    "student opinions on online versus offline classes",
    "battery life of phones under different settings",
    "the accuracy of free speech-to-text tools",
    "traffic patterns near my college",
]
RESEARCH_TEST = [
    "the impact of caffeine on reaction time",
    "LoRA rank versus fine-tuning quality",
]

BUSINESS = [
    "online clothing store", "home bakery", "tutoring service", "freelance web design business",
    "mobile repair shop", "coffee cart", "handmade jewelry shop", "social media marketing agency",
    "printing and photocopy shop", "food delivery service for offices", "used electronics store",
    "fitness coaching service",
]
BUSINESS_TEST = ["photography studio", "used book store"]

IOT = [
    ("smart plant watering system", ["soil moisture sensing", "pump control", "watering schedule"]),
    ("home temperature monitor", ["temperature and humidity readings", "phone dashboard", "high-temperature alerts"]),
    ("door alarm", ["door open detection", "buzzer alarm", "phone notification"]),
    ("smart light switch", ["relay control", "phone control", "on/off schedule"]),
    ("weather station", ["temperature and pressure sensing", "rain detection", "data logging"]),
    ("line-following robot", ["IR line sensing", "motor control", "speed tuning"]),
    ("RFID attendance system", ["RFID card reading", "attendance logging", "LCD display"]),
    ("air quality monitor", ["gas sensor readings", "display output", "air quality alerts"]),
    ("smart doorbell", ["button press detection", "camera snapshot", "phone notification"]),
    ("energy meter", ["current sensing", "power calculation", "usage dashboard"]),
]
IOT_TEST = [
    ("smart parking sensor", ["distance sensing", "slot status LEDs", "occupancy dashboard"]),
]
BOARDS = ["Arduino Uno", "ESP32", "Raspberry Pi Pico", "Raspberry Pi"]

EVENTS = [
    ("birthday party", 25), ("college tech fest", 300), ("family reunion", 40), ("team offsite", 20),
    ("charity run", 150), ("hackathon", 100), ("farewell party", 50), ("workshop on AI tools", 60),
    ("wedding reception", 200), ("product launch event", 80), ("book club meetup", 15),
]
EVENTS_TEST = [("science fair", 120), ("alumni meetup", 70)]


# ---------------------------------------------------------------- helpers
def cap(s):
    return s[0].upper() + s[1:]


def join(items):
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " and " + items[-1]


def article(word):
    w = word.lower()
    if w.startswith(("use", "uni", "url", "one", "eu")):
        return "a"
    if w.startswith(("hour", "honest")):
        return "an"
    return "an" if w[0] in "aeiou" else "a"


AUDIENCES = [("for my college project", "college project"), ("for a client", "client work"),
             ("for my small business", "small-business use"), ("for personal use", "personal use"),
             ("for my team", "team use"), ("for my startup", "startup MVP")]
DEADLINES = ["in 1 week", "in 2 weeks", "in a month", "by next month", "in 3 months"]
CITIES = ["Kochi", "Bengaluru", "Pune", "Chennai", "Hyderabad", "Delhi", "Mumbai", "Jaipur", "Kolkata",
          "Ahmedabad", "Thiruvananthapuram", "Coimbatore", "Lucknow", "Indore", "my town"]


def casual(rng, text):
    """Users often type in lowercase or end with a period."""
    if rng.random() < 0.3:
        text = text[0].lower() + text[1:]
    if rng.random() < 0.15:
        text += "."
    return text


def extras(rng, goal, analysis):
    """Optional audience and deadline slots shared by software and AI goals."""
    if rng.random() < 0.4:
        phrase, label = rng.choice(AUDIENCES)
        goal += " " + phrase
        analysis += f" Scope for {label}."
    if rng.random() < 0.35:
        d = rng.choice(DEADLINES)
        goal += " " + d
        analysis += f" Deadline {d}: build only the listed features first."
    return goal, analysis


class Plan:
    def __init__(self, goal, analysis, questions):
        self.goal, self.analysis, self.questions = goal, analysis, questions
        self.tasks = []

    def add(self, title, deps, done):
        tid = f"t{len(self.tasks) + 1}"
        self.tasks.append({"id": tid, "title": title, "depends_on": list(deps), "done_when": done})
        return tid

    def to_json(self):
        return json.dumps({"goal": self.goal, "analysis": self.analysis, "questions": self.questions,
                           "tasks": self.tasks}, ensure_ascii=False, separators=(",", ":"))


def record(goal, plan, category):
    return {"category": category, "messages": [
        {"role": "user", "content": goal},
        {"role": "assistant", "content": plan.to_json()},
    ]}


# ---------------------------------------------------------------- builders
def build_software(rng, subjects, kind):
    """kind: 'web' or 'mobile'."""
    name, feats = rng.choice(subjects)
    n = rng.choice([1, 2, 2, 3])
    named = rng.random() < 0.6
    chosen = rng.sample(feats, n) if named else feats[:3 if kind == "web" else 2]
    login = rng.random() < 0.3
    ship = rng.random() < 0.4
    platform = rng.choice(PLATFORMS) if (kind == "mobile" and rng.random() < 0.65) else None

    a = article(name)
    if kind == "web":
        base = rng.choice([f"Build {a} {name}", f"Create {a} {name}", f"I want to make {a} {name}",
                           f"Help me build {a} {name}", f"Plan how to build {a} {name}",
                           f"Make {a} {name}" if any(w in name for w in ("site", "app", "portal", "dashboard", "blog")) else f"Make {a} {name} web app"])
    else:
        what = f"{platform} {name}" if platform else f"{name} app" if "app" not in name else name
        a2 = article(what)
        base = rng.choice([f"Build {a2} {what}", f"Create {a2} {what}", f"I want to make {a2} {what}",
                           f"Help me build {a2} {what}", f"Develop {a2} {what}"])
        if kind == "mobile" and "app" not in base:
            base += " app"
    parts = [base]
    if named:
        parts.append(f"with {join(chosen)}")
    if login:
        parts.append(rng.choice(["and user login", "and user accounts"]) if named else rng.choice(["with user login", "with user accounts"]))
    goal = " ".join(parts)
    if ship:
        goal += rng.choice([", then deploy it", " and deploy it online", " and put it live"]) if kind == "web" \
            else rng.choice([" and publish it", ", then release it on the store"])

    if kind == "web":
        analysis = f"Web app for {join(chosen)}; agree the data model before building screens."
    else:
        analysis = f"{platform + ' app' if platform else 'Mobile app'} for {join(chosen)}; start with a single-device MVP."
    goal, analysis = extras(rng, goal, analysis)
    goal = casual(rng, goal)
    questions = []
    if kind == "mobile" and not platform:
        questions.append("Should it run on Android, iOS or both?")
    if kind == "web" and not login:
        questions.append("Will more than one person use it, or is it single-user?")
    if ship and kind == "web":
        questions.append("Do you already have a hosting provider or domain?")

    p = Plan(goal, analysis, questions)
    req = p.add(f"Define features and users for the {name}", [], f"Features ({join(chosen)}) and their users are written down.")
    data = p.add("Design the data model", [req], "Every field the features need is listed with its type.")
    setup = p.add(f"Set up the {platform + ' ' if platform else ''}project".replace("  ", " "), [req],
                  "The empty project builds and runs locally.")
    base_deps = [data, setup]
    if login:
        auth = p.add("Add user sign-up and login", base_deps, "A user can sign up, log in and log out.")
        base_deps = [auth]
    feat_ids = []
    for f in chosen:
        feat_ids.append(p.add(f"Build {f}", base_deps, f"The {f} feature works end to end with saved data."))
    test = p.add("Test the main workflows", feat_ids, f"Every feature passes manual checks with no errors.")
    if ship:
        if kind == "web":
            p.add("Deploy the app", [test], "The app is live at a public URL and loads without errors.")
        else:
            p.add("Publish to the app store", [test], "The app passes store review and can be installed.")
    return p


def build_learning(rng, subjects):
    skill, topics = rng.choice(subjects)
    level = rng.choice(list(LEVELS))
    n = rng.choice([3, 4, 5])
    chosen = topics[:n] if level == "beginner" else topics[1:1 + n] if n < 5 else topics
    weeks = rng.choice([None, None, 2, 4, 6, 8])
    project = rng.random() < 0.6
    goal = rng.choice([f"Learn {skill}", f"I want to learn {skill}", f"Teach me {skill}", f"Help me learn {skill}",
                       f"Make a study plan for {skill}"])
    goal += " " + LEVELS[level]
    if weeks:
        goal += f" in {weeks} weeks"
    if project:
        goal += rng.choice([" and build a small project", " and finish with a project"])
    goal = casual(rng, goal)
    questions = [] if weeks else ["How many hours per week can you study?"]
    pace = f"about {max(1, round(weeks * 7 / len(chosen)))} days per topic" if weeks else "one topic at a time"
    p = Plan(goal, f"{cap(level)} path through {len(chosen)} {skill} topics, {pace}, practising after each.", questions)
    prev = p.add(f"Set up tools for {skill}", [], f"You can run a first {skill} example on your own machine.") \
        if skill not in ("statistics", "data structures", "machine learning basics") else \
        p.add(f"Gather resources for {skill}", [], "One course or book and an exercise source are chosen.")
    ids = []
    for t in chosen:
        prev = p.add(f"Study {t}", [prev], f"You solve 3 practice exercises on {t} without help.")
        ids.append(prev)
    if project:
        p.add(f"Build a small {skill} project", [ids[-1]], f"A working project uses at least {min(3, len(chosen))} of the topics.")
    else:
        p.add("Review with a mixed quiz", [ids[-1]], "You score at least 80% on questions covering every topic.")
    return p


def build_ai(rng, subjects):
    name, data, modality = rng.choice(subjects)
    deploy = rng.random() < 0.4
    has_data = rng.random() < 0.5
    a = article(name)
    goal = rng.choice([f"Build {a} {name}", f"Train {a} {name}", f"Create {a} {name}", f"I want to make {a} {name}"])
    if has_data:
        goal += f" using my own {data}"
    if deploy:
        goal += rng.choice([" and deploy it as an API", " with a simple web demo"])
    questions = [] if has_data else [f"Do you already have {data}, or should we use a public dataset?"]
    model0 = {"text": "a TF-IDF plus logistic regression baseline", "tabular": "a gradient boosting baseline",
             "image": "a small pretrained CNN", "audio": "a spectrogram plus CNN baseline"}[modality]
    goal, analysis = extras(rng, goal, f"{cap(modality)} task; start with {model0} before trying larger models.")
    goal = casual(rng, goal)
    p = Plan(goal, analysis, questions)
    scope = p.add("Define the task and success metric", [], "Inputs, outputs and a target metric are written down.")
    collect = p.add(f"{'Prepare' if has_data else 'Collect'} the {data}", [scope],
                    "Data is in one folder with a short note on source and licence.")
    clean = p.add("Clean and split the data", [collect], "Train, validation and test splits exist with no overlap.")
    base = p.add("Train a baseline model", [clean], "Baseline score on the validation split is recorded.")
    improve = p.add("Improve the model", [base], "A change beats the baseline on validation.")
    ev = p.add("Evaluate on the test split", [improve], "Final test metric and error examples are reported.")
    if deploy:
        p.add("Wrap the model in an API or demo", [ev], "A request with a new example returns a prediction.")
    return p


def build_research(rng, subjects):
    topic = rng.choice(subjects)
    paper = rng.random() < 0.5
    survey = any(w in topic for w in ("students", "opinions", "college"))
    goal = rng.choice([f"Do a research project on {topic}", f"Research {topic}", f"Plan a study on {topic}",
                       f"I want to investigate {topic}"])
    if paper:
        goal += rng.choice([" and write a paper", " and write a report"])
    goal = casual(rng, goal)
    p = Plan(goal, "Narrow the question and fix the measurement before collecting data.",
             [] if paper else ["What should the final output be: a report, slides or a paper?"])
    q = p.add("Write a testable research question", [], "Hypothesis, scope and one measurable outcome are stated.")
    lit = p.add("Review related work", [q], "At least 5 relevant sources are summarised.")
    method = p.add("Design the survey" if survey else "Design the experiment", [q],
                   "Questions and sample size are fixed." if survey else "Variables, setup and repeats are fixed.")
    collect = p.add("Collect responses" if survey else "Run the experiment", [method], "Raw data is saved with notes on how it was gathered.")
    analyse = p.add("Analyse the results", [collect], "Main result is shown in a table or chart with uncertainty.")
    if paper:
        p.add("Write the paper" if "paper" in goal else "Write the report", [lit, analyse], "A full draft covers method, results and limitations.")
    else:
        p.add("Summarise findings", [lit, analyse], "A one-page summary answers the research question.")
    return p


def build_business(rng, subjects):
    name = rng.choice(subjects)
    online = rng.random() < 0.5
    budget = rng.choice([None, None, "10,000", "50,000", "1 lakh", "5 lakh"])
    a = article(name)
    goal = rng.choice([f"Start {a} {name}", f"Plan {a} {name}", f"I want to open {a} {name}", f"Help me launch {a} {name}"])
    if budget:
        goal += f" with a budget of Rs {budget}"
    city = rng.choice(CITIES) if rng.random() < 0.5 else None
    if city:
        goal += f" in {city}"
    if online:
        goal += rng.choice([" and sell online", " with an online presence"])
    goal = casual(rng, goal)
    questions = [] if city else ["Which city or area will you serve first?"]
    if not budget:
        questions.append("What is your starting budget?")
    p = Plan(goal, f"Validate demand for the {name}{' in ' + city if city else ''} cheaply before spending{' the Rs ' + budget if budget else ''}.", questions)
    m = p.add("Research customers and competitors", [], "Target customer and 3 competitors with prices are listed.")
    offer = p.add("Define the offer and pricing", [m], "Products or services and prices are fixed for launch.")
    legal = p.add("Handle registration and permits", [offer], "Required registrations and licences are applied for.")
    ops = p.add("Set up suppliers and operations", [offer], "Suppliers, tools and daily workflow are documented.")
    deps = [legal, ops]
    if online:
        deps.append(p.add("Set up the online store or page", [offer], "Customers can view the offer and contact or order online."))
    mk = p.add("Plan launch marketing", [offer], "A launch message and 2 channels are chosen.")
    p.add("Launch and review the first month", deps + [mk], "First sales are tracked against costs after 30 days.")
    return p


def build_iot(rng, subjects):
    name, feats = rng.choice(subjects)
    board = rng.choice(BOARDS) if rng.random() < 0.6 else None
    case = rng.random() < 0.35
    a = article(name)
    goal = rng.choice([f"Build {a} {name}", f"Make {a} {name}", f"I want to build {a} {name}", f"Design {a} {name}"])
    if board:
        goal += f" with {article(board)} {board}"
    if case:
        goal += rng.choice([" and a 3D-printed case", " in a proper enclosure"])
    goal = casual(rng, goal)
    questions = [] if board else ["Which board do you have: Arduino, ESP32 or Raspberry Pi?"]
    if any("phone" in f or "dashboard" in f for f in feats) and board in ("Arduino Uno", "Raspberry Pi Pico"):
        questions.append(f"The {board} has no built-in Wi-Fi; is adding a Wi-Fi module OK?")
    p = Plan(goal, f"Prototype on a breadboard and test each part before combining.", questions)
    req = p.add("List requirements and parts", [], f"Parts list covers {join(feats)} with power needs.")
    wire = p.add(f"Wire the prototype{' on the ' + board if board else ''}", [req], "Each sensor and output responds in a test sketch.")
    ids = [p.add(f"Program {f}", [wire], f"The {f} part works reliably on the bench.") for f in feats]
    test = p.add("Test the full system", ids, "The device runs 24 hours without a reset or wrong reading.")
    if case:
        p.add("Build the enclosure", [test], "All parts fit in the case and the device still works.")
    return p


def build_event(rng, subjects):
    name, size = rng.choice(subjects)
    size = max(8, int(size * rng.choice([0.5, 0.8, 1, 1, 1.5, 2])) // 5 * 5)
    date_known = rng.random() < 0.5
    budget = rng.random() < 0.4
    a = article(name)
    goal = rng.choice([f"Plan {a} {name}", f"Organise {a} {name}", f"Help me plan {a} {name}"])
    goal += f" for about {size} people"
    if date_known:
        goal += rng.choice([" next month", " in three weeks", " in two months"])
    if budget:
        goal += " on a tight budget"
    goal = casual(rng, goal)
    questions = [] if date_known else ["What date or month are you targeting?"]
    p = Plan(goal, f"Fix date, budget and venue first; everything else depends on them.", questions)
    b = p.add("Set the budget and guest list", [], f"Budget and a list of about {size} people are fixed.")
    v = p.add("Book the venue", [b], "Venue is confirmed for the date with capacity for everyone.")
    inv = p.add("Send invitations", [v], "Invites are sent and RSVPs are being tracked.")
    food = p.add("Arrange food and supplies", [v], "Catering or food and supplies are ordered.")
    if size >= 100:
        vol = p.add("Recruit volunteers or staff", [v], "Every role on the day has a named person.")
        sched = p.add("Make the day-of schedule", [inv, food, vol], "A timed schedule is shared with helpers.")
    else:
        sched = p.add("Make the day-of schedule", [inv, food], "A timed schedule is shared with helpers.")
    p.add("Run a final check", [sched], "Checklist is complete two days before the event.")
    return p


CATS = {
    "web": (lambda r, test: build_software(r, WEB_TEST if test else WEB, "web")),
    "mobile": (lambda r, test: build_software(r, MOBILE_TEST if test else MOBILE, "mobile")),
    "learning": (lambda r, test: build_learning(r, LEARN_TEST if test else LEARN)),
    "ai": (lambda r, test: build_ai(r, AI_TEST if test else AI)),
    "research": (lambda r, test: build_research(r, RESEARCH_TEST if test else RESEARCH)),
    "business": (lambda r, test: build_business(r, BUSINESS_TEST if test else BUSINESS)),
    "iot": (lambda r, test: build_iot(r, IOT_TEST if test else IOT)),
    "events": (lambda r, test: build_event(r, EVENTS_TEST if test else EVENTS)),
}


def generate(rng, count, held_out, seen):
    rows, tries = [], 0
    cats = list(CATS)
    while len(rows) < count and tries < count * 50:
        tries += 1
        cat = cats[len(rows) % len(cats)]
        plan = CATS[cat](rng, held_out)
        if plan.goal in seen:
            continue
        seen.add(plan.goal)
        rows.append(record(plan.goal, plan, cat))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--train", type=int, default=3000)
    ap.add_argument("--val", type=int, default=200)
    ap.add_argument("--test", type=int, default=200, help="half seen-subject, half held-out-subject goals")
    ap.add_argument("--seed", type=int, default=33)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    seen = set()
    train = generate(rng, args.train, False, seen)
    val = generate(rng, args.val, False, seen)
    test_seen = generate(rng, args.test // 2, False, seen)
    test_new = generate(rng, args.test - args.test // 2, True, seen)
    for r in test_seen:
        r["split_note"] = "seen_subject"
    for r in test_new:
        r["split_note"] = "held_out_subject"
    out = ROOT / "data"
    out.mkdir(exist_ok=True)
    for name, rows in (("train", train), ("validation", val), ("test", test_seen + test_new)):
        with open(out / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"{name}: {len(rows)} examples")


if __name__ == "__main__":
    main()
