"""Topics, people and writing styles used to ask the teacher model for varied, realistic goals."""

# category -> subtopics the teacher is asked to write goals about
CATEGORIES = {
    "web app": ["personal tool", "small business site", "dashboard", "booking system", "portfolio", "e-commerce store",
                "community forum", "SaaS MVP"],
    "mobile app": ["habit or health tracker", "utility app", "social app", "offline-first app", "student app",
                   "local business app"],
    "small coding project": ["calculator", "command-line tool", "automation script", "web scraper", "file organizer",
                             "simple game", "chatbot", "browser extension", "Discord or Telegram bot"],
    "backend and APIs": ["REST API", "authentication service", "payment integration", "notification service",
                         "database migration"],
    "AI and machine learning": ["classifier", "recommendation system", "fine-tuning a model", "computer vision project",
                                "RAG chatbot", "time-series forecasting"],
    "data analysis": ["sales data analysis", "survey analysis", "dashboard in Excel or Power BI", "Kaggle competition",
                      "personal finance data"],
    "learning a programming skill": ["first programming language", "a new framework", "data structures and algorithms",
                                     "system design", "cloud and DevOps", "SQL and databases"],
    "exam and course preparation": ["university semester exams", "competitive exam", "certification exam",
                                    "online course completion", "language proficiency test"],
    "language and music learning": ["spoken language", "musical instrument", "singing", "sign language"],
    "career and job search": ["first job", "career switch", "internship", "resume and LinkedIn", "interview preparation",
                              "promotion at work"],
    "freelancing and side income": ["start freelancing", "first client", "online course creation", "selling templates",
                                    "tutoring online"],
    "starting a business": ["food business", "retail shop", "online store", "service business", "app startup",
                            "agency"],
    "content creation": ["YouTube channel", "blog", "podcast", "Instagram page", "newsletter"],
    "writing projects": ["novel", "research paper", "technical book", "thesis", "short story collection"],
    "research project": ["college research project", "survey-based study", "benchmarking experiment",
                         "literature review"],
    "college and final-year project": ["final-year engineering project", "hackathon project", "mini project",
                                       "group project"],
    "IoT and electronics": ["home automation", "sensor monitoring", "robot", "wearable", "3D printing project"],
    "fitness and healthy habits": ["run a 5k or 10k", "start going to the gym", "daily walking habit", "yoga routine",
                                   "better sleep schedule"],
    "cooking and meal planning": ["learn to cook basics", "weekly meal prep", "bake bread", "cook for a family event"],
    "personal productivity": ["wake up early", "read more books", "reduce screen time", "organise my week",
                              "build a study routine"],
    "events and trips": ["birthday party", "college fest", "weekend trip", "family trip abroad", "wedding planning",
                         "workshop or meetup"],
    "home and moving": ["move to a new city", "set up a home office", "declutter the house", "renovate a room"],
    # held out: appear only in the test set, to measure how well the model handles unseen kinds of goals
    "gardening": ["balcony vegetable garden", "indoor plants", "compost at home", "terrace garden"],
    "volunteering and community": ["organise a cleanup drive", "teach kids for free", "start a book donation drive",
                                   "run a blood donation camp"],
    "photography and video": ["learn photography", "start a photo business", "make a short film", "edit travel videos"],
}
HELD_OUT = {"gardening", "volunteering and community", "photography and video"}

PEOPLE = [
    "a college student in India", "a school teacher", "a working software engineer", "a small shop owner",
    "a beginner with no technical background", "a freelancer", "a parent with little free time",
    "a final-year engineering student", "a startup founder", "a retired person", "a designer",
    "a high-school graduate preparing for college",
]

STYLES = [
    "very short, 3 to 7 words, no punctuation",
    "casual and lowercase, the way people type in a chat app",
    "with one or two spelling or grammar mistakes, like a fast typist",
    "detailed, mentioning a deadline, budget or tool they want to use",
    "phrased as a request, starting with words like 'help me', 'can you', or 'i want to'",
    "phrased as a question, like 'how do i ...'",
    "in Indian English, natural and informal",
    "formal and specific, like a project brief in one or two sentences",
]

# Messages that are NOT goals; GoalMind must answer with a short reply instead of inventing a plan
NON_GOAL_KINDS = [
    "a greeting or small talk, like 'hi' or 'how are you'",
    "a thank-you or goodbye",
    "a general knowledge question, like 'what is recursion' or 'who invented the internet'",
    "a request to write a whole program or app for them, like 'give me the full python code for a calculator'",
    "a request to explain a concept in simple terms",
    "a maths or homework question with a single answer",
    "a request for an opinion or recommendation, like 'which laptop should i buy'",
    "a question about what GoalMind is or what it can do",
    "random characters, a single word, or an unclear message",
    "a request to translate or summarise some text",
]

# Follow-ups sent after GoalMind has already given a plan in the same chat
FOLLOW_UP_KINDS = {
    "add": "ask to add a step or feature to the plan (for example a login step, testing, a budget step)",
    "remove": "ask to remove or skip one of the steps",
    "shorter": "ask for a shorter or simpler plan",
    "deadline": "mention a tight deadline or limited time, so the plan should be trimmed",
    "change_tool": "ask to use a different tool, platform or approach than the plan assumed",
    "explain_step": "ask what one specific step means or how to do it",
    "code": "ask for the code, or to do the work for them",
    "thanks": "say thanks or that the plan looks good",
    "answer_question": "answer one of the plan's clarifying questions with a short fact",
}
# which follow-ups should produce an updated plan (the rest produce a reply)
PLAN_FOLLOW_UPS = {"add", "remove", "shorter", "deadline", "change_tool", "answer_question"}

# Python syntax and logic questions: GoalMind explains how it works in simple words with a short example
PYTHON_TOPICS = [
    "variables and assignment", "int, float and str types", "type conversion with int() and str()", "input() and print()",
    "f-strings", "arithmetic operators and // and %", "comparison and logical operators (and, or, not)",
    "if / elif / else", "nested if statements", "for loops with range()", "for loops over a list", "while loops",
    "break and continue", "lists: creating, indexing and slicing", "list methods: append, insert, remove, pop",
    "list comprehensions", "tuples", "dictionaries: keys, values, items()", "looping over a dictionary", "sets",
    "string methods: upper, lower, strip, split, join", "string slicing", "defining functions with def",
    "function parameters and return values", "default and keyword arguments", "*args and **kwargs",
    "lambda functions", "map() and filter()", "sorted() with key", "enumerate() and zip()",
    "variable scope: local and global", "try / except / finally", "raising exceptions",
    "reading and writing files with open() and with", "importing modules", "classes and __init__",
    "methods and self", "inheritance", "recursion", "generators and yield", "None and truthy / falsy values",
    "the if __name__ == '__main__' check",
]
# appear only in the test set, to check explanations of topics the model never trained on
SYNTAX_HELD_OUT = {"generators and yield", "sets", "enumerate() and zip()"}
SYNTAX_STYLES = [
    "what is the syntax of {t} in python", "how does {t} work in python", "explain {t} in simple terms",
    "python {t} example", "i dont understand {t}", "when should i use {t}?",
    "difference between two related things within {t}", "how do i use {t} in python, give a small example",
]
