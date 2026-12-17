from __future__ import annotations

import csv
import base64
import hmac
import io
import json
import os
import sys
import re
import secrets
import smtplib
from datetime import datetime, timezone, timedelta
from datetime import date
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from pydantic import BaseModel, Field
from backend.auth import digest_token, email_configured, password_hash, password_matches, send_email

ROOT = Path(__file__).resolve().parents[1]
AI_FEATURES = ROOT / "backend" / "ai_features"
if str(AI_FEATURES) not in sys.path: sys.path.insert(0, str(AI_FEATURES))
load_dotenv(ROOT / ".env")
DATA = ROOT / "database" / "store.json"
WAGE_FLOOR = 36_270
APP_ENV = os.getenv("APP_ENV", "development").lower()
COOKIE_NAME = "career_navigator_session"
INTERNAL_TOKEN = os.getenv("INTERNAL_TOKEN") or secrets.token_urlsafe(32)
os.environ.setdefault("INTERNAL_TOKEN", INTERNAL_TOKEN)
os.environ.setdefault("AUTOSTART", "0")
os.environ.setdefault("MODEL_DIR", str(ROOT / "database" / "models"))
os.environ.setdefault("TRIPS_DB", str(ROOT / "database" / "trips.json"))
os.environ.setdefault("TRIP_URL", "http://127.0.0.1:8000/api/trip")
os.environ.setdefault("CAREER_URL", "http://127.0.0.1:8000/api/career-engine")
os.environ.setdefault("HEALTH_URL", "http://127.0.0.1:8000/api/health-guidance")
os.environ.setdefault("QUEUE_URL", "http://127.0.0.1:8000/api/queue")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() in ("1", "true", "yes", "on")
SESSION_DAYS = 14
ROLES = ("job seeker", "recruiter", "mentor", "administrator")
DEPARTMENTS = ("Design", "Human resources (RH)", "Finance (DAF)", "Management", "Development", "Agriculture", "Energy", "Technology", "Other")

SEED: dict[str, Any] = {
    "jobs": [
        {"id":"job-1","title":"Junior GIS & Farm Data Agent","company":"GreenFields Cooperative","team":"Team 3 · The farm register","location":"Bafoussam, West Region","type":"Full-time","salary":145000,"posted":"2 days ago","skills":["GIS","Data collection","Excel"],"description":"Visit partner farms, verify field records and help keep the cooperative's farm register accurate.","featured":True},
        {"id":"job-2","title":"Drone Image Reader","company":"EarthWatch Cameroon","team":"Team 1 · Gold from the sky","location":"Bertoua, East Region","type":"Field contract","salary":180000,"posted":"4 days ago","skills":["Remote sensing","QGIS","Image analysis"],"description":"Review drone and satellite images to map land change and support restoration crews.","featured":False},
        {"id":"job-3","title":"Buying Point Record Agent","company":"Mboa Trace Cooperative","team":"Team 2 · The trusted record","location":"Batouri, East Region","type":"Full-time","salary":110000,"posted":"1 week ago","skills":["Record keeping","Digital literacy","French"],"description":"Record gold and cocoa lots and help producers understand prices at each step.","featured":False},
        {"id":"job-4","title":"Water Quality Field Assistant","company":"RiverWatch Initiative","team":"Team 1 · Gold from the sky","location":"Bertoua, East Region","type":"Part-time","salary":85000,"posted":"1 week ago","skills":["Water sampling","Data collection","Safety"],"description":"Collect simple water readings above and below a pilot site and document results.","featured":False},
        {"id":"job-5","title":"Junior Energy & Operations Analyst","company":"CocoaWorks Cameroon","team":"Team 4 · Jobs & energy","location":"Yaoundé, Centre Region","type":"Full-time","salary":220000,"posted":"2 weeks ago","skills":["Excel","Energy systems","Reporting"],"description":"Help cooperatives compare energy use and cost per bag during cocoa drying.","featured":True},
    ],
    "candidates": [
        {"id":"cand-1","name":"Amina T.","role":"Junior GIS & Farm Data Agent","location":"Bafoussam","years":2,"education":"BSc Geography","skills":["GIS","QGIS","Data collection","Excel","Reporting"],"languages":["French","English"],"avatar":"AT"},
        {"id":"cand-2","name":"Samuel N.","role":"Junior GIS & Farm Data Agent","location":"Yaoundé","years":1,"education":"BSc Agriculture","skills":["Data collection","Excel","GPS","Field surveys"],"languages":["French","English"],"avatar":"SN"},
        {"id":"cand-3","name":"Esther M.","role":"Drone Image Reader","location":"Bertoua","years":3,"education":"MSc Remote Sensing","skills":["Remote sensing","QGIS","Image analysis","Python"],"languages":["French","English"],"avatar":"EM"},
    ],
    "placements": [
        {"id":"pl-demo-1","jobTitle":"Field Data Assistant","team":"Team 3 · The farm register","place":"Bafoussam pilot site","startDate":"2026-12-01","people":2,"monthlyPay":85000,"consent":True,"consentName":"Demo participant · fictional","consentDate":"2026-11-28","demo":True},
        {"id":"pl-demo-2","jobTitle":"Buying Point Record Agent","team":"Team 2 · The trusted record","place":"Batouri pilot site","startDate":"2026-12-08","people":1,"monthlyPay":110000,"consent":True,"consentName":"Demo participant · fictional","consentDate":"2026-12-02","demo":True},
        {"id":"pl-demo-3","jobTitle":"Drone Image Reader","team":"Team 1 · Gold from the sky","place":"Bertoua pilot site","startDate":"2026-12-10","people":1,"monthlyPay":180000,"consent":True,"consentName":"Demo participant · fictional","consentDate":"2026-12-04","demo":True},
    ],
    "applications": [],
    "saved_jobs": [],
    "users": [],
    "auth_sessions": [],
    "notifications": [],
    "resumes": [],
    "feedback": [],
    "mentor_requests": [],
    "threads": [{"id":"mentor-1","member_ids":[],"members":["Amina T.","Dr. Mireille Nkomo"],"kind":"mentor"}],
    "messages": [{"id":"msg-demo-1","thread":"mentor-1","sender":"Dr. Mireille Nkomo","text":"Welcome, Amina! What kind of GIS work are you most excited to explore?","time":"Today · 09:40","mine":False}],
    "comments": [],
    "audit_log": [],
    "profile": {"name":"Amina T.","email":"amina.demo@example.com","location":"Bafoussam, Cameroon","headline":"Early career GIS & field data professional","about":"Interested in using local data to support stronger communities.","skills":["GIS","QGIS","Data collection","Excel"],"education":"BSc Geography","experience":"Field Data Volunteer · GreenFields Cooperative","role":"job seeker"},
    "posts": [
        {"id":"post-1","name":"Grace F.","role":"GIS Analyst · Yaoundé","time":"2h ago","text":"Just finished mapping my first community water point in QGIS. A small step, but local data can make a real difference. 🌱","likes":18},
        {"id":"post-2","name":"Patrick E.","role":"Career mentor · Douala","time":"5h ago","text":"Your first field role is a classroom. Keep a simple log of what you learn each day. It becomes a stronger CV than you think.","likes":12},
    ],
    "mentors": [
        {"id":"mentor-1","name":"Dr. Mireille Nkomo","role":"GIS & Remote Sensing Lead","company":"GeoCam Labs","location":"Yaoundé","focus":["GIS","Remote sensing","Early career"],"rating":"4.9","avatar":"MN"},
        {"id":"mentor-2","name":"Jean-Paul Tchana","role":"Agribusiness Operations Manager","company":"AgriLink Cameroon","location":"Bafoussam","focus":["Agriculture","Field operations","Leadership"],"rating":"4.8","avatar":"JT"},
        {"id":"mentor-3","name":"Nadine Ebong","role":"Renewable Energy Engineer","company":"SunGrid Africa","location":"Douala","focus":["Energy","Data analysis","Interview prep"],"rating":"5.0","avatar":"NE"},
    ],
    "activity": [
        {"label":"Profile completed","detail":"Add your skills and experience to improve your matches.","time":"Today"},
        {"label":"New field jobs nearby","detail":"3 opportunities match your interests in the East Region.","time":"Yesterday"},
        {"label":"Learning path ready","detail":"Your GIS foundations plan is ready to explore.","time":"Dec 14"},
    ],
}

