"""Sample data for a fresh install (fictional companies and people, tech-career focused)."""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

from . import config
from .engine import get_engine
from .security import password_hash, uid
from .utils import skill_name


def _ago(**kw) -> str:
    return (datetime.now(timezone.utc) - timedelta(**kw)).isoformat(timespec="seconds")


def _profile(role: str, name: str, email: str, **extra) -> dict:
    base = {"name": name, "email": email, "location": "Yaoundé, Cameroon", "headline": "", "about": "", "personal_phone": "",
            "picture": ""}
    if role == "job seeker":
        base.update({"skills": [], "education": [], "experience": [], "languages": [{"name": "French", "level": "Native"},
                     {"name": "English", "level": "Fluent"}], "certifications": [], "links": {"linkedin": "", "github": "", "website": ""},
                     "desired_role": "", "open_to_work": True, "visible_to_recruiters": True, "projects": []})
    elif role == "recruiter":
        base.update({"company": "", "position": "Talent Acquisition", "industry": "Technology", "company_website": "",
                     "company_about": "", "company_size": "11-50"})
    elif role == "mentor":
        base.update({"title": "", "company": "", "focus": [], "bio": "", "years_experience": 5, "availability": "Weekends",
                     "linkedin": ""})
    base.update(extra)
    return base


def _user(name, email, role, *, demo=False, seed=True, **profile) -> dict:
    return {"id": uid(), "name": name, "email": email, "role": role, "password_hash": password_hash(config.DEMO_PASSWORD),
            "verified": True, "status": "active", "demo": demo, "seed": seed, "guest": False,
            "profile": _profile(role, name, email, **profile),
            "preferences": {"language": "English", "theme": "dark", "email_notifications": True, "push_notifications": True,
                            "sms_notifications": False},
            "created_at": _ago(days=random.randint(20, 90)), "last_login_at": None}


COMPANIES = [
    ("Camtech Solutions", "Yaoundé", "Software house building ERP, mobile and web products for Central African businesses."),
    ("Douala Digital Labs", "Douala", "Product studio shipping fintech and e-commerce apps across the CEMAC zone."),
    ("Savanna Data Co.", "Remote", "Remote-first analytics team helping NGOs and banks turn data into decisions."),
    ("Mboa Payments", "Douala", "Mobile-money infrastructure and payment APIs for merchants."),
    ("Nkoa Odoo Partners", "Yaoundé", "Official Odoo integrator delivering ERP rollouts for SMEs."),
    ("BlueCrest Security", "Douala", "Managed security services, SOC monitoring and penetration testing."),
    ("Kribi Cloud Systems", "Remote", "Cloud and DevOps consultancy for growing African startups."),
    ("Foumban Studio", "Yaoundé", "Design and front-end studio crafting delightful digital experiences."),
]
TYPES = ["Full-time", "Full-time", "Internship", "Contract", "Full-time", "Internship"]


