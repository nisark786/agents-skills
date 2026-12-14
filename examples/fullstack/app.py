"""Local-only teaching reference. Fixed demo identity and volatile storage."""
from pathlib import Path
from uuid import uuid4
from typing import Annotated
from fastapi import FastAPI, Depends, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel, Field, ConfigDict

app = FastAPI(title="Local teaching reference")
ROOT = Path(__file__).parent
bearer = HTTPBearer(auto_error=False)
DEMO_IDENTITIES = {"demo-alice": "alice", "demo-bob": "bob"}
records: dict[str, tuple[str, str]] = {}

class ErrorDetail(BaseModel):
    code: str
    message: str
    field: str | None = None

class ErrorResponse(BaseModel):
    error: ErrorDetail
    request_id: str

class ItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)

class Item(BaseModel):
    id: str
    name: str

def failure(status: int, code: str, message: str, field=None, headers=None):
    body = ErrorResponse(error=ErrorDetail(code=code, message=message, field=field), request_id=str(uuid4()))
    return JSONResponse(status_code=status, content=body.model_dump(), headers=headers)

@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    messages = {401: ("unauthorized", "Authentication required"), 404: ("not_found", "Resource not found"), 405: ("method_not_allowed", "Method not allowed")}
    code, message = messages.get(exc.status_code, ("http_error", "Request failed"))
    return failure(exc.status_code, code, message, headers=exc.headers)

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    location = exc.errors()[0].get("loc", ())
    field = str(location[-1]) if len(location) > 1 else None
    return failure(422, "validation_error", "Invalid input", field)

@app.exception_handler(Exception)
async def unexpected(request: Request, exc: Exception):
    return failure(500, "internal_error", "Unexpected error")

def principal(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> str:
    user = DEMO_IDENTITIES.get(credentials.credentials) if credentials else None
    if user is None:
        raise HTTPException(401, headers={"WWW-Authenticate": "Bearer"})
    return user

Principal = Annotated[str, Depends(principal)]
ERRORS = {401: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}}

@app.get("/api/v1/items", response_model=list[Item], responses=ERRORS)
def list_items(user: Principal):
    return [Item(id=k, name=name) for k, (owner, name) in records.copy().items() if owner == user]

@app.post("/api/v1/items", response_model=Item, status_code=201, responses=ERRORS)
def create_item(data: ItemCreate, user: Principal):
    key = str(uuid4())
    records[key] = (user, data.name)
    return Item(id=key, name=data.name)

@app.get("/api/v1/items/{item_id}", response_model=Item, responses=ERRORS)
def get_item(item_id: str, user: Principal):
    record = records.get(item_id)
    if record is None or record[0] != user:
        raise HTTPException(404)
    return Item(id=item_id, name=record[1])

@app.get("/", include_in_schema=False)
def index():
    return FileResponse(ROOT / "index.html")

@app.get("/client.mjs", include_in_schema=False)
def client():
    return FileResponse(ROOT / "client.mjs", media_type="text/javascript")
