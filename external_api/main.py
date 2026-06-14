from time import sleep
from fastapi import FastAPI, Response, Request
from pydantic import BaseModel, EmailStr
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = FastAPI(title="External Verification API", version="1.0.0")

HTTP_REQUESTS = Counter(
    "external_api_http_requests_total",
    "Total HTTP requests handled by external API",
    ["method", "endpoint", "status_code"],
)
HTTP_DURATION = Histogram(
    "external_api_http_request_duration_seconds",
    "HTTP request duration in external API",
    ["method", "endpoint"],
)
VERIFY_REQUESTS = Counter(
    "external_api_verify_requests_total",
    "Total verification requests by result and status code",
    ["result", "status_code"],
)

class VerifyRequest(BaseModel):
    email: EmailStr
    phone: str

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

@app.post("/verify-user")
def verify_user(payload: VerifyRequest, response: Response):
    # Фейковая бизнес-логика стороннего API:
    # email с доменом blocked.com или телефон короче 8 символов считаются ошибкой проверки.
    sleep(0.08)
    if payload.email.endswith("@blocked.com") or len(payload.phone) < 8:
        response.status_code = 400
        VERIFY_REQUESTS.labels("failed", "400").inc()
        return {"status": "rejected", "reason": "email_or_phone_failed_verification"}
    VERIFY_REQUESTS.labels("verified", "200").inc()
    return {"status": "verified"}

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