def read_db() -> dict[str, Any]:
    DATA.parent.mkdir(parents=True, exist_ok=True)
    if not DATA.exists():
        write_db(SEED)
    db=json.loads(DATA.read_text(encoding="utf-8"))
    changed=False
    for key,value in SEED.items():
        if key not in db: db[key]=value; changed=True
    if ensure_demo_users(db): changed=True
    if changed: write_db(db)
    return db

def write_db(db: dict[str, Any]) -> None:
    DATA.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA.with_suffix(".tmp")
    tmp.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(DATA)

def _profile_for(name:str,email:str,role:str)->dict[str,Any]:
    base={"name":name,"email":email,"location":"Bafoussam, Cameroon","headline":"Early career GIS & field data professional","about":"Interested in using local data to support stronger communities.","skills":["GIS","QGIS","Data collection","Excel"],"education":"BSc Geography","experience":"Field Data Volunteer · GreenFields Cooperative","role":role,"department":"Agriculture","personal_phone":"","home_address":"","profile_picture":"","company":"","company_phone":"","employee_id":"","title":""}
    if role=="recruiter": base.update({"headline":"Recruitment and talent team","department":"Human resources (RH)","skills":[]})
    elif role=="mentor": base.update({"headline":"Career mentor","department":"Development"})
    elif role=="administrator": base.update({"headline":"Platform administrator","department":"Management","skills":[]})
    return base

def _new_user(name:str,email:str,role:str,password:str,verified:bool,*,demo:bool=False)->dict[str,Any]:
    return {"id":str(uuid4()),"name":name,"email":email.casefold(),"role":role,"password_hash":password_hash(password),"verified":verified,"status":"active","demo":demo,"profile":_profile_for(name,email,role),"preferences":{"language":"English","email_notifications":True,"sms_notifications":False,"push_notifications":True},"created_at":datetime.now(timezone.utc).isoformat(),"last_login_at":None,"verification_code":None,"reset_code":None}

def ensure_demo_users(db:dict[str,Any])->bool:
    if APP_ENV=="production": return False
    defaults=[("Amina T.","amina.demo@career.navigator","job seeker"),("Recruiter Demo","recruiter.demo@career.navigator","recruiter"),("Mireille Nkomo","mentor.demo@career.navigator","mentor"),("Admin Demo","admin.demo@career.navigator","administrator")]
    changed=False
    for name,email,role in defaults:
        if not any(u.get("email")==email for u in db["users"]):
            db["users"].append(_new_user(name,email,role,"CareerDemo!2026",True,demo=True)); changed=True
    admin_email=os.getenv("ADMIN_EMAIL","").strip().casefold(); admin_password=os.getenv("ADMIN_PASSWORD","")
    if admin_email and admin_password and not any(u.get("email")==admin_email for u in db["users"]):
        db["users"].append(_new_user("Platform Administrator",admin_email,"administrator",admin_password,True)); changed=True
    return changed

def _find_user(db:dict[str,Any],email:str):
    return next((u for u in db["users"] if u.get("email")==email.strip().casefold()),None)

def _safe_user(user:dict[str,Any])->dict[str,Any]:
    return {k:user.get(k) for k in ("id","name","email","role","verified","status","demo","profile","preferences","created_at","last_login_at")}

def _notify(db:dict[str,Any],user_id:str|None,title:str,body:str,kind:str="info"):
    if not user_id:return
    db.setdefault("notifications",[]).insert(0,{"id":str(uuid4()),"user_id":user_id,"title":title[:120],"body":body[:500],"kind":kind,"created_at":datetime.now(timezone.utc).isoformat(),"read":False})

def _create_session(db:dict[str,Any],user:dict[str,Any],response:Response)->None:
    token=secrets.token_urlsafe(36); now=datetime.now(timezone.utc)
    db["auth_sessions"]=[s for s in db["auth_sessions"] if s.get("expires_at","")>now.isoformat()]
    db["auth_sessions"].append({"id":str(uuid4()),"user_id":user["id"],"token_hash":digest_token(token),"created_at":now.isoformat(),"expires_at":(now+timedelta(days=SESSION_DAYS)).isoformat()})
    user["last_login_at"]=now.isoformat(); write_db(db)
    response.set_cookie(COOKIE_NAME,token,httponly=True,secure=COOKIE_SECURE,samesite="lax",max_age=SESSION_DAYS*86400,path="/")

def _user_for_token(token:str|None):
    if not token: return None
    db=read_db(); digest=digest_token(token); now=datetime.now(timezone.utc).isoformat()
    session=next((s for s in db["auth_sessions"] if hmac.compare_digest(s.get("token_hash",""),digest) and s.get("expires_at","")>now),None)
    if not session: return None
    user=next((u for u in db["users"] if u.get("id")==session.get("user_id")),None)
    return user if user and user.get("status")=="active" else None

def _require_role(request:Request,*roles:str)->dict[str,Any]:
    user=getattr(request.state,"user",None)
    if not user: raise HTTPException(401,"Sign in to continue")
    if roles and user.get("role") not in roles: raise HTTPException(403,"This action is not available for your account role")
    return user

def _code_hash(code:str)->str:
    salt=secrets.token_hex(8)
    return salt+"$"+__import__("hashlib").sha256((salt+code).encode()).hexdigest()

def _code_matches(code:str,encoded:str|None)->bool:
    if not encoded or "$" not in encoded:return False
    salt,digest=encoded.split("$",1)
    return hmac.compare_digest(__import__("hashlib").sha256((salt+code).encode()).hexdigest(),digest)

def _check_password_strength(password:str)->None:
    if len(password)<12 or len(password)>128 or not any(c.islower() for c in password) or not any(c.isupper() for c in password) or not any(c.isdigit() for c in password) or not any(not c.isalnum() for c in password):
        raise HTTPException(400,"Use at least 12 characters with upper and lower case letters, a number and a symbol")

def _issue_code(user:dict[str,Any],field:str,subject:str,body_builder)->tuple[str,bool]:
    code=f"{secrets.randbelow(1_000_000):06d}"; now=datetime.now(timezone.utc)
    user[field]={"hash":_code_hash(code),"expires_at":(now+timedelta(minutes=15)).isoformat()}
    sent=False
    if email_configured():
        try: sent=send_email(user["email"],subject,body_builder(code))
        except (OSError,smtplib.SMTPException) as exc:
            raise HTTPException(502,"The email provider could not deliver the message. Check the SMTP settings and try again.") from exc
    elif APP_ENV=="production":
        raise HTTPException(503,"Email delivery is not configured")
    return code,sent

