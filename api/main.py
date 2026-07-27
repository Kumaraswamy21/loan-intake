"""Loan intake service — a small typed API over a list of applications.
    Run it from inside the api/ folder with:
    uvicorn main:app --reload
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from fastapi.middleware.cors import CORSMiddleware
from db import get_conn

# The application object. FastAPI reads the title into the docs page.
app = FastAPI(title="Loan Intake Service", version="1.0.0")

# ── CORS ────────────────────────────────────────────────────────
# Our page is served from port 3000 and this API listens on 8000.
# Because the ports differ, browsers treat them as different ORIGINS
# and block the page from reading our responses until we opt in.
# The browser enforces this, not FastAPI — the same request from curl
# works fine either way.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"], # never "*" in production
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Models: these ARE the contract ──────────────────────────────
# A Pydantic model parses incoming JSON, validates every field, and
# documents itself. Field(...) attaches the rules.
class ApplicationIn(BaseModel):
    """What a client is allowed to send us."""
    applicant_name: str = Field(min_length=2, max_length=100)
    monthly_income: float = Field(gt=0) # gt = greater than
    amount_requested: float = Field(gt=0, le=10_00_000) # le = at most
    purpose: str = Field(min_length=2, max_length=50)

class ApplicationOut(ApplicationIn):
    """What we send back: everything above, plus server-assigned fields.
    Inheriting keeps the shared fields in one place. Separating In from
    Out is deliberate — a client must not be able to set id or status.
    """
    id: int
    status: str = "received"

# Our "database" for now: a module-level list. It is emptied whenever
# the process restarts, which is exactly why Part 4 exists.
DB: list[ApplicationOut] = []

# ── Routes ──────────────────────────────────────────────────────
# A route is a normal function plus a decorator naming the method
# and path. The return type annotation is not decoration: FastAPI
# uses it to build the response and the documentation.

@app.get("/health")
def health() -> dict[str, str]:
    """Cheap liveness check. Conventional, and used by monitoring."""
    return {"status": "ok"}

@app.post("/applications", response_model=ApplicationOut, status_code=201)
def create_application(payload: ApplicationIn) -> ApplicationOut:
    """Insert one application and return it, id included."""
    with get_conn() as conn:
        row = conn.execute(
            # %(name)s placeholders — NEVER an f-string. The driver
            # sends the query shape and the values separately, so a
            # value can never be read as SQL. This is what prevents
            # SQL injection.
            """
            INSERT INTO applications
                (applicant_name, monthly_income,
                amount_requested, purpose)
            VALUES
                (%(applicant_name)s, %(monthly_income)s,
                %(amount_requested)s, %(purpose)s)
            RETURNING *
            """,
            payload.model_dump(), # the model as a plain dict
        ).fetchone()
        conn.commit() # make the change permanent
    return ApplicationOut(**row)


@app.get("/applications", response_model=list[ApplicationOut])
def list_applications() -> list[ApplicationOut]:
    """Read every application, oldest first."""
    # 'with' guarantees the connection closes even if an error is raised.
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM applications ORDER BY id"
        ).fetchall()
    # Each row is a dict, so ** unpacks it into keyword arguments.
    return [ApplicationOut(**row) for row in rows]

@app.get("/applications/{app_id}", response_model=ApplicationOut)
def get_application(app_id: int) -> ApplicationOut:
    """Read one application by id, or 404."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM applications WHERE id = %(id)s",
            {"id": app_id},
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return ApplicationOut(**row)