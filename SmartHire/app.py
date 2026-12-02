import os
import re
from datetime import datetime
from functools import wraps
from pathlib import Path

import fitz
from bson import ObjectId
from bson.errors import InvalidId
from docx import Document
from dotenv import load_dotenv
from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, abort
)
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# ---------------- CONFIGURATION ----------------

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY", "dev-change-this-secret"
)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)

ALLOWED_EXTENSIONS = {"pdf", "docx"}

# ---------------- DATABASE ----------------

client = MongoClient(
    os.getenv("MONGO_URI", "mongodb://localhost:27017/"),
    serverSelectionTimeoutMS=3000
)

db = client[os.getenv("MONGO_DB", "SmartHireDB")]

users = db.users
resumes = db.resumes
jobs = db.jobs
applications = db.applications
ats_results = db.ats_results
courses = db.courses
enrollments = db.enrollments

# ---------------- SKILL BANK ----------------

SKILL_BANK = [
    "python", "java", "c++", "c", "javascript", "html", "css",
    "react", "node.js", "flask", "django", "sql", "mysql",
    "mongodb", "machine learning", "deep learning",
    "data analysis", "excel", "power bi", "tableau",
    "aws", "azure", "docker", "git", "communication",
    "teamwork", "problem solving", "leadership", "testing",
    "rest api", "pandas", "numpy", "tensorflow",
    "scikit-learn", "linux", "cybersecurity"
]

# ---------------- COURSE CATALOG ----------------

COURSE_CATALOG = [
    {
        "title": "Python Programming Fundamentals",
        "category": "Programming",
        "skills": ["python"],
        "level": "Beginner",
        "duration": "4 weeks",
        "description": "Build programming foundations and solve practical coding problems.",
        "url": "https://www.coursera.org/learn/python"
    },
    {
        "title": "SQL and Database Essentials",
        "category": "Data",
        "skills": ["sql", "mysql", "mongodb"],
        "level": "Beginner",
        "duration": "3 weeks",
        "description": "Learn queries, joins, database design and data handling.",
        "url": "https://www.khanacademy.org/computing"
    },
    {
        "title": "Data Analytics Career Track",
        "category": "Analytics",
        "skills": ["data analysis", "excel", "power bi", "tableau", "pandas"],
        "level": "Beginner",
        "duration": "8 weeks",
        "description": "Practice analysis, dashboards and communicating insights.",
        "url": "https://www.coursera.org/browse/data-science"
    },
    {
        "title": "Machine Learning Foundations",
        "category": "AI",
        "skills": ["machine learning", "python", "scikit-learn"],
        "level": "Intermediate",
        "duration": "6 weeks",
        "description": "Understand supervised learning, model evaluation and workflows.",
        "url": "https://www.coursera.org/learn/machine-learning"
    },
    {
        "title": "Full Stack Web Development",
        "category": "Development",
        "skills": ["html", "css", "javascript", "react", "node.js"],
        "level": "Beginner",
        "duration": "10 weeks",
        "description": "Create responsive web applications from frontend to backend.",
        "url": "https://developer.mozilla.org/"
    },
    {
        "title": "Cloud and DevOps Basics",
        "category": "Cloud",
        "skills": ["aws", "docker", "git", "linux"],
        "level": "Beginner",
        "duration": "5 weeks",
        "description": "Learn cloud fundamentals, containers and deployment workflows.",
        "url": "https://aws.amazon.com/training/"
    },
    {
        "title": "Professional Communication",
        "category": "Placement",
        "skills": ["communication", "teamwork", "leadership"],
        "level": "Beginner",
        "duration": "2 weeks",
        "description": "Improve interview communication, teamwork and workplace readiness.",
        "url": "https://www.coursera.org/browse/personal-development"
    }
]


# ---------------- HELPER FUNCTIONS ----------------

def seed_courses():
    for course in COURSE_CATALOG:
        courses.update_one(
            {"title": course["title"]},
            {"$setOnInsert": course},
            upsert=True
        )


def current_user():
    if "user_id" not in session:
        return None

    try:
        return users.find_one({
            "_id": ObjectId(session["user_id"])
        })
    except (InvalidId, TypeError):
        return None


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))

        return fn(*args, **kwargs)

    return wrapper


def role_required(role):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):

            user = current_user()

            if not user:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("login"))

            if user.get("role") != role:
                abort(403)

            return fn(*args, **kwargs)

        return wrapper

    return decorator


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def extract_text(path):
    ext = path.suffix.lower()

    if ext == ".pdf":
        with fitz.open(path) as pdf:
            return "\n".join(page.get_text() for page in pdf)

    elif ext == ".docx":
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)

    return ""


