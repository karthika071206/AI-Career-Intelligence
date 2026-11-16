"""Skill gap analysis: what is missing for a target role, how important it is and how to close the gap."""
from collections import Counter

from milestone2.catalog import norm_skill, normalise_skill_set
from milestone2.courses import COURSES

from .roles import ROLES, resolve_role

PRACTICE = {
    "python": "Solve 30 beginner problems and write one small automation script.",
    "sql": "Practise joins, GROUP BY and window functions on a public dataset.",
    "git": "Create a repository, use branches and open a pull request on your own project.",
    "docker": "Containerise a small Flask app with a Dockerfile and run it locally.",
    "kubernetes": "Deploy a container to a local minikube cluster and scale it to 3 replicas.",
    "aws": "Host a static site on S3 and launch one EC2 instance in the free tier.",
    "azure": "Create a free Azure account and deploy a web app and a storage account.",
    "machine learning": "Train, evaluate and compare 3 models on a Kaggle dataset.",
    "deep learning": "Build a small image or text classifier with a neural network.",
    "tensorflow": "Reproduce a Keras tutorial and then change the architecture.",
    "pytorch": "Write a training loop from scratch for a simple classifier.",
    "scikit-learn": "Build a Pipeline with GridSearchCV and report macro F1.",
    "pandas": "Clean a messy CSV: missing values, types, duplicates and group-by summaries.",
    "numpy": "Rewrite 5 Python loops as vectorised NumPy code.",
    "statistics": "Work through hypothesis testing and confidence intervals with real data.",
    "data visualization": "Recreate three charts from a news article using Plotly or Matplotlib.",
    "excel": "Build a pivot-table report with lookups for a sample sales sheet.",
    "power bi": "Build a 3-page dashboard from a public dataset and publish it.",
    "tableau": "Create a dashboard with filters and a calculated field on Tableau Public.",
    "rest api": "Build a CRUD API with validation, authentication and tests.",
    "flask": "Build a small app with login, a database and templates.",
    "django": "Follow the official tutorial and add one custom feature.",
    "javascript": "Build an interactive to-do app without a framework.",
    "typescript": "Convert a small JavaScript project to TypeScript with strict mode.",
    "react": "Build a multi-page app with state, props and API calls.",
    "html": "Build an accessible, semantic landing page.",
    "css": "Recreate a responsive layout using flexbox and grid.",
    "node.js": "Build an Express API connected to a database.",
    "linux": "Practise 40 core shell commands, permissions and log inspection.",
    "networking": "Learn the TCP/IP layers and capture traffic with Wireshark in a lab.",
    "security": "Work through OWASP Top 10 labs (for example OWASP Juice Shop) legally.",
    "penetration testing": "Complete beginner rooms on TryHackMe or Hack The Box and write a report.",
    "siem": "Set up a free Splunk or Elastic instance and write 3 detection queries.",
    "ci/cd": "Add a GitHub Actions workflow that tests and lints your repo on every push.",
    "terraform": "Provision a small cloud resource with Terraform and destroy it again.",
    "testing": "Add unit tests with pytest to one of your projects and reach 80% coverage.",
    "selenium": "Automate login and search tests for a demo website.",
    "data structures and algorithms": "Practise arrays, hash maps, trees and graphs; solve 50 problems.",
    "problem solving": "Do a timed coding or aptitude set every day for two weeks.",
    "communication": "Present a project for 5 minutes and ask for feedback; write a clear README.",
    "leadership": "Lead a small team project: plan tasks, run stand-ups and review outcomes.",
    "teamwork": "Contribute to a group or open-source project using pull requests and code review.",
    "project management": "Plan a project with milestones, risks and a backlog (Trello/Jira).",
    "data analysis": "Answer five business questions from one dataset and write up insights.",
    "user research": "Run 5 user interviews and summarise the findings as personas.",
    "mlflow": "Track experiments and register a model with MLflow.",
    "apache spark": "Process a large CSV with PySpark and compare timings with pandas.",
    "etl": "Build a pipeline that extracts from an API and loads into a database.",
    "airflow": "Schedule a daily DAG with two dependent tasks.",
    "data modeling": "Design a star schema for an e-commerce dataset.",
    "object-oriented programming": "Model a small system (library or bank) with classes and inheritance.",
    "java": "Build a console app with collections, interfaces and exceptions.",
    "c++": "Implement a linked list and a dynamic array with RAII.",
    "kotlin": "Build a small Android app in Kotlin.",
    "flutter": "Build a two-screen app with navigation and an API call.",
    "android": "Follow the Android Basics course and publish a sample APK.",
    "responsive design": "Make one site work well on phone, tablet and desktop.",
    "natural language processing": "Build a text classifier with TF-IDF and then with embeddings.",
    "linear algebra": "Implement matrix operations and PCA with NumPy.",
    "research writing": "Summarise 3 papers and write a one-page literature review.",
}

