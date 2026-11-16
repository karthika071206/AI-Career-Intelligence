"""Learning-path course catalogue and path builder.

Course links point to well-known official course / documentation pages or to search
results pages on the provider, so they stay valid when individual course slugs change.
Hours and levels are approximate. Verify price and content on the provider site.
"""
from collections import OrderedDict

COURSES = [
    {"id": 'py-kaggle', "title": 'Kaggle Learn: Python', "provider": 'Kaggle', "url": 'https://www.kaggle.com/learn/python', "hours": 5, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Python']},
    {"id": 'py-cs50p', "title": "CS50's Introduction to Programming with Python", "provider": 'Harvard CS50', "url": 'https://cs50.harvard.edu/python/', "hours": 40, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Python', 'Problem Solving']},
    {"id": 'py-nptel', "title": 'Programming, Data Structures and Algorithms using Python', "provider": 'NPTEL / SWAYAM', "url": 'https://nptel.ac.in/courses', "hours": 60, "level": 2, "cost": 'Free', "region": 'India', "skills": ['Python', 'Data Structures and Algorithms']},
    {"id": 'java-mooc', "title": 'Java Programming MOOC', "provider": 'University of Helsinki', "url": 'https://java-programming.mooc.fi/', "hours": 80, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Java', 'Object-Oriented Programming']},
    {"id": 'java-guvi', "title": 'Java Programming (Tamil/English)', "provider": 'GUVI', "url": 'https://www.guvi.in/courses/', "hours": 30, "level": 1, "cost": 'Paid', "region": 'India', "skills": ['Java']},
    {"id": 'cpp-learn', "title": 'Learn C++', "provider": 'learncpp.com', "url": 'https://www.learncpp.com/', "hours": 60, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['C++']},
    {"id": 'js-info', "title": 'The Modern JavaScript Tutorial', "provider": 'javascript.info', "url": 'https://javascript.info/', "hours": 40, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['JavaScript']},
    {"id": 'js-fcc', "title": 'JavaScript Algorithms and Data Structures', "provider": 'freeCodeCamp', "url": 'https://www.freecodecamp.org/learn', "hours": 50, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['JavaScript', 'Problem Solving']},
    {"id": 'html-mdn', "title": 'Learn Web Development: HTML', "provider": 'MDN Web Docs', "url": 'https://developer.mozilla.org/en-US/docs/Learn_web_development', "hours": 20, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['HTML']},
    {"id": 'css-mdn', "title": 'Learn Web Development: CSS', "provider": 'MDN Web Docs', "url": 'https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Styling_basics', "hours": 25, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['CSS']},
    {"id": 'resp-web', "title": 'Learn Responsive Design', "provider": 'web.dev', "url": 'https://web.dev/learn/design', "hours": 8, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Responsive Design']},
    {"id": 'sql-kaggle', "title": 'Kaggle Learn: Intro to SQL', "provider": 'Kaggle', "url": 'https://www.kaggle.com/learn/intro-to-sql', "hours": 3, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['SQL']},
    {"id": 'sql-bolt', "title": 'SQLBolt Interactive SQL Lessons', "provider": 'SQLBolt', "url": 'https://sqlbolt.com/', "hours": 6, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['SQL']},
    {"id": 'sql-cs50', "title": "CS50's Introduction to Databases with SQL", "provider": 'Harvard CS50', "url": 'https://cs50.harvard.edu/sql/', "hours": 30, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['SQL', 'Data Modeling']},
    {"id": 'git-skills', "title": 'GitHub Skills', "provider": 'GitHub', "url": 'https://skills.github.com/', "hours": 6, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Git', 'GitHub']},
    {"id": 'git-book', "title": 'Pro Git (book)', "provider": 'git-scm.com', "url": 'https://git-scm.com/book/en/v2', "hours": 15, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Git']},
    {"id": 'dsa-neet', "title": 'NeetCode Roadmap', "provider": 'NeetCode', "url": 'https://neetcode.io/roadmap', "hours": 80, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Data Structures and Algorithms', 'Problem Solving']},
    {"id": 'dsa-coursera', "title": 'Algorithms Specialization / Part I', "provider": 'Coursera', "url": 'https://www.coursera.org/search?query=data%20structures%20and%20algorithms', "hours": 60, "level": 2, "cost": 'Paid', "region": 'Global', "skills": ['Data Structures and Algorithms']},
    {"id": 'flask-doc', "title": 'Flask Tutorial', "provider": 'Pallets Projects', "url": 'https://flask.palletsprojects.com/en/stable/tutorial/', "hours": 8, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Flask']},
    {"id": 'django-doc', "title": 'Django Official Tutorial', "provider": 'Django Software Foundation', "url": 'https://docs.djangoproject.com/en/stable/intro/tutorial01/', "hours": 12, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Django']},
    {"id": 'rest-fastapi', "title": 'FastAPI Tutorial', "provider": 'FastAPI', "url": 'https://fastapi.tiangolo.com/tutorial/', "hours": 10, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['REST API']},
    {"id": 'rest-guide', "title": 'REST API Tutorial', "provider": 'restfulapi.net', "url": 'https://restfulapi.net/', "hours": 5, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['REST API']},
    {"id": 'test-pytest', "title": 'Getting Started with pytest', "provider": 'pytest', "url": 'https://docs.pytest.org/en/stable/getting-started.html', "hours": 4, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Testing']},
    {"id": 'selenium-doc', "title": 'Selenium WebDriver Documentation', "provider": 'Selenium', "url": 'https://www.selenium.dev/documentation/webdriver/', "hours": 15, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Selenium', 'Testing']},
    {"id": 'react-learn', "title": 'Learn React', "provider": 'react.dev', "url": 'https://react.dev/learn', "hours": 20, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['React']},
    {"id": 'ts-handbook', "title": 'TypeScript Handbook', "provider": 'Microsoft', "url": 'https://www.typescriptlang.org/docs/handbook/intro.html', "hours": 10, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['TypeScript']},
    {"id": 'node-learn', "title": 'Learn Node.js', "provider": 'Node.js', "url": 'https://nodejs.org/en/learn', "hours": 12, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Node.js']},
    {"id": 'cs50w', "title": "CS50's Web Programming with Python and JavaScript", "provider": 'Harvard CS50', "url": 'https://cs50.harvard.edu/web/', "hours": 60, "level": 3, "cost": 'Free', "region": 'Global', "skills": ['Django', 'JavaScript', 'REST API']},
    {"id": 'kotlin-doc', "title": 'Kotlin Getting Started', "provider": 'JetBrains', "url": 'https://kotlinlang.org/docs/getting-started.html', "hours": 15, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Kotlin']},
    {"id": 'android-dev', "title": 'Android Basics with Kotlin', "provider": 'Google Developers', "url": 'https://developer.android.com/courses', "hours": 40, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Android', 'Kotlin']},
    {"id": 'flutter-lab', "title": 'Flutter Codelabs', "provider": 'Flutter', "url": 'https://docs.flutter.dev/get-started/codelab', "hours": 15, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Flutter']},
    {"id": 'pandas-kaggle', "title": 'Kaggle Learn: Pandas', "provider": 'Kaggle', "url": 'https://www.kaggle.com/learn/pandas', "hours": 4, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Pandas']},
    {"id": 'numpy-quick', "title": 'NumPy: the absolute basics', "provider": 'NumPy', "url": 'https://numpy.org/doc/stable/user/absolute_beginners.html', "hours": 5, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['NumPy']},
    {"id": 'stats-khan', "title": 'Statistics and Probability', "provider": 'Khan Academy', "url": 'https://www.khanacademy.org/math/statistics-probability', "hours": 40, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Statistics']},
    {"id": 'excel-coursera', "title": 'Excel Skills for Data Analytics', "provider": 'Coursera', "url": 'https://www.coursera.org/search?query=excel%20data%20analytics', "hours": 30, "level": 1, "cost": 'Paid', "region": 'Global', "skills": ['Excel']},
    {"id": 'powerbi-ms', "title": 'Microsoft Power BI Learning Path', "provider": 'Microsoft Learn', "url": 'https://learn.microsoft.com/en-us/training/powerplatform/power-bi', "hours": 15, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Power BI']},
    {"id": 'tableau-free', "title": 'Tableau Free Training Videos', "provider": 'Tableau', "url": 'https://www.tableau.com/learn/training', "hours": 12, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Tableau']},
    {"id": 'viz-kaggle', "title": 'Kaggle Learn: Data Visualization', "provider": 'Kaggle', "url": 'https://www.kaggle.com/learn/data-visualization', "hours": 4, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Data Visualization']},
    {"id": 'ml-kaggle', "title": 'Kaggle Learn: Intro to Machine Learning', "provider": 'Kaggle', "url": 'https://www.kaggle.com/learn/intro-to-machine-learning', "hours": 3, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Machine Learning', 'Scikit-learn']},
    {"id": 'ml-google', "title": 'Google Machine Learning Crash Course', "provider": 'Google', "url": 'https://developers.google.com/machine-learning/crash-course', "hours": 15, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Machine Learning']},
    {"id": 'ml-ng', "title": 'Machine Learning Specialization', "provider": 'DeepLearning.AI / Coursera', "url": 'https://www.coursera.org/specializations/machine-learning-introduction', "hours": 90, "level": 2, "cost": 'Paid', "region": 'Global', "skills": ['Machine Learning', 'Scikit-learn']},
    {"id": 'sklearn-guide', "title": 'scikit-learn User Guide', "provider": 'scikit-learn', "url": 'https://scikit-learn.org/stable/user_guide.html', "hours": 20, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Scikit-learn']},
    {"id": 'dl-kaggle', "title": 'Kaggle Learn: Intro to Deep Learning', "provider": 'Kaggle', "url": 'https://www.kaggle.com/learn/intro-to-deep-learning', "hours": 4, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Deep Learning']},
    {"id": 'dl-fastai', "title": 'Practical Deep Learning for Coders', "provider": 'fast.ai', "url": 'https://course.fast.ai/', "hours": 60, "level": 3, "cost": 'Free', "region": 'Global', "skills": ['Deep Learning', 'PyTorch']},
    {"id": 'tf-tutorials', "title": 'TensorFlow Tutorials', "provider": 'TensorFlow', "url": 'https://www.tensorflow.org/tutorials', "hours": 25, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['TensorFlow']},
    {"id": 'torch-tutorials', "title": 'PyTorch Tutorials', "provider": 'PyTorch', "url": 'https://pytorch.org/tutorials/', "hours": 30, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['PyTorch']},
    {"id": 'nlp-hf', "title": 'Hugging Face NLP Course', "provider": 'Hugging Face', "url": 'https://huggingface.co/learn/nlp-course', "hours": 30, "level": 3, "cost": 'Free', "region": 'Global', "skills": ['Natural Language Processing']},
    {"id": 'linalg-3b1b', "title": 'Essence of Linear Algebra', "provider": '3Blue1Brown', "url": 'https://www.3blue1brown.com/topics/linear-algebra', "hours": 4, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Linear Algebra']},
    {"id": 'research-coursera', "title": 'How to Read and Write Research Papers', "provider": 'Coursera', "url": 'https://www.coursera.org/search?query=academic%20writing%20research', "hours": 15, "level": 3, "cost": 'Free', "region": 'Global', "skills": ['Research Writing']},
    {"id": 'mlflow-doc', "title": 'MLflow Getting Started', "provider": 'MLflow', "url": 'https://mlflow.org/docs/latest/getting-started/index.html', "hours": 6, "level": 3, "cost": 'Free', "region": 'Global', "skills": ['MLflow']},
    {"id": 'spark-doc', "title": 'Apache Spark Quick Start', "provider": 'Apache Spark', "url": 'https://spark.apache.org/docs/latest/quick-start.html', "hours": 10, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Apache Spark']},
    {"id": 'airflow-doc', "title": 'Apache Airflow Tutorial', "provider": 'Apache Airflow', "url": 'https://airflow.apache.org/docs/apache-airflow/stable/tutorial/index.html', "hours": 8, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Airflow']},
    {"id": 'etl-coursera', "title": 'Data Engineering / ETL Courses', "provider": 'Coursera', "url": 'https://www.coursera.org/search?query=etl%20data%20pipelines', "hours": 30, "level": 2, "cost": 'Paid', "region": 'Global', "skills": ['ETL']},
    {"id": 'model-coursera', "title": 'Data Modeling and Warehousing', "provider": 'Coursera', "url": 'https://www.coursera.org/search?query=data%20modeling%20data%20warehouse', "hours": 20, "level": 2, "cost": 'Paid', "region": 'Global', "skills": ['Data Modeling']},
    {"id": 'linux-journey', "title": 'Linux Journey', "provider": 'linuxjourney.com', "url": 'https://linuxjourney.com/', "hours": 15, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Linux']},
    {"id": 'net-netacad', "title": 'Networking Basics', "provider": 'Cisco Networking Academy', "url": 'https://www.netacad.com/', "hours": 30, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Networking']},
    {"id": 'docker-doc', "title": 'Docker Get Started', "provider": 'Docker', "url": 'https://docs.docker.com/get-started/', "hours": 6, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Docker']},
    {"id": 'k8s-basics', "title": 'Learn Kubernetes Basics', "provider": 'Kubernetes', "url": 'https://kubernetes.io/docs/tutorials/kubernetes-basics/', "hours": 8, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Kubernetes']},
    {"id": 'cicd-gha', "title": 'GitHub Actions Documentation', "provider": 'GitHub', "url": 'https://docs.github.com/en/actions/get-started', "hours": 6, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['CI/CD']},
    {"id": 'terraform-hc', "title": 'HashiCorp Terraform Tutorials', "provider": 'HashiCorp', "url": 'https://developer.hashicorp.com/terraform/tutorials', "hours": 12, "level": 2, "cost": 'Free', "region": 'Global', "skills": ['Terraform']},
    {"id": 'aws-skill', "title": 'AWS Cloud Practitioner Essentials', "provider": 'AWS Skill Builder', "url": 'https://aws.amazon.com/training/digital/', "hours": 8, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['AWS']},
    {"id": 'azure-learn', "title": 'Azure Fundamentals Learning Path', "provider": 'Microsoft Learn', "url": 'https://learn.microsoft.com/en-us/training/', "hours": 10, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Azure']},
    {"id": 'sec-owasp', "title": 'OWASP Top 10', "provider": 'OWASP', "url": 'https://owasp.org/www-project-top-ten/', "hours": 6, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Security']},
    {"id": 'sec-thm', "title": 'TryHackMe Learning Paths', "provider": 'TryHackMe', "url": 'https://tryhackme.com/', "hours": 40, "level": 2, "cost": 'Freemium', "region": 'Global', "skills": ['Security', 'Penetration Testing']},
    {"id": 'pentest-htb', "title": 'Hack The Box Academy', "provider": 'Hack The Box', "url": 'https://academy.hackthebox.com/', "hours": 40, "level": 3, "cost": 'Freemium', "region": 'Global', "skills": ['Penetration Testing']},
    {"id": 'siem-coursera', "title": 'SIEM and Security Operations Courses', "provider": 'Coursera', "url": 'https://www.coursera.org/search?query=siem%20security%20operations', "hours": 20, "level": 3, "cost": 'Paid', "region": 'Global', "skills": ['SIEM']},
    {"id": 'comm-coursera', "title": 'Communication Skills Courses', "provider": 'Coursera', "url": 'https://www.coursera.org/search?query=professional%20communication%20skills', "hours": 12, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Communication', 'Teamwork']},
    {"id": 'lead-coursera', "title": 'Leadership and Management Courses', "provider": 'Coursera', "url": 'https://www.coursera.org/search?query=leadership%20management', "hours": 20, "level": 2, "cost": 'Paid', "region": 'Global', "skills": ['Leadership']},
    {"id": 'pm-google', "title": 'Project Management Foundations', "provider": 'Google / Coursera', "url": 'https://www.coursera.org/search?query=project%20management%20foundations', "hours": 40, "level": 2, "cost": 'Paid', "region": 'Global', "skills": ['Project Management']},
    {"id": 'ur-coursera', "title": 'User Research and Design Thinking', "provider": 'Coursera', "url": 'https://www.coursera.org/search?query=user%20research', "hours": 20, "level": 2, "cost": 'Paid', "region": 'Global', "skills": ['User Research']},
    {"id": 'da-coursera', "title": 'Data Analysis Foundations', "provider": 'Google / Coursera', "url": 'https://www.coursera.org/search?query=data%20analytics%20foundations', "hours": 30, "level": 1, "cost": 'Paid', "region": 'Global', "skills": ['Data Analysis']},
    {"id": 'ps-cs50', "title": 'CS50: Introduction to Computer Science', "provider": 'Harvard CS50', "url": 'https://cs50.harvard.edu/x/', "hours": 80, "level": 1, "cost": 'Free', "region": 'Global', "skills": ['Problem Solving', 'Data Structures and Algorithms']},
    {"id": 'infy-springboard', "title": 'Infosys Springboard (Python / Java / DSA / AI tracks)', "provider": 'Infosys Springboard', "url": 'https://infyspringboard.onwingspan.com/', "hours": 40, "level": 1, "cost": 'Free', "region": 'India', "skills": ['Python', 'Java', 'Data Structures and Algorithms', 'Problem Solving']},
    {"id": 'swayam', "title": 'SWAYAM Online Courses (search by topic)', "provider": 'SWAYAM', "url": 'https://swayam.gov.in/', "hours": 40, "level": 1, "cost": 'Free', "region": 'India', "skills": ['Statistics', 'Data Analysis']},
]

COURSE_BY_ID = {c["id"]: c for c in COURSES}
STAGE_NAMES = {1: "Beginner", 2: "Intermediate", 3: "Advanced"}

# One capstone project per career closes the Advanced stage.
CAPSTONES = {
    "Software Developer": ("Build and deploy a full CRUD application with tests", "https://roadmap.sh/projects"),
    "Backend Developer": ("Build a REST API with auth, tests and Docker", "https://roadmap.sh/projects"),
    "Frontend Developer": ("Build and publish an accessible portfolio site", "https://roadmap.sh/projects"),
    "Full Stack Developer": ("Ship a full stack app with login and a database", "https://roadmap.sh/projects"),
    "Data Analyst": ("Publish a dashboard on a public dataset", "https://www.kaggle.com/datasets"),
    "Data Scientist": ("Complete an end-to-end prediction project", "https://www.kaggle.com/competitions"),
    "AI / ML Engineer": ("Train, track (MLflow) and serve a model", "https://www.kaggle.com/competitions"),
    "AI Researcher": ("Reproduce a recent paper and write up the results", "https://paperswithcode.com/"),
    "Data Engineer": ("Build a scheduled ETL pipeline into a warehouse", "https://roadmap.sh/projects"),
    "DevOps Engineer": ("Automate CI/CD and infrastructure for a sample app", "https://roadmap.sh/projects"),
    "Cloud Engineer": ("Deploy a scalable app on a cloud free tier", "https://roadmap.sh/projects"),
    "Cybersecurity Analyst": ("Document a legal lab or CTF walkthrough", "https://tryhackme.com/"),
    "Product Manager": ("Write a PRD and metrics plan for a real product", "https://www.coursera.org/search?query=product%20management"),
    "QA Automation Engineer": ("Automate a regression suite and run it in CI", "https://roadmap.sh/projects"),
    "Mobile Developer": ("Publish a small app to an app store or APK", "https://developer.android.com/courses"),
}


def _course_key(course, prefer_region, free_only):
    cost_penalty = 0 if course["cost"] in ("Free", "Freemium") else 1
    region_penalty = 0 if course["region"] == prefer_region else 1
    # With a free-only budget cost dominates; otherwise region and shortness do.
    if free_only:
        return (cost_penalty, region_penalty, course["hours"])
    return (region_penalty, cost_penalty, course["hours"])


def build_learning_path(career, required_skills, base_skills, free_only=False, prefer_region="India", max_courses=12):
    """Build an ordered, staged path from the user's *starting* skills.

    ``base_skills`` must NOT include skills gained from completed courses, so the path
    stays stable while a learner progresses. Completed courses remain in the path.
    """
    from .catalog import norm_skill  # local import keeps module import-light

    have = {norm_skill(s) for s in base_skills}
    missing = [s for s in required_skills if norm_skill(s) not in have]
    chosen, covered = [], set()
    for skill in missing:
        if norm_skill(skill) in covered:
            continue
        options = [c for c in COURSES if any(norm_skill(x) == norm_skill(skill) for x in c["skills"])]
        if free_only:
            free = [c for c in options if c["cost"] in ("Free", "Freemium")]
            options = free or options
        if not options:
            continue
        # Prefer the course that also covers other still-missing skills.
        options.sort(key=lambda c: (_course_key(c, prefer_region, free_only)[0:2], -len({norm_skill(x) for x in c["skills"]} & {norm_skill(m) for m in missing} - covered), c["hours"]))
        best = options[0]
        if best["id"] not in {c["id"] for c in chosen}:
            chosen.append(best)
            covered |= {norm_skill(x) for x in best["skills"]}
    chosen = chosen[:max_courses]

    stages = OrderedDict((lvl, []) for lvl in (1, 2, 3))
    for course in chosen:
        stages[course["level"]].append(dict(course))
    title, url = CAPSTONES.get(career, ("Build a portfolio project for this role", "https://roadmap.sh/projects"))
    stages[3].append({"id": "capstone-" + career.lower().replace(" / ", "-").replace(" ", "-"), "title": "Capstone: " + title,
                      "provider": "Self-paced project", "url": url, "hours": 20, "level": 3, "cost": "Free",
                      "region": "Global", "skills": ["Problem Solving"], "capstone": True})
    # Drop empty stages from the display order but keep numbering stable.
    return {lvl: items for lvl, items in stages.items() if items}, missing


def annotate_progress(stages, status_by_course):
    """Attach status (locked / next / in_progress / completed) and compute progress + level."""
    ordered_levels = sorted(stages)
    level_done = 0
    previous_stage_complete = True
    next_marked = False
    total = done = 0
    for lvl in ordered_levels:
        stage_all_done = True
        for course in stages[lvl]:
            total += 1
            status = status_by_course.get(course["id"], "not_started")
            if status == "completed":
                course["status"] = "completed"
                done += 1
            else:
                stage_all_done = False
                if not previous_stage_complete:
                    course["status"] = "locked"
                elif status == "in_progress":
                    course["status"] = "in_progress"
                    next_marked = True
                elif not next_marked:
                    course["status"] = "next"
                    next_marked = True
                else:
                    course["status"] = "available"
        if stage_all_done and previous_stage_complete:
            level_done = lvl
        previous_stage_complete = previous_stage_complete and stage_all_done
    percent = round(done / total * 100) if total else 0
    return {"total": total, "done": done, "percent": percent, "level": level_done}
