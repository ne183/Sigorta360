
import os, sqlite3, secrets, hashlib, hmac, json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

BASE = Path(__file__).parent
DB = BASE / "sigorta360.db"
SECRET = os.environ.get("SIGORTA360_SECRET", "DEMO-ONLY-change-this-secret-before-deploying")
app = FastAPI(title="SİGORTA360 API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["https://ne183.github.io"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          email TEXT NOT NULL UNIQUE, phone TEXT DEFAULT '',
          password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('customer','agency')),
          agency_name TEXT DEFAULT '', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sessions(
          token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires_at TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS quote_requests(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          kind TEXT NOT NULL, reference TEXT DEFAULT '', note TEXT DEFAULT '',
          status TEXT NOT NULL DEFAULT 'Yeni talep', created_at TEXT NOT NULL,
          FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS policies(
          id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL,
          customer_id INTEGER, kind TEXT NOT NULL, policy_no TEXT DEFAULT '',
          company TEXT DEFAULT '', start_date TEXT DEFAULT '', end_date TEXT DEFAULT '',
          status TEXT NOT NULL DEFAULT 'Aktif', created_at TEXT NOT NULL,
          FOREIGN KEY(owner_id) REFERENCES users(id),
          FOREIGN KEY(customer_id) REFERENCES users(id)
        );
        """)
init()

class Register(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=180)
    phone: str = Field(default="", max_length=30)
    password: str = Field(min_length=8, max_length=128)
    role: str = "customer"
    agency_name: str = Field(default="", max_length=140)

class Login(BaseModel):
    email: str
    password: str

class QuoteIn(BaseModel):
    kind: str = Field(min_length=2, max_length=80)
    reference: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=500)

class PolicyIn(BaseModel):
    kind: str = Field(min_length=2, max_length=80)
    customer_email: str = ""
    policy_no: str = ""
    company: str = ""
    start_date: str = ""
    end_date: str = ""

def pw_hash(pw, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 310000)
    return salt.hex() + ":" + digest.hex()

def pw_check(pw, stored):
    try:
        salt_hex, digest_hex = stored.split(":")
        return hmac.compare_digest(pw_hash(pw, bytes.fromhex(salt_hex)).split(":")[1], digest_hex)
    except Exception:
        return False

def current_user(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Giriş yapmanız gerekiyor.")
    token = authorization[7:]
    with conn() as c:
        row = c.execute("""SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id
                           WHERE s.token=? AND s.expires_at>?""",
                        (token, datetime.now(timezone.utc).isoformat())).fetchone()
    if not row:
        raise HTTPException(401, "Oturum geçersiz veya süresi dolmuş.")
    return dict(row)

def public_user(u):
    return {k:u[k] for k in ("id","name","email","phone","role","agency_name")}

@app.post("/api/register")
def register(data: Register):
    role = data.role if data.role in ("customer","agency") else "customer"
    if role == "agency" and not data.agency_name.strip():
        raise HTTPException(400, "Acente adı gerekli.")
    email = data.email.strip().lower()
    try:
        with conn() as c:
            c.execute("""INSERT INTO users(name,email,phone,password_hash,role,agency_name,created_at)
                         VALUES(?,?,?,?,?,?,?)""",
                      (data.name.strip(), email, data.phone.strip(), pw_hash(data.password),
                       role, data.agency_name.strip(), datetime.now(timezone.utc).isoformat()))
        return login_user(email)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Bu e-posta adresi zaten kayıtlı.")

def login_user(email):
    with conn() as c:
        u = c.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not u: raise HTTPException(401, "E-posta veya şifre hatalı.")
        token = secrets.token_urlsafe(40)
        expiry = datetime.now(timezone.utc) + timedelta(days=7)
        c.execute("INSERT INTO sessions(token,user_id,expires_at) VALUES(?,?,?)",
                  (token, u["id"], expiry.isoformat()))
        return {"token": token, "user": public_user(dict(u))}

@app.post("/api/login")
def login(data: Login):
    with conn() as c:
        u = c.execute("SELECT * FROM users WHERE email=?", (data.email.strip().lower(),)).fetchone()
    if not u or not pw_check(data.password, u["password_hash"]):
        raise HTTPException(401, "E-posta veya şifre hatalı.")
    return login_user(data.email.strip().lower())

@app.get("/api/me")
def me(u=Depends(current_user)):
    return public_user(u)

@app.post("/api/logout")
def logout(authorization: str = Header(default="")):
    if authorization.startswith("Bearer "):
        with conn() as c: c.execute("DELETE FROM sessions WHERE token=?", (authorization[7:],))
    return {"ok": True}

@app.post("/api/quotes")
def create_quote(data: QuoteIn, u=Depends(current_user)):
    with conn() as c:
        cur = c.execute("""INSERT INTO quote_requests(user_id,kind,reference,note,created_at)
                           VALUES(?,?,?,?,?)""",
                        (u["id"], data.kind, data.reference, data.note, datetime.now(timezone.utc).isoformat()))
        return {"id":cur.lastrowid, "status":"Yeni talep"}

@app.get("/api/quotes")
def list_quotes(u=Depends(current_user)):
    with conn() as c:
        if u["role"] == "agency":
            rows = c.execute("""SELECT q.*,u.name customer_name,u.phone customer_phone,u.email customer_email
                                FROM quote_requests q JOIN users u ON u.id=q.user_id ORDER BY q.id DESC""").fetchall()
        else:
            rows = c.execute("SELECT * FROM quote_requests WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
    return [dict(r) for r in rows]

@app.get("/api/customers")
def customers(u=Depends(current_user)):
    if u["role"] != "agency": raise HTTPException(403, "Bu alan acentelere açık.")
    with conn() as c:
        rows = c.execute("""SELECT DISTINCT u.id,u.name,u.email,u.phone FROM users u
                            JOIN quote_requests q ON q.user_id=u.id ORDER BY u.name""").fetchall()
    return [dict(r) for r in rows]

@app.post("/api/policies")
def add_policy(data: PolicyIn, u=Depends(current_user)):
    if u["role"] != "agency":
        raise HTTPException(403, "Demo sürümünde poliçe kaydını acente hesabı ekleyebilir.")
    customer_id = None
    if data.customer_email:
        with conn() as c:
            row = c.execute("SELECT id FROM users WHERE email=? AND role='customer'",
                            (data.customer_email.strip().lower(),)).fetchone()
        if not row: raise HTTPException(404, "Bu e-posta ile müşteri bulunamadı.")
        customer_id = row["id"]
    with conn() as c:
        cur = c.execute("""INSERT INTO policies(owner_id,customer_id,kind,policy_no,company,start_date,end_date,created_at)
                           VALUES(?,?,?,?,?,?,?,?)""",
                        (u["id"],customer_id,data.kind,data.policy_no,data.company,data.start_date,data.end_date,
                         datetime.now(timezone.utc).isoformat()))
    return {"id":cur.lastrowid, "ok":True}

@app.get("/api/policies")
def list_policies(u=Depends(current_user)):
    with conn() as c:
        if u["role"] == "agency":
            rows = c.execute("""SELECT p.*,u.name customer_name,u.email customer_email
                                FROM policies p LEFT JOIN users u ON u.id=p.customer_id
                                WHERE p.owner_id=? ORDER BY p.id DESC""",(u["id"],)).fetchall()
        else:
            rows = c.execute("""SELECT p.*,a.agency_name FROM policies p JOIN users a ON a.id=p.owner_id
                                WHERE p.customer_id=? ORDER BY p.id DESC""",(u["id"],)).fetchall()
    return [dict(r) for r in rows]

@app.get("/api/health")
def health(): return {"ok":True,"product":"SİGORTA360","mode":"MVP"}


@app.get("/")
def index(): return FileResponse(BASE/"index.html")
