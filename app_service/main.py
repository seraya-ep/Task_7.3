import os
from datetime import datetime, timedelta, timezone
from time import perf_counter

import requests
from fastapi import FastAPI, HTTPException, Response, Request, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel, EmailStr

APP_PORT = int(os.getenv("APP_PORT", "8000"))
EXTERNAL_API_URL = os.getenv("EXTERNAL_API_URL", "http://external-api:8001")
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60

app = FastAPI(title="Application Service", version="1.0.0")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

users = {}

HTTP_REQUESTS = Counter(
    "app_http_requests_total",
    "Total HTTP requests handled by application service",
    ["method", "endpoint", "status_code"],
)
HTTP_DURATION = Histogram(
    "app_http_request_duration_seconds",
    "HTTP request duration in application service",
    ["method", "endpoint"],
)
EXTERNAL_REQUESTS = Counter(
    "app_external_api_requests_total",
    "Requests from app service to external verification API",
    ["endpoint", "status_code", "result"],
)
EXTERNAL_DURATION = Histogram(
    "app_external_api_request_duration_seconds",
    "Response time for calls from app service to external verification API",
    ["endpoint"],
)

class RegisterRequest(BaseModel):
    email: EmailStr
    phone: str
    password: str
    first_name: str = "John"
    last_name: str = "Doe"

class AuthRequest(BaseModel):
    email: EmailStr
    password: str

@app.middleware("http")
async def prometheus_middleware(request: Request, call_next):
    endpoint = request.url.path
    if endpoint == "/metrics":
        return await call_next(request)
    with HTTP_DURATION.labels(request.method, endpoint).time():
        response = await call_next(request)
    HTTP_REQUESTS.labels(request.method, endpoint, str(response.status_code)).inc()
    return response

@app.get("/health")
def health():
    return {"status": "ok"}

def create_token(email: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    return jwt.encode({"sub": email, "exp": expire}, JWT_SECRET, algorithm=JWT_ALGORITHM)

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        email = payload.get("sub")
        if not email or email not in users:
            raise HTTPException(status_code=401, detail="Invalid token")
        return users[email]
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

def verify_in_external_api(email: str, phone: str) -> dict:
    endpoint = "/verify-user"
    start = perf_counter()
    try:
        resp = requests.post(
            f"{EXTERNAL_API_URL}{endpoint}",
            json={"email": email, "phone": phone},
            timeout=3,
        )
        elapsed = perf_counter() - start
        EXTERNAL_DURATION.labels(endpoint).observe(elapsed)
        result = "success" if 200 <= resp.status_code < 300 else "error"
        EXTERNAL_REQUESTS.labels(endpoint, str(resp.status_code), result).inc()
        return {"status_code": resp.status_code, "body": resp.json()}
    except requests.RequestException as exc:
        elapsed = perf_counter() - start
        EXTERNAL_DURATION.labels(endpoint).observe(elapsed)
        EXTERNAL_REQUESTS.labels(endpoint, "0", "network_error").inc()
        raise HTTPException(status_code=503, detail=f"External API unavailable: {exc}")

@app.post("/register")
def register(payload: RegisterRequest):
    if payload.email in users:
        raise HTTPException(status_code=409, detail="User already exists")

    verification = verify_in_external_api(payload.email, payload.phone)
    if verification["status_code"] != 200 or verification["body"].get("status") != "verified":
        raise HTTPException(status_code=400, detail="User verification failed")

    users[payload.email] = {
        "email": payload.email,
        "phone": payload.phone,
        "password_hash": pwd_context.hash(payload.password),
        "first_name": payload.first_name,
        "last_name": payload.last_name,
    }
    return {"status": "registered"}

@app.post("/auth")
def auth(payload: AuthRequest):
    user = users.get(payload.email)
    if not user or not pwd_context.verify(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return {"token": create_token(payload.email)}

@app.get("/user/profile")
def profile(user: dict = Depends(get_current_user)):
    return {"first_name": user["first_name"], "last_name": user["last_name"]}

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