LEVEL_ORDER = {"High": 0, "Medium": 1, "Low": 2}


def courses_for(skill, limit=2):
    """Best courses covering a skill: free first, India providers first, easier levels first."""
    key = norm_skill(skill)
    found = [c for c in COURSES if key in {norm_skill(s) for s in c["skills"]}]
    found.sort(key=lambda c: (c["cost"] != "Free", c["region"] != "India", c["level"], c["hours"]))
    return [{"title": c["title"], "provider": c["provider"], "url": c["url"], "hours": c["hours"], "cost": c["cost"]} for c in found[:limit]]


def _demand():
    """How many roles require each skill (a proxy for how transferable it is)."""
    counts = Counter()
    for info in ROLES.values():
        counts.update({norm_skill(s) for s in info["skills"]})
    return counts


def analyze(skills, role, weak_topics=None):
    """Return the skill gap report for ``role`` given the user's ``skills``.

    ``weak_topics`` (optional) are interview topics the user scored badly on; matching missing skills move up in priority.
    """
    name = resolve_role(role)
    if name is None:
        raise ValueError(f"Unknown job role: {role!r}")
    required = ROLES[name]["skills"]
    have = normalise_skill_set(skills)
    weak = {norm_skill(t) for t in (weak_topics or [])}
    demand = _demand()
    matched = [s for s in required if norm_skill(s) in have]
    missing = [s for s in required if norm_skill(s) not in have]
    alignment = round(len(matched) / len(required) * 100, 1) if required else 0.0

    items = []
    for index, skill in enumerate(required):
        if norm_skill(skill) in have:
            continue
        key = norm_skill(skill)
        core = index < max(3, len(required) // 3)
        shared = demand[key] >= 5
        priority = "High" if (core or key in weak) else "Medium" if shared else "Low"
        reasons = []
        if core:
            reasons.append("listed among the core skills for this role")
        if shared:
            reasons.append(f"also required by {demand[key] - 1} other roles")
        if key in weak:
            reasons.append("you scored low on it in interview practice")
        courses = courses_for(skill)
        hours = courses[0]["hours"] if courses else 10
        items.append({"skill": skill, "priority": priority, "why": ("Needed because it is " + " and ".join(reasons) + ".") if reasons else "Rounds out the role's skill profile.",
                      "action": PRACTICE.get(key, f"Learn the basics of {skill} and apply it in a small project."),
                      "courses": courses, "estimated_hours": hours})
    items.sort(key=lambda r: (LEVEL_ORDER[r["priority"]], r["estimated_hours"]))
    total_hours = sum(i["estimated_hours"] for i in items)
    if alignment >= 85:
        readiness = "Role-ready: close the last gaps with a portfolio project."
    elif alignment >= 60:
        readiness = "Nearly there: focus on the High-priority gaps first."
    elif alignment >= 30:
        readiness = "Building: follow the roadmap below in priority order."
    else:
        readiness = "Starting out: begin with the High-priority skills and the beginner courses."
    return {"role": name, "summary": ROLES[name]["summary"], "alignment": alignment, "matched": matched, "missing": missing, "gaps": items,
            "required": list(required), "estimated_hours": total_hours, "weeks_at_10h": round(total_hours / 10, 1), "readiness": readiness}