def find_skills(text):
    lowered = text.lower()
    found = []

    for skill in SKILL_BANK:
        pattern = (
            r"(?<![a-z0-9+#])"
            + re.escape(skill.strip())
            + r"(?![a-z0-9+#])"
        )

        if re.search(pattern, lowered):
            found.append(skill.strip())

    return sorted(set(found))


# ---------------- ATS RESUME SCORING ----------------

def score_resume(text, job, experience_type):

    found = find_skills(text)

    required = [
        s.strip().lower()
        for s in job.get("skills", [])
    ]

    matched = sorted(set(found).intersection(required))
    missing = sorted(set(required) - set(found))

    skill_score = (
        len(matched) / max(len(set(required)), 1)
    ) * 100 if required else 0

    word_count = len(text.split())

    sections = [
        "education",
        "experience",
        "skills",
        "projects"
    ]

    section_count = sum(
        1 for s in sections if s in text.lower()
    )

    structure_score = min(
        100,
        section_count / len(sections) * 100
    )

    if experience_type == "experienced":

        experience_present = (
            bool(re.search(r"\b(20\d{2}|19\d{2})\b", text))
            and any(
                x in text.lower()
                for x in ["experience", "worked", "employment"]
            )
        )

        exp_score = 100 if experience_present else 35

        weights = {
            "skills": 0.55,
            "experience": 0.25,
            "structure": 0.20
        }

    else:

        project_present = (
            "project" in text.lower()
            or "internship" in text.lower()
        )

        exp_score = 100 if project_present else 60

        weights = {
            "skills": 0.60,
            "experience": 0.15,
            "structure": 0.25
        }

    total = round(
        skill_score * weights["skills"]
        + exp_score * weights["experience"]
        + structure_score * weights["structure"]
    )

    return {
        "score": min(100, total),
        "skill_score": round(skill_score),
        "experience_score": exp_score,
        "structure_score": round(structure_score),
        "matched_skills": matched,
        "missing_skills": missing,
        "detected_skills": found,
        "word_count": word_count
    }


def recommended_courses(missing):

    all_courses = list(
        courses.find({}, {"_id": 0})
    )

    ranked = []

    for course in all_courses:

        overlap = (
            set(s.lower() for s in course.get("skills", []))
            & set(missing)
        )

        if overlap:
            ranked.append((len(overlap), course))

    ranked.sort(key=lambda x: x[0], reverse=True)

    return [c for _, c in ranked[:5]]


# ---------------- TEMPLATE USER ----------------

@app.context_processor
def inject_user():
    return {"logged_user": current_user()}


# ---------------- HOME ----------------

@app.route("/")
def home():
    return render_template("index.html")


# ---------------- HEALTH CHECK ----------------

@app.route("/health")
def health():

    try:
        client.admin.command("ping")

        return {
            "status": "ok",
            "database": db.name
        }

    except PyMongoError as e:

        return {
            "status": "database_error",
            "message": str(e)
        }, 503


# ---------------- REGISTER ----------------

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "candidate")

        if (
            not name
            or not email
            or len(password) < 8
            or role not in ("candidate", "recruiter")
        ):

            flash(
                "Enter all details. Password must contain at least 8 characters.",
                "error"
            )

        elif users.find_one({"email": email}):

            flash(
                "An account with this email already exists.",
                "error"
            )

        else:

            users.insert_one({
                "name": name,
                "email": email,
                "password": generate_password_hash(password),
                "role": role,
                "created_at": datetime.utcnow()
            })

            flash("Account created. Please log in.", "success")

            return redirect(url_for("login"))

    return render_template("auth.html", mode="register")


# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get("password", "")

        user = users.find_one({"email": email})

        if user and check_password_hash(
            user.get("password", ""), password
        ):

            session.clear()
            session["user_id"] = str(user["_id"])

            if user.get("role") == "candidate":

                return redirect(
                    url_for("candidate_dashboard")
                )

            elif user.get("role") == "recruiter":

                return redirect(
                    url_for("recruiter_dashboard")
                )

            else:
                flash("Invalid user role.", "error")

        else:

            flash("Invalid email or password.", "error")

    return render_template("auth.html", mode="login")


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():

    session.clear()

    flash("You have been logged out.", "success")

    return redirect(url_for("home"))


# ---------------- CANDIDATE DASHBOARD ----------------