app = FastAPI(title="Career Navigator API", version="0.1.0", description="Unified career and Team 4 jobs pilot prototype")
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:8000","http://localhost:8000","http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

@app.middleware("http")
async def require_session(request:Request,call_next):
    path=request.url.path
    if path.startswith("/api/") and hmac.compare_digest(request.headers.get("x-internal-token", ""), INTERNAL_TOKEN):
        return await call_next(request)
    exempt={"/api/health","/api/auth/register","/api/auth/verify","/api/auth/login","/api/auth/demo","/api/auth/resend-code","/api/auth/forgot-password","/api/auth/reset-password"}
    if path.startswith("/api/") and path not in exempt:
        user=_user_for_token(request.cookies.get(COOKIE_NAME))
        if not user:return JSONResponse({"detail":"Sign in to continue"},status_code=401)
        request.state.user=user
    if path.startswith(("/api/trip/", "/api/career-engine/", "/api/health-guidance/", "/api/queue/", "/api/ai/")):
        MutableHeaders(scope=request.scope)["x-internal-token"] = INTERNAL_TOKEN
    return await call_next(request)

class RegisterIn(BaseModel):
    name:str=Field(min_length=2,max_length=100)
    email:str=Field(min_length=5,max_length=254)
    password:str=Field(min_length=1,max_length=128)
    role:str="job seeker"
    department:str="Other"

class VerifyIn(BaseModel): email:str; code:str=Field(min_length=6,max_length=6)
class LoginIn(BaseModel): email:str; password:str
class ResetIn(BaseModel): email:str; token:str; password:str
class ChangePasswordIn(BaseModel): current_password:str; new_password:str

def _normal_email(email:str)->str:
    value=email.strip().casefold()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",value): raise HTTPException(400,"Enter a valid email address")
    return value

@app.post("/api/auth/register")
def register(body:RegisterIn):
    email=_normal_email(body.email)
    if body.role not in ("job seeker","recruiter","mentor"): raise HTTPException(400,"Choose job seeker, recruiter or mentor")
    if body.department not in DEPARTMENTS: raise HTTPException(400,"Choose a listed department")
    _check_password_strength(body.password)
    db=read_db(); existing=_find_user(db,email)
    if existing and existing.get("verified"): raise HTTPException(409,"An account with this email already exists. Sign in instead.")
    user=existing or _new_user(body.name.strip(),email,body.role,body.password,False)
    user.update({"name":body.name.strip(),"role":body.role,"password_hash":password_hash(body.password),"status":"active","verified":False})
    user["profile"].update({"name":user["name"],"email":email,"department":body.department,"role":body.role})
    code,_sent=_issue_code(user,"verification_code","Verify your Career Navigator account",lambda x:f"Your Career Navigator verification code is {x}. It expires in 15 minutes.")
    if not existing: db["users"].append(user)
    write_db(db)
    result={"message":"Check your email for a six-digit verification code.","email":email}
    if APP_ENV!="production" and not email_configured(): result["preview_code"]=code
    return result

@app.post("/api/auth/verify")
def verify_email(body:VerifyIn,response:Response):
    db=read_db(); user=_find_user(db,_normal_email(body.email)); entry=user.get("verification_code") if user else None
    if not user or not entry or entry.get("expires_at","")<datetime.now(timezone.utc).isoformat() or not _code_matches(body.code,entry.get("hash")):
        raise HTTPException(400,"That code is invalid or expired. Request a new one.")
    user["verified"]=True; user["verification_code"]=None
    _create_session(db,user,response); db["audit_log"].append({"action":"Account verified","actor":user["email"],"time":date.today().isoformat()}); write_db(db)
    return {"user":_safe_user(user)}

@app.post("/api/auth/resend-code")
def resend_code(body:dict[str,str]):
    email=_normal_email(body.get("email","")); db=read_db(); user=_find_user(db,email)
    if not user or user.get("verified"): return {"message":"If the account needs verification, a new code has been sent."}
    code,_=_issue_code(user,"verification_code","Verify your Career Navigator account",lambda x:f"Your Career Navigator verification code is {x}. It expires in 15 minutes."); write_db(db)
    result={"message":"A new verification code has been sent."}
    if APP_ENV!="production" and not email_configured(): result["preview_code"]=code
    return result

@app.post("/api/auth/login")
def login(body:LoginIn,response:Response):
    db=read_db(); user=_find_user(db,_normal_email(body.email))
    if not user or user.get("status")!="active" or not password_matches(body.password,user.get("password_hash","")):
        raise HTTPException(401,"Email or password is incorrect")
    if not user.get("verified"): raise HTTPException(403,"Verify your email address before signing in")
    _create_session(db,user,response); return {"user":_safe_user(user)}

@app.post("/api/auth/demo")
def demo_login(body:dict[str,str],response:Response):
    if APP_ENV=="production": raise HTTPException(404,"Not found")
    role=body.get("role","job seeker"); db=read_db()
    user=next((u for u in db["users"] if u.get("demo") and u.get("role")==role and u.get("status")=="active"),None)
    if not user: raise HTTPException(404,"Demo account not available")
    _create_session(db,user,response); return {"user":_safe_user(user)}

@app.get("/api/auth/me")
def me(request:Request): return {"user":_safe_user(request.state.user)}

@app.post("/api/auth/logout")
def logout(request:Request,response:Response):
    db=read_db(); user=request.state.user; token=request.cookies.get(COOKIE_NAME); digest=digest_token(token or "")
    db["auth_sessions"]=[s for s in db["auth_sessions"] if not hmac.compare_digest(s.get("token_hash",""),digest)]; write_db(db)
    response.delete_cookie(COOKIE_NAME,path="/",httponly=True,secure=COOKIE_SECURE,samesite="lax")
    return {"ok":True}

@app.post("/api/auth/forgot-password")
def forgot_password(body:dict[str,str]):
    email=_normal_email(body.get("email","")); db=read_db(); user=_find_user(db,email); result={"message":"If an account exists, a password-reset link is on its way. The link expires in 15 minutes."}
    if not user or user.get("status")!="active": return result
    token=secrets.token_urlsafe(24); origin=os.getenv("PUBLIC_APP_URL","http://127.0.0.1:8000")
    body_text=f"Use this secure link within 15 minutes to reset your Career Navigator password:\n\n{origin}/?reset={token}&email={email}\n\nIf you did not request this, ignore this message."
    user["reset_code"]={"hash":_code_hash(token),"expires_at":(datetime.now(timezone.utc)+timedelta(minutes=15)).isoformat()}
    if email_configured():
        try: send_email(email,"Reset your Career Navigator password",body_text)
        except (OSError,smtplib.SMTPException) as exc: raise HTTPException(502,"The email provider could not deliver the message. Check SMTP settings and retry.") from exc
    elif APP_ENV=="production": raise HTTPException(503,"Email delivery is not configured")
    write_db(db)
    if APP_ENV!="production" and not email_configured(): result["preview_token"]=token
    return result

@app.post("/api/auth/reset-password")
def reset_password(body:ResetIn):
    _check_password_strength(body.password); db=read_db(); user=_find_user(db,_normal_email(body.email)); entry=user.get("reset_code") if user else None
    if not user or not entry or entry.get("expires_at","")<datetime.now(timezone.utc).isoformat() or not _code_matches(body.token,entry.get("hash")):
        raise HTTPException(400,"That reset link is invalid or expired. Request another one.")
    user["password_hash"]=password_hash(body.password); user["reset_code"]=None
    db["auth_sessions"]=[s for s in db["auth_sessions"] if s.get("user_id")!=user["id"]]; write_db(db)
    return {"message":"Your password has been updated. Sign in with your new password."}

