"""Career catalogue, skill normalisation and extended skill detection."""
import re

# model_labels = job titles of the Milestone 1 TF-IDF + Logistic Regression model
# that are folded into each catalogue career when its probabilities are aggregated.
CAREER_CATALOG = {
    "Software Developer": {
        "skills": ["Python", "Java", "C++", "JavaScript", "SQL", "Git", "Data Structures and Algorithms", "Problem Solving", "Testing"],
        "model_labels": ["Software Developer", "Software Engineer", "Senior Software Engineer"],
        "summary": "Designs, builds and maintains software applications.",
    },
    "Backend Developer": {
        "skills": ["Python", "SQL", "REST API", "Flask", "Django", "Git", "Docker", "Data Structures and Algorithms", "Testing"],
        "model_labels": ["Backend Developer"],
        "summary": "Builds server-side logic, databases and APIs.",
    },
    "Frontend Developer": {
        "skills": ["HTML", "CSS", "JavaScript", "React", "TypeScript", "Responsive Design", "Git", "Communication"],
        "model_labels": ["Frontend Developer", "Web Developer"],
        "summary": "Builds the user-facing parts of web applications.",
    },
    "Full Stack Developer": {
        "skills": ["HTML", "CSS", "JavaScript", "React", "Node.js", "SQL", "REST API", "Git", "Docker"],
        "model_labels": ["Full Stack Developer"],
        "summary": "Works across frontend, backend and databases.",
    },
    "Data Analyst": {
        "skills": ["Python", "SQL", "Excel", "Power BI", "Tableau", "Pandas", "Statistics", "Data Visualization", "Communication"],
        "model_labels": ["Data Analyst", "BI Analyst"],
        "summary": "Turns raw data into insights, dashboards and decisions.",
    },
    "Data Scientist": {
        "skills": ["Python", "SQL", "Pandas", "NumPy", "Statistics", "Machine Learning", "Data Visualization", "Scikit-learn", "Problem Solving"],
        "model_labels": ["Data Scientist"],
        "summary": "Builds statistical and machine-learning models on data.",
    },
    "AI / ML Engineer": {
        "skills": ["Python", "Machine Learning", "Deep Learning", "TensorFlow", "PyTorch", "NumPy", "Scikit-learn", "SQL", "Git", "Docker", "MLflow"],
        "model_labels": ["Machine Learning Engineer", "Deep Learning Engineer", "NLP Engineer", "MLOps Engineer"],
        "summary": "Trains, ships and monitors machine-learning systems.",
    },
    "AI Researcher": {
        "skills": ["Python", "Machine Learning", "Deep Learning", "PyTorch", "Linear Algebra", "Statistics", "Natural Language Processing", "Research Writing"],
        "model_labels": ["AI Researcher"],
        "summary": "Explores new model architectures and learning methods.",
    },
    "Data Engineer": {
        "skills": ["Python", "SQL", "Apache Spark", "ETL", "Airflow", "AWS", "Docker", "Git", "Data Modeling"],
        "model_labels": ["Data Engineer", "Big Data Engineer"],
        "summary": "Builds the pipelines and platforms that move and store data.",
    },
    "DevOps Engineer": {
        "skills": ["Linux", "Git", "Docker", "Kubernetes", "CI/CD", "AWS", "Terraform", "Python", "Networking"],
        "model_labels": ["DevOps Engineer", "Site Reliability Engineer (SRE)", "Platform Engineer"],
        "summary": "Automates build, deployment and infrastructure.",
    },
    "Cloud Engineer": {
        "skills": ["AWS", "Azure", "Linux", "Networking", "Docker", "Kubernetes", "Terraform", "Python", "Security"],
        "model_labels": ["Cloud Engineer"],
        "summary": "Designs and operates cloud infrastructure.",
    },
    "Cybersecurity Analyst": {
        "skills": ["Networking", "Linux", "Security", "Python", "Penetration Testing", "SIEM", "Communication"],
        "model_labels": ["Cybersecurity Analyst", "Security Engineer"],
        "summary": "Detects, investigates and prevents security threats.",
    },
    "Product Manager": {
        "skills": ["Communication", "Leadership", "Problem Solving", "Data Analysis", "SQL", "Teamwork", "Project Management", "User Research"],
        "model_labels": ["Product Manager"],
        "summary": "Defines what to build and why, guiding product strategy.",
    },
    "QA Automation Engineer": {
        "skills": ["Python", "Java", "Selenium", "Testing", "Git", "CI/CD", "SQL", "REST API", "Problem Solving"],
        "model_labels": ["QA Automation Engineer", "QA Engineer", "SDET (Software Development Engineer in Test)", "Software Test Engineer"],
        "summary": "Automates tests to keep software reliable.",
    },
    "Mobile Developer": {
        "skills": ["Java", "Kotlin", "Flutter", "Android", "REST API", "Git", "Problem Solving"],
        "model_labels": ["Mobile Developer"],
        "summary": "Builds Android and cross-platform mobile apps.",
    },
}