def _jobs(recruiters: list[dict]) -> list[dict]:
    rng = random.Random(7)
    career = get_engine().career
    jobs = []
    for i, j in enumerate(career.jobs[:30]):
        company, city, blurb = COMPANIES[i % len(COMPANIES)]
        owner = recruiters[i % len(recruiters)]
        city = {"Yaounde": "Yaoundé"}.get(j["city"], j["city"])
        req = [skill_name(s) for s in j["required"]]
        nice = [skill_name(s) for s in j["nice"]]
        level = "Intern" if j["min_years"] == 0 and j["education"] == "any" and i % 2 == 0 else "Junior" if j["min_years"] <= 1 else "Mid-level" if j["min_years"] <= 3 else "Senior"
        jtype = "Internship" if level == "Intern" else TYPES[i % len(TYPES)]
        base = 80_000 + 60_000 * min(j["min_years"], 4)
        jobs.append({
            "id": f"job-{i + 1}", "title": j["title"], "company": owner["profile"]["company"] if False else company,
            "location": city, "remote": city == "Remote" or i % 5 == 0, "type": jtype, "level": level,
            "salary_min": 0 if jtype == "Internship" and i % 3 else base, "salary_max": base + 90_000 if jtype != "Internship" else base // 2,
            "currency": "XAF", "min_years": j["min_years"], "education": j["education"],
            "skills": req, "nice_skills": nice,
            "summary": f"{company} is hiring a {j['title']} to join its {city if city != 'Remote' else 'distributed'} team.",
            "description": f"{blurb}\n\nAs a {j['title']} you will work with a small, friendly team on real products used by customers every day. "
                           f"You will learn quickly, ship often and get regular feedback from senior colleagues.",
            "responsibilities": [f"Build and maintain features using {', '.join(req[:3])}.", "Collaborate with designers, product owners and teammates in short iterations.",
                                 "Write clear, tested and documented work.", "Share what you learn with the team."],
            "requirements": [f"Working knowledge of {s}." for s in req[:4]] + ([f"{j['min_years']}+ year(s) of relevant experience."] if j["min_years"] else ["No professional experience required — projects and internships count."]),
            "status": "open", "featured": i % 7 == 0, "posted_by": owner["id"], "created_at": _ago(days=rng.randint(0, 30), hours=rng.randint(0, 20)),
            "deadline": (datetime.now(timezone.utc) + timedelta(days=rng.randint(10, 60))).date().isoformat(),
        })
    return jobs


