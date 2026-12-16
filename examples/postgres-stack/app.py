"""Local integration fixture; no production authentication."""
import os
from uuid import UUID, uuid4
from typing import Annotated
from fastapi import FastAPI, Header, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel, ConfigDict, Field
import psycopg

app = FastAPI(title="Tenant isolation teaching fixture")
IDENTITIES = {"Bearer demo-alice": "alice", "Bearer demo-bob": "bob"}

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
    id: UUID
    name: str

def failure(status, code, message, field=None, headers=None):
    request_id = str(uuid4())
    return JSONResponse(status_code=status, headers={**(headers or {}), "X-Request-ID": request_id},
        content=ErrorResponse(error=ErrorDetail(code=code,message=message,field=field),request_id=request_id).model_dump())

@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    code, msg = {401:("unauthorized","Authentication required"),403:("forbidden","Access denied"),404:("not_found","Resource not found"),405:("method_not_allowed","Method not allowed")}.get(exc.status_code,("http_error","Request failed"))
    return failure(exc.status_code,code,msg,headers=exc.headers)

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    loc = exc.errors()[0].get("loc", ()) if exc.errors() else ()
    return failure(422,"validation_error","Invalid input",str(loc[-1]) if len(loc)>1 else None)

@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception):
    return failure(500,"internal_error","Unexpected error")

def authorize(db, authorization, tenant):
    subject = IDENTITIES.get(authorization)
    if subject is None:
        raise HTTPException(401, headers={"WWW-Authenticate":"Bearer"})
    # Lock membership for the short transaction, so concurrent revocation serializes.
    row = db.execute("SELECT active FROM memberships WHERE subject=%s AND tenant=%s FOR SHARE",(subject,tenant)).fetchone()
    if not row or not row[0]:
        raise HTTPException(403)

Tenant = Annotated[UUID, Header(alias="X-Tenant-ID")]
Auth = Annotated[str | None, Header(alias="Authorization")]
ERRORS = {401:{"model":ErrorResponse},403:{"model":ErrorResponse},404:{"model":ErrorResponse},422:{"model":ErrorResponse},500:{"model":ErrorResponse}}

@app.get("/api/v1/items", response_model=list[Item], responses=ERRORS)
def list_items(tenant: Tenant, authorization: Auth=None):
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        authorize(db, authorization, tenant)
        rows = db.execute("SELECT id,name FROM items WHERE tenant=%s ORDER BY id LIMIT 100",(tenant,)).fetchall()
        return [Item(id=id,name=name) for id,name in rows]

@app.post("/api/v1/items", response_model=Item, status_code=201, responses=ERRORS)
def create_item(data: ItemCreate, tenant: Tenant, authorization: Auth=None):
    item = Item(id=uuid4(),name=data.name)
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        authorize(db,authorization,tenant)
        db.execute("INSERT INTO items(id,tenant,name) VALUES (%s,%s,%s)",(item.id,tenant,item.name))
    return item

@app.get("/api/v1/items/{item_id}", response_model=Item, responses=ERRORS)
def get_item(item_id: UUID, tenant: Tenant, authorization: Auth=None):
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        authorize(db,authorization,tenant)
        row = db.execute("SELECT id,name FROM items WHERE tenant=%s AND id=%s",(tenant,item_id)).fetchone()
        if row is None:
            raise HTTPException(404)
        return Item(id=row[0],name=row[1])