CAREERS = list(CAREER_CATALOG)

# Short skill spellings -> canonical names (all keys lower-case).
SKILL_ALIASES = {
    "js": "javascript", "ts": "typescript", "ml": "machine learning", "dl": "deep learning",
    "sklearn": "scikit-learn", "scikit learn": "scikit-learn", "dsa": "data structures and algorithms",
    "data structures": "data structures and algorithms", "k8s": "kubernetes", "powerbi": "power bi",
    "nodejs": "node.js", "node": "node.js", "reactjs": "react", "react.js": "react",
    "rest": "rest api", "restful api": "rest api", "restful apis": "rest api", "rest apis": "rest api",
    "ci cd": "ci/cd", "cicd": "ci/cd", "nlp": "natural language processing", "ai": "artificial intelligence",
    "amazon web services": "aws", "microsoft azure": "azure", "problem-solving": "problem solving",
    "pen testing": "penetration testing", "pentesting": "penetration testing", "spark": "apache spark",
    "pyspark": "apache spark", "cpp": "c++", "py": "python", "html5": "html", "css3": "css",
    "ms excel": "excel", "microsoft excel": "excel", "data analytics": "data analysis",
    "team work": "teamwork", "cyber security": "security", "cybersecurity": "security",
    "oop": "object-oriented programming", "tf": "tensorflow",
}


def norm_skill(value):
    """Lower-case, trim and map aliases so 'JS' and 'JavaScript' compare equal."""
    key = re.sub(r"\s+", " ", str(value or "").strip().casefold())
    return SKILL_ALIASES.get(key, key)


def normalise_skill_set(skills):
    return {norm_skill(s) for s in skills if str(s or "").strip()}


# Skills that Milestone 1's detector does not know about. Used only to read the
# stored resume text in Milestone 2; Milestone 1's own detector is untouched.
EXTRA_SKILL_PATTERNS = {
    "Docker": r"\bdocker\b", "Kubernetes": r"\bkubernetes\b|\bk8s\b", "AWS": r"\baws\b|\bamazon web services\b",
    "Azure": r"\bazure\b", "Terraform": r"\bterraform\b", "CI/CD": r"\bci/cd\b|\bcontinuous integration\b|\bgithub actions\b|\bjenkins\b",
    "TypeScript": r"\btypescript\b", "Node.js": r"\bnode\.?js\b", "Kotlin": r"\bkotlin\b", "Flutter": r"\bflutter\b",
    "Android": r"\bandroid\b", "Selenium": r"\bselenium\b", "Testing": r"\bunit testing\b|\bpytest\b|\bsoftware testing\b|\btest automation\b",
    "Apache Spark": r"\bapache spark\b|\bpyspark\b|\bspark\b", "ETL": r"\betl\b", "Airflow": r"\bairflow\b",
    "Data Modeling": r"\bdata model(?:l)?ing\b", "MLflow": r"\bmlflow\b", "Linear Algebra": r"\blinear algebra\b",
    "Natural Language Processing": r"\bnatural language processing\b|\bNLP\b", "Penetration Testing": r"\bpenetration testing\b|\bpen[- ]?testing\b",
    "SIEM": r"\bsiem\b|\bsplunk\b", "User Research": r"\buser research\b", "Responsive Design": r"\bresponsive design\b",
    "Research Writing": r"\bresearch papers?\b|\bpublications?\b", "FastAPI": r"\bfastapi\b",
}


def extra_skills_from_text(text):
    return [name for name, pat in EXTRA_SKILL_PATTERNS.items() if re.search(pat, text or "", re.IGNORECASE)]
