import os
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import UserContext, require_roles
from .database import get_db, init_db
from .models import Document


MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
ALLOWED_TYPES = {
    ".pdf": {"application/pdf", "application/octet-stream"},
    ".txt": {"text/plain", "application/octet-stream"},
}

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="SecureAccess API",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    owner_id: str
    created_at: datetime


@app.get("/health", include_in_schema=False)
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/documents", response_model=list[DocumentSummary])
def list_documents(
    _user: Annotated[
        UserContext, Depends(require_roles("Viewer", "Editor", "Admin"))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> list[Document]:
    return list(db.scalars(select(Document).order_by(Document.created_at.desc())).all())


@app.get("/api/documents/{document_id}")
def get_document(
    document_id: int,
    _user: Annotated[
        UserContext, Depends(require_roles("Viewer", "Editor", "Admin"))
    ],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    suffix = Path(document.filename).suffix.lower()
    media_type = "application/pdf" if suffix == ".pdf" else "text/plain; charset=utf-8"
    encoded_name = quote(document.filename, safe="")
    return Response(
        content=document.content,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded_name}"},
    )


@app.post("/api/documents", response_model=DocumentSummary, status_code=201)
async def upload_document(
    user: Annotated[UserContext, Depends(require_roles("Editor", "Admin"))],
    db: Annotated[Session, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
) -> Document:
    filename = Path(file.filename or "").name
    suffix = Path(filename).suffix.lower()
    if not filename or filename in {".", ".."} or suffix not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="Only PDF and TXT files are allowed")
    if (file.content_type or "application/octet-stream") not in ALLOWED_TYPES[suffix]:
        raise HTTPException(status_code=415, detail="File type does not match its extension")

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds the {MAX_UPLOAD_BYTES}-byte limit",
        )
    if suffix == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The file is not a valid PDF")

    document = Document(filename=filename, content=content, owner_id=user.subject)
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