@app.post("/api/auth/change-password")
def change_password(body:ChangePasswordIn,request:Request):
    user=request.state.user
    if not password_matches(body.current_password,user.get("password_hash","")): raise HTTPException(400,"Current password is incorrect")
    _check_password_strength(body.new_password); db=read_db(); user=next(u for u in db["users"] if u["id"]==request.state.user["id"])
    user["password_hash"]=password_hash(body.new_password); db["auth_sessions"]=[s for s in db["auth_sessions"] if s.get("user_id")!=user["id"]]; write_db(db)
    return {"message":"Password updated. Sign in again with your new password."}

@app.delete("/api/auth/account")
def deactivate_account(body:dict[str,str],request:Request,response:Response):
    db=read_db(); user=next(u for u in db["users"] if u["id"]==request.state.user["id"])
    if not password_matches(body.get("password",""),user.get("password_hash","")): raise HTTPException(400,"Password is incorrect")
    user["status"]="deactivated"; user["deactivated_at"]=datetime.now(timezone.utc).isoformat(); db["auth_sessions"]=[s for s in db["auth_sessions"] if s.get("user_id")!=user["id"]]; write_db(db)
    response.delete_cookie(COOKIE_NAME,path="/",httponly=True,secure=COOKIE_SECURE,samesite="lax"); return {"ok":True}

@app.put("/api/preferences")
def save_preferences(body:dict[str,Any],request:Request):
    if body.get("language") not in ("English","French","Spanish","Arabic"): raise HTTPException(400,"Choose a supported language")
    db=read_db(); user=next(u for u in db["users"] if u["id"]==request.state.user["id"]); prefs=user.setdefault("preferences",{})
    prefs.update({"language":body["language"],"email_notifications":bool(body.get("email_notifications")),"sms_notifications":bool(body.get("sms_notifications")),"push_notifications":bool(body.get("push_notifications"))})
    write_db(db); return {"preferences":prefs}

@app.get("/api/admin/users")
def admin_users(request:Request):
    _require_role(request,"administrator")
    return [{"id":u["id"],"name":u["name"],"email":u["email"],"role":u["role"],"verified":u["verified"],"status":u["status"],"created_at":u["created_at"],"demo":u.get("demo",False)} for u in read_db()["users"]]

@app.patch("/api/admin/users/{user_id}")
def admin_update_user(user_id:str,body:dict[str,str],request:Request):
    _require_role(request,"administrator"); db=read_db(); user=next((u for u in db["users"] if u["id"]==user_id),None)
    if not user: raise HTTPException(404,"Account not found")
    if body.get("status") not in ("active","suspended","deactivated"): raise HTTPException(400,"Unsupported account status")
    if user.get("role")=="administrator" and user.get("demo") and body["status"]!="active": raise HTTPException(400,"The local demo administrator cannot be disabled")
    user["status"]=body["status"]
    if user["status"]!="active": db["auth_sessions"]=[s for s in db["auth_sessions"] if s.get("user_id")!=user["id"]]
    db["audit_log"].append({"action":f"Account {body['status']}","actor":request.state.user["email"],"subject":user["email"],"time":datetime.now(timezone.utc).isoformat()}); write_db(db)
    return {"id":user["id"],"status":user["status"]}

@app.get("/api/health")
def health():
    return {"status":"ok", "mode":"prototype", "wage_floor":WAGE_FLOOR}

@app.get("/api/dashboard")
def dashboard(request:Request):
    db = read_db()
    role=request.state.user["role"]
    my_apps=db["applications"] if role in ("recruiter","administrator") else [a for a in db["applications"] if a.get("user_id")==request.state.user["id"]]
    placements=db["placements"] if role in ("recruiter","administrator") else []
    return {"jobs":db["jobs"],"placements":placements,"activity":db["activity"],"applications":my_apps,"wage_floor":WAGE_FLOOR,"demo":True,"role":role}

@app.get("/api/jobs")
def jobs(q: str = ""):
    values = read_db()["jobs"]
    query = q.strip().casefold()
    return [j for j in values if not query or query in " ".join([j["title"],j["company"],j["location"],j["team"],*j["skills"]]).casefold()]

@app.get("/api/saved-jobs")
def saved_jobs(request:Request):
    db=read_db();ids={x["job_id"] for x in db.get("saved_jobs",[]) if x["user_id"]==request.state.user["id"]}
    return [j for j in db["jobs"] if j["id"] in ids]

@app.put("/api/saved-jobs/{job_id}")
def save_job(job_id:str,request:Request):
    db=read_db()
    if not any(j["id"]==job_id for j in db["jobs"]):raise HTTPException(404,"Job not found")
    if not any(x["job_id"]==job_id and x["user_id"]==request.state.user["id"] for x in db["saved_jobs"]):db["saved_jobs"].append({"user_id":request.state.user["id"],"job_id":job_id,"saved_at":datetime.now(timezone.utc).isoformat()})
    write_db(db);return {"saved":True}

@app.delete("/api/saved-jobs/{job_id}")
def unsave_job(job_id:str,request:Request):
    db=read_db();db["saved_jobs"]=[x for x in db.get("saved_jobs",[]) if not(x["job_id"]==job_id and x["user_id"]==request.state.user["id"])];write_db(db);return {"saved":False}

@app.post("/api/jobs")
def post_job(body: dict[str, Any],request:Request):
    _require_role(request,"recruiter","administrator")
    title=str(body.get("title","")).strip(); company=str(body.get("company","")).strip()
    if len(title)<3 or len(company)<2: raise HTTPException(400,"Add a job title and organisation")
    db=read_db(); item={"id":str(uuid4()),"title":title,"company":company,"team":body.get("team","Employer listing"),"location":body.get("location","Cameroon"),"type":body.get("type","Full-time"),"salary":int(body.get("salary") or 0),"posted":"Just now","skills":body.get("skills",[]),"description":body.get("description",""),"featured":False,"posted_by":request.state.user["id"]}
    db["jobs"].insert(0,item); write_db(db); return item

@app.delete("/api/jobs/{job_id}")
def delete_job(job_id:str,request:Request):
    _require_role(request,"recruiter","administrator")
    db=read_db(); old=len(db["jobs"]); db["jobs"]=[j for j in db["jobs"] if j["id"]!=job_id]
    if old==len(db["jobs"]): raise HTTPException(404,"Job not found")
    write_db(db); return {"ok":True}

class ApplicationIn(BaseModel):
    job_id: str
    candidate_name: str = "Demo job seeker"

@app.post("/api/applications")
def apply(body: ApplicationIn,request:Request):
    if request.state.user["role"]!="job seeker": raise HTTPException(403,"Only job seekers can apply to opportunities")
    db=read_db(); job=next((j for j in db["jobs"] if j["id"]==body.job_id),None)
    if not job: raise HTTPException(404,"Job not found")
    if any(a["job_id"]==job["id"] and a.get("user_id")==request.state.user["id"] for a in db["applications"]): raise HTTPException(409,"You already applied to this role")
    item={"id":str(uuid4()),"user_id":request.state.user["id"],"job_id":job["id"],"job_title":job["title"],"candidate_name":request.state.user["name"],"status":"Application sent","created_at":date.today().isoformat(),"demo":bool(request.state.user.get("demo"))}
    _notify(db,request.state.user["id"],"Application received",f"Your application for {job['title']} has been submitted.","application")
    if job.get("posted_by"):_notify(db,job["posted_by"],"New application",f"{request.state.user['name']} applied for {job['title']}.","application")
    db["applications"].append(item); write_db(db); return item