@app.route("/dashboard")
@role_required("candidate")
def candidate_dashboard():

    user = current_user()

    latest = resumes.find_one(
        {"user_id": str(user["_id"])},
        sort=[("uploaded_at", -1)]
    )

    latest_score = ats_results.find_one(
        {"user_id": str(user["_id"])},
        sort=[("created_at", -1)]
    )

    my_enrollments = list(
        enrollments.find(
            {"user_id": str(user["_id"])}
        ).sort("created_at", -1)
    )

    return render_template(
        "candidate_dashboard.html",
        user=user,
        latest=latest,
        result=latest_score,
        my_enrollments=my_enrollments,
        courses=list(courses.find({}, {"_id": 0}))
    )


# ---------------- UPLOAD RESUME ----------------

@app.route("/upload", methods=["GET", "POST"])
@role_required("candidate")
def upload_resume():

    user = current_user()

    if request.method == "POST":

        file = request.files.get("resume")

        job_title = request.form.get(
            "job_title",
            "General Software Role"
        ).strip()

        skills = [
            s.strip().lower()
            for s in request.form.get(
                "required_skills",
                "python,sql,communication"
            ).split(",")
            if s.strip()
        ]

        exp_type = request.form.get(
            "experience_type", "fresher"
        )

        if not file or not file.filename:

            flash("Choose a resume file first.", "error")

        elif not allowed_file(file.filename):

            flash(
                "Only PDF and DOCX files are supported.",
                "error"
            )

        elif exp_type not in ("fresher", "experienced"):

            flash("Invalid experience type.", "error")

        else:

            safe_name = secure_filename(file.filename)

            unique_name = (
                f"{user['_id']}_"
                f"{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}_"
                f"{safe_name}"
            )

            path = UPLOAD_DIR / unique_name

            file.save(path)

            try:

                text = extract_text(path)

                if not text.strip():
                    raise ValueError(
                        "No readable text found. Please upload a text-based PDF or DOCX."
                    )

                analysis = score_resume(
                    text,
                    {
                        "title": job_title,
                        "skills": skills
                    },
                    exp_type
                )

                resume_doc = {
                    "user_id": str(user["_id"]),
                    "filename": safe_name,
                    "stored_filename": unique_name,
                    "job_title": job_title,
                    "experience_type": exp_type,
                    "uploaded_at": datetime.utcnow()
                }

                resume_id = resumes.insert_one(
                    resume_doc
                ).inserted_id

                result = {
                    **analysis,
                    "user_id": str(user["_id"]),
                    "resume_id": str(resume_id),
                    "job_title": job_title,
                    "experience_type": exp_type,
                    "created_at": datetime.utcnow()
                }

                result_id = ats_results.insert_one(
                    result
                ).inserted_id

                return redirect(
                    url_for(
                        "analysis_result",
                        result_id=str(result_id)
                    )
                )

            except Exception as e:

                path.unlink(missing_ok=True)

                flash(
                    f"Could not analyse resume: {e}",
                    "error"
                )

    return render_template("upload.html")


# ---------------- ATS ANALYSIS RESULT ----------------

@app.route("/analysis/<result_id>")
@role_required("candidate")
def analysis_result(result_id):

    try:

        result = ats_results.find_one({
            "_id": ObjectId(result_id),
            "user_id": str(current_user()["_id"])
        })

    except (InvalidId, TypeError):

        result = None

    if not result:
        abort(404)

    return render_template(
        "analysis.html",
        result=result,
        suggestions=recommended_courses(
            result.get("missing_skills", [])
        )
    )


# ---------------- COURSES ----------------

@app.route("/courses")
@login_required
def course_list():

    return render_template(
        "courses.html",
        courses=list(courses.find({}, {"_id": 0}))
    )


# ---------------- ENROLL COURSE ----------------

@app.route("/enroll/<path:course_title>", methods=["POST"])
@role_required("candidate")
def enroll(course_title):

    user = current_user()

    course = courses.find_one({
        "title": course_title
    })

    if not course:
        abort(404)

    enrollments.update_one(
        {
            "user_id": str(user["_id"]),
            "course_title": course_title
        },
        {
            "$setOnInsert": {
                "user_id": str(user["_id"]),
                "course_title": course_title,
                "status": "Enrolled",
                "created_at": datetime.utcnow()
            }
        },
        upsert=True
    )

    flash(
        f"You are enrolled in {course_title}.",
        "success"
    )

    return redirect(url_for("course_list"))


# ---------------- AVAILABLE JOBS ----------------

@app.route("/available-jobs")
@role_required("candidate")
def available_jobs():

    all_jobs = list(
        jobs.find().sort("created_at", -1)
    )

    return render_template(
        "available_jobs.html",
        jobs=all_jobs
    )


# ---------------- APPLY FOR JOB ----------------