def build_seed() -> dict:
    random.seed(11)
    users: list[dict] = []

    admin = _user("Admin Demo", "admin.demo@career.navigator", "administrator", demo=True, headline="Platform administrator")
    amina = _user("Amina Tchoumi", "amina.demo@career.navigator", "job seeker", demo=True,
                  headline="Computer Science student · Full-stack & mobile developer",
                  about="Final-year Computer Science student who loves building useful products. I enjoy turning ideas into clean, working apps and I'm looking for an internship where I can grow.",
                  location="Yaoundé, Cameroon", personal_phone="+237 600 00 00 00", desired_role="Full-stack developer",
                  skills=["Python", "Flask", "React", "JavaScript", "SQL", "Git", "HTML & CSS", "Flutter"],
                  education=[{"id": uid(), "school": "ICT University", "degree": "Bachelor", "field": "Computer Science", "start": "2023", "end": "2026", "details": "Final-year project: AI-powered career guidance platform."}],
                  experience=[{"id": uid(), "title": "Web Developer Intern", "company": "Camtech Solutions", "location": "Yaoundé", "start": "2025", "end": "2025", "current": False,
                               "description": "Built dashboard pages in React and REST endpoints in Flask.\nFixed 20+ UI bugs and wrote API documentation."}],
                  certifications=["Meta Front-End Developer (Coursera)"],
                  links={"linkedin": "https://linkedin.com/in/amina-demo", "github": "https://github.com/amina-demo", "website": ""},
                  projects=[{"id": uid(), "title": "GlobeTrotter Yaoundé", "description": "Travel guide and itinerary planner for Yaoundé.", "url": "", "skills": ["React", "Flask"], "created_at": _ago(days=40)}])
    recruiter = _user("Paul Essomba", "recruiter.demo@career.navigator", "recruiter", demo=True, headline="Talent Acquisition Lead",
                      company="Camtech Solutions", position="Talent Acquisition Lead", industry="Software & IT services", location="Yaoundé, Cameroon",
                      company_website="https://camtech.example", company_about="Software house building ERP, mobile and web products for Central African businesses.",
                      company_size="51-200")
    mentor = _user("Dr. Mireille Nkomo", "mentor.demo@career.navigator", "mentor", demo=True, headline="Senior Software Architect",
                   title="Senior Software Architect", company="GeoCam Labs", focus=["Backend", "System design", "Early career", "Python"],
                   bio="15 years building distributed systems. I help students turn side projects into portfolios that get interviews.",
                   years_experience=15, availability="Saturdays 10:00–13:00", location="Yaoundé, Cameroon", linkedin="https://linkedin.com/in/mireille-demo")
    users += [admin, amina, recruiter, mentor]

    extra_recruiters = [
        _user("Sandrine Mballa", "sandrine@douala-digital.example", "recruiter", company="Douala Digital Labs", position="HR Manager", location="Douala, Cameroon", industry="Fintech & e-commerce", company_about="Product studio shipping fintech and e-commerce apps across the CEMAC zone."),
        _user("Yannick Fouda", "yannick@savanna-data.example", "recruiter", company="Savanna Data Co.", position="Head of People", location="Remote", industry="Data & analytics", company_about="Remote-first analytics team."),
    ]
    mentors = [
        _user("Jean-Paul Tchana", "jp.tchana@mentors.example", "mentor", headline="Engineering Manager", title="Engineering Manager", company="AfriMobile", focus=["Mobile", "Flutter", "Leadership"], bio="I lead mobile teams and love helping juniors prepare for technical interviews.", years_experience=11, availability="Weekday evenings", location="Douala, Cameroon"),
        _user("Nadine Ebong", "nadine.ebong@mentors.example", "mentor", headline="Cloud & DevOps Engineer", title="Cloud & DevOps Engineer", company="Kribi Cloud Systems", focus=["DevOps", "Cloud", "Linux", "Interview prep"], bio="From sysadmin to cloud engineer — I can map your path step by step.", years_experience=8, availability="Sundays", location="Remote"),
        _user("Patrick Eyenga", "patrick.eyenga@mentors.example", "mentor", headline="Data Science Lead", title="Data Science Lead", company="Savanna Data Co.", focus=["Data", "Machine learning", "Python", "Career change"], bio="I coach aspiring data analysts and ML engineers.", years_experience=9, availability="Fridays 17:00", location="Yaoundé, Cameroon"),
        _user("Grace Fotso", "grace.fotso@mentors.example", "mentor", headline="Product Designer", title="Senior Product Designer", company="Foumban Studio", focus=["UI/UX", "Figma", "Portfolio review"], bio="I review portfolios and help designers tell better stories.", years_experience=7, availability="Saturdays", location="Yaoundé, Cameroon"),
    ]
    seekers = [
        _user("Samuel Ndongo", "samuel.n@example.com", "job seeker", headline="Backend developer", location="Douala, Cameroon", skills=["Python", "Django", "PostgreSQL", "Docker", "Git", "REST APIs"], desired_role="Backend developer",
              education=[{"id": uid(), "school": "University of Douala", "degree": "Bachelor", "field": "Software Engineering", "start": "2020", "end": "2023", "details": ""}],
              experience=[{"id": uid(), "title": "Junior Backend Developer", "company": "Mboa Payments", "location": "Douala", "start": "2023", "end": "2026", "current": False, "description": "Built payment APIs in Django.\nReduced response time by 30%."}]),
        _user("Esther Manga", "esther.m@example.com", "job seeker", headline="Data analyst", location="Yaoundé, Cameroon", skills=["Python", "SQL", "Excel", "Power BI", "Statistics", "NumPy & Pandas"], desired_role="Data analyst",
              education=[{"id": uid(), "school": "University of Yaoundé I", "degree": "Master", "field": "Statistics", "start": "2019", "end": "2021", "details": ""}], experience=[]),
        _user("Brice Onana", "brice.o@example.com", "job seeker", headline="Mobile developer", location="Remote", skills=["Flutter", "Dart", "REST APIs", "Git", "Testing"], desired_role="Mobile developer", education=[], experience=[]),
        _user("Lydie Kamga", "lydie.k@example.com", "job seeker", headline="UI/UX designer", location="Douala, Cameroon", skills=["UI/UX design", "Figma", "HTML & CSS", "Professional communication"], desired_role="UI/UX designer", education=[], experience=[]),
        _user("Kevin Abena", "kevin.a@example.com", "job seeker", headline="DevOps enthusiast", location="Yaoundé, Cameroon", skills=["Linux", "Docker", "Git", "Bash scripting", "CI/CD", "Networking"], desired_role="DevOps engineer", education=[], experience=[]),
    ]
    users += extra_recruiters + mentors + seekers

    recruiters = [recruiter] + extra_recruiters
    jobs = _jobs(recruiters)
    for r, (company, _, _) in zip(recruiters, [COMPANIES[0], COMPANIES[1], COMPANIES[2]]):
        r["profile"]["company"] = company
    # make each job's company match the recruiter that owns it
    owner_company = {r["id"]: r["profile"]["company"] for r in recruiters}
    for j in jobs:
        j["company"] = owner_company[j["posted_by"]]

    # demo mentoring relationship + conversation
    thread_id = uid()
    req_ok = {"id": uid(), "mentor_id": mentor["id"], "mentor_name": mentor["name"], "requester_id": amina["id"], "requester_name": amina["name"],
              "goal": "Prepare for backend interviews", "message": "Hello Dr. Nkomo, I'm a final-year student and would love your advice on building a backend portfolio.",
              "status": "Accepted", "thread_id": thread_id, "created_at": _ago(days=6), "updated_at": _ago(days=5)}
    req_pending = {"id": uid(), "mentor_id": mentors[0]["id"], "mentor_name": mentors[0]["name"], "requester_id": amina["id"], "requester_name": amina["name"],
                   "goal": "Learn Flutter career paths", "message": "Hi! I'm exploring mobile development and would value 30 minutes of your time.", "status": "Pending",
                   "thread_id": None, "created_at": _ago(days=1), "updated_at": _ago(days=1)}
    req_for_samuel = {"id": uid(), "mentor_id": mentor["id"], "mentor_name": mentor["name"], "requester_id": seekers[0]["id"], "requester_name": seekers[0]["name"],
                      "goal": "System design basics", "message": "I'd like to move from junior to mid-level backend. Could you guide me on system design?", "status": "Pending",
                      "thread_id": None, "created_at": _ago(hours=9), "updated_at": _ago(hours=9)}
    threads = [{"id": thread_id, "kind": "mentor", "member_ids": [amina["id"], mentor["id"]], "created_at": _ago(days=5), "last_at": _ago(hours=3), "last_read": {amina["id"]: _ago(hours=3), mentor["id"]: _ago(hours=3)}}]
    messages = [
        {"id": uid(), "thread_id": thread_id, "sender_id": mentor["id"], "text": "Welcome, Amina! Happy to help. What stack are you most comfortable with right now?", "created_at": _ago(days=5)},
        {"id": uid(), "thread_id": thread_id, "sender_id": amina["id"], "text": "Thank you! Python/Flask and React. I'd like to show real backend skills in my portfolio.", "created_at": _ago(days=5, hours=-1)},
        {"id": uid(), "thread_id": thread_id, "sender_id": mentor["id"], "text": "Great base. Add one project with authentication, a database, tests and a short README with architecture notes. Share the repo when ready and I'll review it.", "created_at": _ago(hours=3)},
    ]
    applications = [
        {"id": uid(), "user_id": amina["id"], "job_id": jobs[3]["id"], "job_title": jobs[3]["title"], "company": jobs[3]["company"], "candidate_name": amina["name"],
         "status": "Under review", "cover_note": "I'm a final-year student with Flask and React experience and would love to contribute.", "created_at": _ago(days=3), "updated_at": _ago(days=2),
         "history": [{"status": "Application sent", "at": _ago(days=3)}, {"status": "Under review", "at": _ago(days=2)}]},
        {"id": uid(), "user_id": amina["id"], "job_id": jobs[6]["id"], "job_title": jobs[6]["title"], "company": jobs[6]["company"], "candidate_name": amina["name"],
         "status": "Application sent", "cover_note": "", "created_at": _ago(days=1), "updated_at": _ago(days=1), "history": [{"status": "Application sent", "at": _ago(days=1)}]},
        {"id": uid(), "user_id": seekers[0]["id"], "job_id": jobs[3]["id"], "job_title": jobs[3]["title"], "company": jobs[3]["company"], "candidate_name": seekers[0]["name"],
         "status": "Shortlisted", "cover_note": "Two years of Django APIs in production.", "created_at": _ago(days=4), "updated_at": _ago(days=1),
         "history": [{"status": "Application sent", "at": _ago(days=4)}, {"status": "Shortlisted", "at": _ago(days=1)}]},
    ]
    posts = [
        {"id": uid(), "author_id": mentor["id"], "text": "Tip for students: your first job search is a project. Keep a simple log — role, date, contact, follow-up. Treat it like a sprint board and you'll stay calm and consistent. 🧭", "created_at": _ago(hours=5), "flagged": False},
        {"id": uid(), "author_id": seekers[1]["id"], "text": "Just finished my first Power BI dashboard for a local NGO. Small win, big learning about data cleaning! 📊", "created_at": _ago(hours=20), "flagged": False},
        {"id": uid(), "author_id": recruiter["id"], "text": "We're opening 3 internship slots at Camtech Solutions (web, mobile, QA). Build a small portfolio, add it to your profile and apply through Career Navigator!", "created_at": _ago(days=2), "flagged": False},
        {"id": uid(), "author_id": mentors[1]["id"], "text": "Learning Docker? Start by containerising one of your own side projects. Real context beats tutorials every time.", "created_at": _ago(days=3), "flagged": False},
    ]
    comments = [{"id": uid(), "post_id": posts[0]["id"], "author_id": amina["id"], "text": "Love this — starting my job-search log tonight!", "created_at": _ago(hours=4)}]
    likes = [{"post_id": posts[0]["id"], "user_id": amina["id"]}, {"post_id": posts[1]["id"], "user_id": amina["id"]}, {"post_id": posts[0]["id"], "user_id": seekers[0]["id"]}]
    notifications = [
        {"id": uid(), "user_id": amina["id"], "title": "Application update", "body": f"Your application for {jobs[3]['title']} is now under review.", "kind": "application", "link": "applications", "read": False, "created_at": _ago(days=2)},
        {"id": uid(), "user_id": amina["id"], "title": "New message", "body": "Dr. Mireille Nkomo sent you a message.", "kind": "message", "link": "messages", "read": False, "created_at": _ago(hours=3)},
        {"id": uid(), "user_id": mentor["id"], "title": "Mentorship request", "body": "Samuel Ndongo requested your mentorship.", "kind": "mentorship", "link": "requests", "read": False, "created_at": _ago(hours=9)},
        {"id": uid(), "user_id": recruiter["id"], "title": "New application", "body": f"Amina Tchoumi applied for {jobs[3]['title']}.", "kind": "application", "link": "applicants", "read": False, "created_at": _ago(days=3)},
    ]
    return {
        "users": users, "sessions": [], "jobs": jobs, "applications": applications, "saved_jobs": [{"user_id": amina["id"], "job_id": jobs[0]["id"], "saved_at": _ago(days=2)}],
        "mentor_requests": [req_ok, req_pending, req_for_samuel], "threads": threads, "messages": messages, "notifications": notifications,
        "posts": posts, "comments": comments, "likes": likes, "resumes": [], "feedback": [], "audit_log": [], "ai_history": [], "announcements": [], "placements": _placements(), "settings": {}, "quiz_attempts": [], "calls": [], "uploads": [],
    }


def _placements() -> list[dict]:
    rows = [("Junior Web Developer", "Camtech Solutions — Web team", "Yaoundé", "2026-09-01", 2, 150000), ("Data Analyst Intern", "Savanna Data Co. — Analytics", "Remote", "2026-10-15", 1, 60000),
            ("Mobile Developer", "Douala Digital Labs — Apps", "Douala", "2026-08-01", 3, 220000), ("QA Intern", "Camtech Solutions — Quality", "Yaoundé", "2026-11-03", 2, 30000)]
    return [{"id": uid(), "jobTitle": a, "team": b, "place": c, "startDate": d, "people": e, "monthlyPay": f, "consent": True, "consentName": "Sample record",
             "consentDate": d, "demo": True, "owner_id": None, "created_at": _ago(days=20)} for a, b, c, d, e, f in rows]