@app.delete("/api/applications/{application_id}")
def withdraw(application_id: str,request:Request):
    db=read_db(); before=len(db["applications"]); db["applications"]=[x for x in db["applications"] if not (x["id"]==application_id and x.get("user_id")==request.state.user["id"])]
    if len(db["applications"])==before: raise HTTPException(404,"Application not found")
    write_db(db); return {"ok":True}

@app.patch("/api/applications/{application_id}")
def update_application(application_id:str,body:dict[str,str],request:Request):
    _require_role(request,"recruiter","administrator")
    db=read_db(); item=next((a for a in db["applications"] if a["id"]==application_id),None)
    if not item: raise HTTPException(404,"Application not found")
    job=next((j for j in db["jobs"] if j["id"]==item["job_id"]),None)
    if request.state.user["role"]!="administrator" and job and job.get("posted_by") and job["posted_by"]!=request.state.user["id"]: raise HTTPException(403,"This application belongs to another employer")
    status=body.get("status")
    if status not in ("Under review","Shortlisted","Interview","Offer","Not selected"): raise HTTPException(400,"Choose a valid application status")
    item["status"]=status; _notify(db,item.get("user_id"),"Application update",f"Your application for {item['job_title']} is now {status.lower()}.","application"); write_db(db); return item

@app.get("/api/candidates")
def candidates(request:Request):
    _require_role(request,"recruiter","administrator")
    return read_db()["candidates"]

@app.get("/api/profile")
def profile(request:Request):
    u=request.state.user
    return {**u["profile"],"preferences":u.get("preferences",{}),"verified":u.get("verified",False),"status":u.get("status"),"demo":u.get("demo",False)}

@app.put("/api/profile")
def update_profile(body:dict[str,Any],request:Request):
    db=read_db(); user=next(u for u in db["users"] if u["id"]==request.state.user["id"]); profile=user["profile"]
    if "department" in body and body["department"] not in DEPARTMENTS: raise HTTPException(400,"Choose a listed department")
    if "name" in body:
        name=str(body["name"]).strip()
        if not 2<=len(name)<=100: raise HTTPException(400,"Name must contain 2 to 100 characters")
        user["name"]=name; profile["name"]=name
    for key in ("department","personal_phone","home_address","location","headline","about","skills","education","experience"):
        if key in body: profile[key]=body[key]
    write_db(db); return {**profile,"preferences":user.get("preferences",{}),"verified":user.get("verified",False),"status":user.get("status"),"demo":user.get("demo",False)}

@app.post("/api/profile/photo")
async def profile_photo(request:Request,file:UploadFile=File(...)):
    if file.content_type not in ("image/jpeg","image/png","image/webp"): raise HTTPException(415,"Use a PNG, JPEG or WebP image")
    raw=await file.read(2_000_001)
    if len(raw)>2_000_000: raise HTTPException(413,"Profile images must be under 2 MB")
    user_id=request.state.user["id"]; db=read_db(); user=next(u for u in db["users"] if u["id"]==user_id); user["profile"]["profile_picture"]="data:"+file.content_type+";base64,"+base64.b64encode(raw).decode("ascii"); write_db(db)
    return {"profile_picture":user["profile"]["profile_picture"]}

@app.get("/api/mentor-requests")
def mentor_requests(request:Request):
    u=request.state.user; db=read_db()
    if u.get("demo"): return db["mentor_requests"]
    return [m for m in db["mentor_requests"] if u["id"] in (m.get("requester_id"),m.get("mentor_user_id"))]

@app.post("/api/mentor-requests")
def request_mentor(body:dict[str,Any],request:Request):
    _require_role(request,"job seeker")
    db=read_db(); mentor=next((m for m in db["mentors"] if m["id"]==body.get("mentor_id")),None)
    if not mentor: raise HTTPException(404,"Mentor not found")
    mentor_user=next((u for u in db["users"] if u["role"]=="mentor" and u["name"].split()[-1].casefold() in mentor["name"].casefold()),None)
    item={"id":str(uuid4()),"mentor_id":mentor["id"],"mentor_user_id":mentor_user["id"] if mentor_user else None,"mentor_name":mentor["name"],"requester_id":request.state.user["id"],"requester_name":request.state.user["name"],"message":str(body.get("message","")),"status":"Pending","created_at":date.today().isoformat()}
    _notify(db,mentor_user["id"] if mentor_user else None,"Mentorship request",f"{request.state.user['name']} requested your mentorship.","mentorship")
    db["mentor_requests"].insert(0,item); write_db(db); return item

@app.patch("/api/mentor-requests/{request_id}")
def update_mentor_request(request_id:str,body:dict[str,str],request:Request):
    db=read_db(); item=next((m for m in db["mentor_requests"] if m["id"]==request_id),None)
    if not item: raise HTTPException(404,"Mentorship request not found")
    if request.state.user["role"]!="mentor" and request.state.user.get("id")!=item.get("requester_id"): raise HTTPException(403,"This request belongs to another account")
    status=body.get("status")
    if status not in ("Accepted","Declined","Withdrawn"): raise HTTPException(400,"Unsupported request status")
    if request.state.user["role"]=="mentor" and request.state.user["id"]!=item.get("mentor_user_id"): raise HTTPException(403,"This request belongs to another mentor")
    if request.state.user["role"]=="job seeker" and status!="Withdrawn": raise HTTPException(403,"Job seekers can withdraw requests only")
    item["status"]=status
    recipient=item.get("requester_id") if request.state.user["role"]=="mentor" else item.get("mentor_user_id")
    _notify(db,recipient,"Mentorship request updated",f"Your request with {item.get('mentor_name')} is {status.lower()}.","mentorship")
    if status=="Accepted":
        thread={"id":str(uuid4()),"kind":"mentor","member_ids":[item["requester_id"],item.get("mentor_user_id")],"members":[item["requester_name"],item["mentor_name"]]}
        db["threads"].append(thread); item["thread_id"]=thread["id"]
    db["audit_log"].append({"action":f"Mentorship request {status.lower()}","actor":request.state.user["email"],"time":date.today().isoformat()}); write_db(db); return item

@app.get("/api/messages/{thread}")
def messages(thread:str,request:Request):
    db=read_db(); record=next((x for x in db["threads"] if x["id"]==thread),None)
    if not record: raise HTTPException(404,"Conversation not found")
    if request.state.user.get("id") not in record.get("member_ids",[]) and not request.state.user.get("demo"): raise HTTPException(403,"This conversation is private")
    return [m for m in db["messages"] if m["thread"]==thread]

@app.post("/api/messages/{thread}")
def send_message(thread:str,body:dict[str,Any],request:Request):
    text=str(body.get("text","")).strip()
    if not text: raise HTTPException(400,"Message cannot be empty")
    db=read_db(); record=next((x for x in db["threads"] if x["id"]==thread),None)
    if not record: raise HTTPException(404,"Conversation not found")
    if request.state.user.get("id") not in record.get("member_ids",[]) and not request.state.user.get("demo"): raise HTTPException(403,"This conversation is private")
    item={"id":str(uuid4()),"thread":thread,"sender":request.state.user["name"],"text":text[:2000],"time":"Just now","mine":True}; db["messages"].append(item)
    for recipient in record.get("member_ids",[]):
        if recipient!=request.state.user["id"]:_notify(db,recipient,"New mentor message",f"{request.state.user['name']} sent you a message.","message")
    write_db(db); return item