@app.route("/apply/<job_id>", methods=["POST"])
@role_required("candidate")
def apply_job(job_id):

    try:

        job = jobs.find_one({
            "_id": ObjectId(job_id)
        })

    except (InvalidId, TypeError):

        abort(404)

    if not job:
        abort(404)

    user = current_user()
    user_id = str(user["_id"])

    existing = applications.find_one({
        "job_id": job_id,
        "user_id": user_id
    })

    if existing:

        flash(
            "You have already applied!",
            "warning"
        )

    else:

        applications.insert_one({
            "job_id": job_id,
            "job_title": job["title"],
            "company": job["company"],
            "user_id": user_id,
            "candidate_name": user["name"],
            "status": "Applied",
            "applied_at": datetime.utcnow()
        })

        flash(
            "Application submitted successfully!",
            "success"
        )

    return redirect(url_for("available_jobs"))


# ---------------- RECRUITER DASHBOARD ----------------

@app.route("/recruiter")
@role_required("recruiter")
def recruiter_dashboard():

    all_results = list(
        ats_results.find().sort("score", -1).limit(100)
    )

    candidate_ids = []

    for result in all_results:

        try:

            if result.get("user_id"):
                candidate_ids.append(
                    ObjectId(result["user_id"])
                )

        except (InvalidId, TypeError):
            pass

    candidate_list = list(
        users.find(
            {"_id": {"$in": candidate_ids}},
            {"name": 1, "email": 1}
        )
    )

    candidate_map = {
        str(candidate["_id"]): candidate
        for candidate in candidate_list
    }

    for result in all_results:

        result["candidate"] = candidate_map.get(
            result.get("user_id")
        )

    candidate_count = users.count_documents({
        "role": "candidate"
    })

    job_count = jobs.count_documents({})

    return render_template(
        "recruiter_dashboard.html",
        results=all_results,
        candidate_count=candidate_count,
        job_count=job_count
    )


# ---------------- MANAGE JOBS ----------------

@app.route("/jobs", methods=["GET", "POST"])
@role_required("recruiter")
def manage_jobs():

    if request.method == "POST":

        title = request.form.get(
            "title", ""
        ).strip()

        company = request.form.get(
            "company", ""
        ).strip()

        skills = [
            s.strip().lower()
            for s in request.form.get(
                "skills", ""
            ).split(",")
            if s.strip()
        ]

        if title and company and skills:

            jobs.insert_one({
                "title": title,
                "company": company,
                "skills": skills,
                "created_at": datetime.utcnow(),
                "recruiter_id": session["user_id"]
            })

            flash(
                "Job opening created.",
                "success"
            )

            return redirect(url_for("manage_jobs"))

        flash(
            "Please provide job title, company and required skills.",
            "error"
        )

    return render_template(
        "jobs.html",
        jobs=list(
            jobs.find().sort("created_at", -1)
        )
    )


# ---------------- VIEW APPLICANTS ----------------

@app.route("/jobs/<job_id>/applicants")
@role_required("recruiter")
def view_applicants(job_id):

    try:

        job = jobs.find_one({
            "_id": ObjectId(job_id)
        })

    except (InvalidId, TypeError):

        job = None

    if not job:
        abort(404)

    applicants = list(
        ats_results.find({
            "$or": [
                {"job_id": job_id},
                {
                    "job_title": {
                        "$regex": "^" + re.escape(job["title"]) + "$",
                        "$options": "i"
                    }
                }
            ]
        }).sort("score", -1)
    )

    for app_res in applicants:

        try:

            app_res["candidate"] = users.find_one(
                {
                    "_id": ObjectId(app_res["user_id"])
                },
                {
                    "name": 1,
                    "email": 1
                }
            )

        except (InvalidId, TypeError, KeyError):

            app_res["candidate"] = None

    return render_template(
        "applicants.html",
        job=job,
        applicants=applicants
    )


# ---------------- FIX FOR MANAGE_APPLICATIONS ERROR ----------------

# This creates the missing endpoint used by your HTML templates.
# Both endpoint names now open the same applicants page.

app.add_url_rule(
    "/jobs/<job_id>/applicants",
    endpoint="manage_applications",
    view_func=view_applicants
)


# ---------------- ERROR HANDLERS ----------------

@app.errorhandler(403)
def forbidden(_):

    return render_template(
        "error.html",
        code=403,
        message="You do not have permission to view this page."
    ), 403


@app.errorhandler(404)
def not_found(_):

    return render_template(
        "error.html",
        code=404,
        message="The page or record could not be found."
    ), 404


# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":

    try:

        seed_courses()

        client.admin.command("ping")

        print(
            f"Connected to MongoDB database: {db.name}"
        )

    except PyMongoError as e:

        print("MongoDB connection failed:", e)

    app.run(debug=True)