@app.post("/api/assistant")
def assistant(body:dict[str,Any]):
    question=str(body.get("message","")).strip(); q=question.casefold()
    if not question: raise HTTPException(400,"Ask a career question")
    if any(x in q for x in ("cv","resume")): answer="Start with a clear profile summary, then show relevant skills and concrete outcomes from your experience. In Career Studio, paste your CV to see a skills snapshot and areas to strengthen."
    elif any(x in q for x in ("interview","question")): answer="Try answering with a specific situation, the action you took and what changed as a result. You can practise a field role interview in Career Studio."
    elif any(x in q for x in ("job","opportunit","work")): answer="I found opportunities connected to field data, GIS, energy and local agriculture. Open Find a job to compare requirements and apply."
    elif any(x in q for x in ("skill","learn","course")): answer="Your GIS foundations path includes QGIS field workflows, Excel data validation and a small portfolio project. Choose one step and add evidence as you go."
    elif any(x in q for x in ("mentor","guidance")): answer="A mentor can help you make your experience clearer to employers. Browse Mentors, choose someone whose focus fits and send a short request."
    else: answer="I can help with career direction, CV improvements, interview practice, learning paths and opportunities. Tell me a little about the work you want to do next."
    db=read_db(); db["messages"].extend([{"id":str(uuid4()),"thread":"assistant","sender":"You","text":question,"time":"Just now","mine":True},{"id":str(uuid4()),"thread":"assistant","sender":"Career assistant","text":answer,"time":"Just now","mine":False}]); write_db(db)
    return {"response":answer,"demo":True}

@app.post("/api/interview")
def interview(body:dict[str,Any]):
    role=str(body.get("role","field data assistant")); return {"question":f"Tell me about a time you had to collect or check information carefully while working toward a deadline for a {role} role.","tips":["Describe the situation and what was at stake.","Explain the steps you took to keep information accurate.","Share what you learned or what changed."],"demo":True}

@app.post("/api/interview/feedback")
def interview_feedback(body:dict[str,Any]):
    answer=str(body.get("answer","")).strip()
    if len(answer)<20:raise HTTPException(400,"Write at least 20 characters so the practice coach can give useful feedback")
    words=re.findall(r"[\w']+",answer.casefold()); has_action=any(w in words for w in ("built","checked","led","created","organized","analysed","analyzed","improved","mapped","solved","helped","worked","used","measured")); has_result=any(w in words for w in ("result","improved","reduced","increased","completed","delivered","learned","saved")) or bool(re.search(r"\d+%?",answer))
    score=min(100,35+min(30,len(words)//4)+(18 if has_action else 0)+(17 if has_result else 0))
    strengths=[]; suggestions=[]
    if len(words)>=45:strengths.append("You gave enough detail to explain your example.")
    else:suggestions.append("Add a little more context about the situation and what was at stake.")
    if has_action:strengths.append("You described actions you personally took.")
    else:suggestions.append("Name the specific steps you took, using 'I' statements.")
    if has_result:strengths.append("You included an outcome or lesson.")
    else:suggestions.append("Finish with the result, ideally using a concrete measure or lesson.")
    return {"score":score,"strengths":strengths,"suggestions":suggestions,"framework":["Situation","Task","Action","Result"],"note":"Practice feedback is generated from answer structure, not an employer evaluation."}

@app.get("/api/admin/summary")
def admin_summary(request:Request):
    _require_role(request,"administrator")
    db=read_db(); return {"users":len(db["users"]),"activeJobs":len(db["jobs"]),"applications":len(db["applications"]),"mentorRequests":len(db["mentor_requests"]),"communityPosts":len(db["posts"]),"placements":len(db["placements"]),"feedback":len(db.get("feedback",[])),"notifications":len(db.get("notifications",[])),"pendingModeration":len([p for p in db["posts"] if p.get("flagged")]),"activity":db["audit_log"][-12:][::-1],"demo":True}

@app.delete("/api/community/{post_id}")
def moderate_post(post_id:str,request:Request):
    _require_role(request,"administrator")
    db=read_db(); n=len(db["posts"]); db["posts"]=[p for p in db["posts"] if p["id"]!=post_id]
    if n==len(db["posts"]): raise HTTPException(404,"Post not found")
    db["audit_log"].append({"action":"Removed community post","time":"Just now","actor":"Admin demo"}); write_db(db); return {"ok":True}

@app.get("/api/community/{post_id}/comments")
def comments(post_id:str): return [c for c in read_db()["comments"] if c["post_id"]==post_id]

@app.post("/api/community/{post_id}/comments")
def add_comment(post_id:str,body:dict[str,Any],request:Request):
    db=read_db(); text=str(body.get("text","")).strip()
    if not text: raise HTTPException(400,"Comment cannot be empty")
    if not any(p["id"]==post_id for p in db["posts"]): raise HTTPException(404,"Post not found")
    item={"id":str(uuid4()),"post_id":post_id,"name":request.state.user["name"],"author_id":request.state.user["id"],"text":text[:500],"time":"Just now"}; db["comments"].append(item); write_db(db); return item

@app.post("/api/candidates/{candidate_id}/review")
def candidate_review(candidate_id:str,body:dict[str,Any],request:Request):
    _require_role(request,"recruiter","administrator")
    db=read_db(); candidate=next((c for c in db["candidates"] if c["id"]==candidate_id),None)
    if not candidate: raise HTTPException(404,"Candidate not found")
    correction=body.get("skills")
    if isinstance(correction,list): candidate["skills"]=correction
    db["audit_log"].append({"action":f"Reviewed profile {candidate['name']}","time":"Just now","actor":"Recruiter demo"}); write_db(db); return {"candidate":candidate,"status":"Reviewed by recruiter"}

class MatchIn(BaseModel):
    job_id: str

@app.post("/api/match")
def match(body: MatchIn,request:Request):
    _require_role(request,"recruiter","administrator")
    db=read_db(); job=next((j for j in db["jobs"] if j["id"]==body.job_id),None)
    if not job: raise HTTPException(404,"Job not found")
    required={s.casefold() for s in job["skills"]}; result=[]
    for c in db["candidates"]:
        skills={s.casefold() for s in c["skills"]}; matched=sorted(required & skills); missing=sorted(required-skills)
        skill_score=round(80*len(matched)/max(1,len(required))); experience=min(20,c["years"]*7)
        score=min(100,skill_score+experience)
        result.append({**c,"score":score,"level":"Strong" if score>=75 else "Medium" if score>=50 else "Developing","reasons":[f"Skills: {skill_score}/80 points ({len(matched)} of {len(required)} listed skills match)",f"Relevant experience: {experience}/20 points ({c['years']} years)","Name, age, sex and location are not used in this score."],"matched_skills":matched,"skills_to_develop":missing})
    return sorted(result,key=lambda c:c["score"],reverse=True)

@app.get("/api/match/{job_id}/report.pdf")
def match_pdf(job_id:str,request:Request):
    _require_role(request,"recruiter","administrator")
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    import io
    ranked=match(MatchIn(job_id=job_id),request); output=io.BytesIO(); pdf=canvas.Canvas(output,pagesize=letter); width,height=letter
    pdf.setTitle("Career Navigator candidate review")
    pdf.setFont("Helvetica-Bold",16); pdf.drawString(48,height-52,"Career Navigator · Candidate review")
    pdf.setFont("Helvetica",9); pdf.drawString(48,height-70,"Explainable shortlist · A recruiter makes every final decision")
    y=height-105
    for c in ranked:
        if y<85: pdf.showPage(); y=height-55
        pdf.setFont("Helvetica-Bold",11); pdf.drawString(48,y,f"{c['name']}  ·  {c['score']}/100  ·  {c['level']}"); y-=16
        pdf.setFont("Helvetica",9)
        for reason in c["reasons"][:2]: pdf.drawString(58,y,reason[:110]); y-=13
        pdf.drawString(58,y,"Matched skills: "+(", ".join(c["matched_skills"]) or "No listed skills matched")[:105]); y-=22
    pdf.save(); output.seek(0)
    return StreamingResponse(output,media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=candidate-review.pdf"})

class PlacementIn(BaseModel):
    jobTitle: str = Field(min_length=2,max_length=140)
    team: str = Field(min_length=3,max_length=100)
    place: str = Field(min_length=2,max_length=120)
    startDate: str
    people: int = Field(ge=1,le=10000)
    monthlyPay: int = Field(ge=0,le=100_000_000)
    consent: bool
    consentName: str = Field(min_length=2,max_length=140)
    consentDate: str

@app.get("/api/placements")
def placements(request:Request):
    _require_role(request,"recruiter","administrator")
    return {"records":read_db()["placements"],"wage_floor":WAGE_FLOOR}

@app.post("/api/placements")
def add_placement(body: PlacementIn,request:Request):
    _require_role(request,"recruiter","administrator")
    if not body.consent: raise HTTPException(400,"Consent must be recorded before saving a placement")
    try:
        date.fromisoformat(body.startDate); date.fromisoformat(body.consentDate)
    except ValueError: raise HTTPException(400,"Dates must use YYYY-MM-DD")
    db=read_db(); item={"id":str(uuid4()),**body.model_dump(),"demo":False}
    db["placements"].insert(0,item); write_db(db); return item

@app.get("/api/placements/export.csv")
def export_placements(request:Request):
    _require_role(request,"recruiter","administrator")
    records=read_db()["placements"]; out=io.StringIO(); fields=["jobTitle","team","place","startDate","people","monthlyPay","wageFloor","payVsMinimum","consentRecorded","demo"]
    writer=csv.DictWriter(out,fieldnames=fields); writer.writeheader()
    for p in records:
        writer.writerow({"jobTitle":p["jobTitle"],"team":p["team"],"place":p["place"],"startDate":p["startDate"],"people":p["people"],"monthlyPay":p["monthlyPay"],"wageFloor":WAGE_FLOOR,"payVsMinimum":"Above" if p["monthlyPay"]>=WAGE_FLOOR else "Below","consentRecorded":bool(p["consent"]),"demo":bool(p.get("demo",False))})
    return StreamingResponse(iter([out.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=career-navigator-jobs.csv"})

@app.get("/api/mentors")
def mentors(): return read_db()["mentors"]

COURSES=[
 {"id":"course-python","title":"Python Programming Basics","platform":"Alison","skills":["python","programming","data"],"url":"https://alison.com/tag/python","level":"Beginner"},
 {"id":"course-data","title":"SQL for Data Analysis","platform":"Simplilearn","skills":["sql","data","analytics"],"url":"https://www.simplilearn.com/search?query=sql","level":"Beginner"},
 {"id":"course-js","title":"JavaScript Algorithms and Data Structures","platform":"freeCodeCamp","skills":["javascript","frontend","web"],"url":"https://www.freecodecamp.org/learn/javascript-algorithms-and-data-structures/","level":"Beginner to intermediate"},
 {"id":"course-react","title":"React Development","platform":"Coursera","skills":["react","javascript","frontend"],"url":"https://www.coursera.org/search?query=react","level":"Beginner to intermediate"},
 {"id":"course-node","title":"Node.js and Backend Development","platform":"Coursera","skills":["node","javascript","backend","api"],"url":"https://www.coursera.org/search?query=nodejs","level":"Intermediate"},
 {"id":"course-api","title":"Software Engineering and APIs","platform":"edX","skills":["api","backend","software engineering"],"url":"https://www.edx.org/search?q=apis","level":"Intermediate"},
 {"id":"course-gis","title":"GIS and QGIS learning resources","platform":"QGIS Training Manual","skills":["gis","qgis","mapping"],"url":"https://docs.qgis.org/latest/en/docs/training_manual/","level":"Beginner"},
 {"id":"course-excel","title":"Excel data analysis courses","platform":"Microsoft Learn","skills":["excel","data","analysis"],"url":"https://learn.microsoft.com/training/browse/?terms=excel","level":"Beginner"},
 {"id":"course-interview","title":"Career communication and interview practice","platform":"Coursera","skills":["communication","interview","career"],"url":"https://www.coursera.org/search?query=job%20interview","level":"All levels"},
]

@app.get("/api/courses")
def course_recommendations(request:Request,q:str=""):
    user=request.state.user; profile=user.get("profile",{}); terms=(q or "").casefold()
    skills=[str(s).casefold() for s in profile.get("skills",[]) if s]
    courses=[c for c in COURSES if not terms or terms in (c["title"]+" "+c["platform"]+" "+" ".join(c["skills"])).casefold()]
    return sorted((dict(c,match_score=sum(1 for s in c["skills"] if s in skills),recommended=any(s in skills for s in c["skills"])) for c in courses),key=lambda c:(not c["recommended"],-c["match_score"],c["title"]))

@app.get("/api/notifications")
def notifications(request:Request):
    user_id=request.state.user["id"]
    return [n for n in read_db().get("notifications",[]) if n.get("user_id")==user_id][:100]

@app.patch("/api/notifications/{notification_id}")
def mark_notification(notification_id:str,body:dict[str,Any],request:Request):
    db=read_db(); item=next((n for n in db.get("notifications",[]) if n["id"]==notification_id and n["user_id"]==request.state.user["id"]),None)
    if not item:raise HTTPException(404,"Notification not found")
    item["read"]=bool(body.get("read",True));write_db(db);return item

@app.post("/api/notifications/read-all")
def mark_all_notifications(request:Request):
    db=read_db()
    for item in db.get("notifications",[]):
        if item.get("user_id")==request.state.user["id"]:item["read"]=True
    write_db(db);return {"ok":True}

@app.post("/api/feedback")
def submit_feedback(body:dict[str,Any],request:Request):
    text=str(body.get("text","")).strip(); category=str(body.get("category","General"))
    if len(text)<5 or len(text)>2000:raise HTTPException(400,"Feedback must contain 5 to 2,000 characters")
    if category not in ("General","Feature request","Bug report","Accessibility"):raise HTTPException(400,"Choose a feedback category")
    db=read_db(); item={"id":str(uuid4()),"user_id":request.state.user["id"],"name":request.state.user["name"],"category":category,"text":text,"status":"new","created_at":datetime.now(timezone.utc).isoformat()};db.setdefault("feedback",[]).insert(0,item);write_db(db);return item

@app.get("/api/admin/feedback")
def admin_feedback(request:Request):
    _require_role(request,"administrator");return read_db().get("feedback",[])

@app.patch("/api/admin/feedback/{feedback_id}")
def update_feedback(feedback_id:str,body:dict[str,str],request:Request):
    _require_role(request,"administrator"); status=body.get("status")
    if status not in ("new","reviewing","resolved","declined"):raise HTTPException(400,"Choose a valid feedback status")
    db=read_db();item=next((x for x in db.get("feedback",[]) if x["id"]==feedback_id),None)
    if not item:raise HTTPException(404,"Feedback not found")
    item["status"]=status;item["updated_at"]=datetime.now(timezone.utc).isoformat();write_db(db);return item

@app.get("/api/resumes")
def list_resumes(request:Request):
    return [r for r in read_db().get("resumes",[]) if r["user_id"]==request.state.user["id"]]

@app.post("/api/resumes")
def save_resume(body:dict[str,Any],request:Request):
    title=str(body.get("title","My resume")).strip()[:100] or "My resume";template=body.get("template","classic")
    if template not in ("classic","modern","minimal","creative","professional","executive"):raise HTTPException(400,"Choose a resume template")
    db=read_db();user=next(u for u in db["users"] if u["id"]==request.state.user["id"])
    data={k:body.get(k,user["profile"].get(k)) for k in ("name","email","location","headline","about","skills","education","experience","projects","personal_phone")}
    item={"id":str(uuid4()),"user_id":user["id"],"title":title,"template":template,"data":data,"updated_at":datetime.now(timezone.utc).isoformat()};db.setdefault("resumes",[]).insert(0,item);write_db(db);return item

@app.delete("/api/resumes/{resume_id}")
def delete_resume(resume_id:str,request:Request):
    db=read_db();before=len(db.get("resumes",[]));db["resumes"]=[r for r in db.get("resumes",[]) if not(r["id"]==resume_id and r["user_id"]==request.state.user["id"])]
    if before==len(db["resumes"]):raise HTTPException(404,"Resume not found")
    write_db(db);return {"ok":True}

@app.get("/api/portfolio")
def get_portfolio(request:Request):
    user=next(u for u in read_db()["users"] if u["id"]==request.state.user["id"]);return user["profile"].get("projects",[])

@app.post("/api/portfolio")
def add_portfolio_project(body:dict[str,Any],request:Request):
    title=str(body.get("title","")).strip();description=str(body.get("description","")).strip()
    if len(title)<2 or len(title)>120 or len(description)>1500:raise HTTPException(400,"Add a project title and a description under 1,500 characters")
    db=read_db();user=next(u for u in db["users"] if u["id"]==request.state.user["id"]);items=user["profile"].setdefault("projects",[])
    if len(items)>=30:raise HTTPException(400,"A portfolio can contain at most 30 projects")
    project={"id":str(uuid4()),"title":title,"description":description,"url":str(body.get("url", ""))[:500],"skills":body.get("skills",[])[:20] if isinstance(body.get("skills"),list) else [],"created_at":datetime.now(timezone.utc).isoformat()};items.insert(0,project);write_db(db);return project

@app.delete("/api/portfolio/{project_id}")
def delete_portfolio_project(project_id:str,request:Request):
    db=read_db();user=next(u for u in db["users"] if u["id"]==request.state.user["id"]);items=user["profile"].setdefault("projects",[]);before=len(items);user["profile"]["projects"]=[p for p in items if p["id"]!=project_id]
    if len(user["profile"]["projects"])==before:raise HTTPException(404,"Project not found")
    write_db(db);return {"ok":True}

@app.get("/api/community")
def community(): return read_db()["posts"]

class PostIn(BaseModel):
    text: str = Field(min_length=3,max_length=800)
    name: str = Field(default="You",max_length=80)

@app.post("/api/community")
def add_post(body: PostIn,request:Request):
    db=read_db(); item={"id":str(uuid4()),"name":request.state.user["name"],"author_id":request.state.user["id"],"role":request.state.user["role"],"time":"Just now","text":body.text,"likes":0}
    db["posts"].insert(0,item); write_db(db); return item

class AnalyzeIn(BaseModel):
    text: str = Field(min_length=10,max_length=20000)

@app.post("/api/cv/analyze")
def analyze(body: AnalyzeIn):
    text=body.text; norm=text.casefold()
    taxonomy=["GIS","QGIS","Excel","Python","Data collection","Remote sensing","Image analysis","Water sampling","Reporting","Project management","Communication","SQL","JavaScript","French","English","GPS","Energy systems","Record keeping"]
    found=[s for s in taxonomy if s.casefold() in norm]
    return {"skills":[{"name":s,"confidence":0.91 if s.casefold() in norm else 0.0} for s in found],"years":min(40,sum(int(n) for n in re.findall(r"(\d+)\s*\+?\s*years?",norm))),"education":"Master's" if "master" in norm or "msc" in norm else "Bachelor's" if "bachelor" in norm or "bsc" in norm else "To verify","confidence":"High" if len(found)>=4 else "Medium" if found else "Low","note":"Prototype text scan. Verify extracted details before using them."}

@app.post("/api/cv/upload")
async def upload_cv(file: UploadFile = File(...)):
    raw=await file.read(8_000_001)
    if len(raw)>8_000_000: raise HTTPException(413,"CV upload must be under 8 MB")
    name=(file.filename or "").casefold(); text=""
    try:
        if name.endswith(".pdf"):
            from pypdf import PdfReader
            text="\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(raw)).pages)
        elif name.endswith(".docx"):
            from docx import Document
            doc=Document(io.BytesIO(raw)); text="\n".join(p.text for p in doc.paragraphs)
        elif name.endswith((".txt",".md")):
            text=raw.decode("utf-8-sig",errors="replace")
        elif name.endswith(".doc"):
            raise HTTPException(415,"Please save this Word file as DOCX before uploading")
        else:
            raise HTTPException(415,"Supported CV formats are PDF, DOCX and TXT")
    except HTTPException: raise
    except Exception as exc: raise HTTPException(400,f"Could not read this file: {exc}") from exc
    if len(text.strip())<10: raise HTTPException(422,"This file has no selectable text. Scanned-image OCR is not enabled in this prototype; paste the text to continue.")
    result=analyze(AnalyzeIn(text=text[:20000])); return {**result,"text":text[:20000],"filename":file.filename}

@app.get("/api/learning-path")
def learning_path():
    return {"role":"Junior GIS & Farm Data Agent","progress":62,"steps":[{"title":"GIS foundations","detail":"Layers, coordinate systems and map reading","status":"Complete","icon":"◉"},{"title":"QGIS field workflow","detail":"Clean and map GPS farm records","status":"In progress","icon":"⌁"},{"title":"Excel for field data","detail":"Tidy registers, validate and summarise data","status":"Next up","icon":"▦"},{"title":"Build your field portfolio","detail":"Share a small verified mapping project","status":"Up next","icon":"↗"}]}

FRONTEND=ROOT/"frontend"/"dist"
from services.trip.app import create_app as create_trip_app
from services.career.app import create_app as create_career_app
from services.health.app import create_app as create_health_app
from services.queue.app import create_app as create_queue_app
from services.brain.app import create_app as create_brain_app
app.mount("/api/trip", create_trip_app(trips_db=ROOT / "database" / "trips.json"))
app.mount("/api/career-engine", create_career_app())
app.mount("/api/health-guidance", create_health_app())
app.mount("/api/queue", create_queue_app())
app.mount("/api/ai", create_brain_app())
if FRONTEND.exists(): app.mount("/",StaticFiles(directory=FRONTEND,html=True),name="frontend")
