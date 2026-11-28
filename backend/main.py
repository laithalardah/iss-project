"""FastAPI routes for the SecureAccess document portal."""

import os
from pathlib import Path
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from .auth import can_upload_documents, can_view_documents
from .database import create_tables, get_db
from .models import Document


app = FastAPI(title="SecureAccess API")

MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", 5 * 1024 * 1024))
ALLOWED_EXTENSIONS = [".pdf", ".txt"]

# Docker waits for MySQL first. This creates the table when FastAPI starts.
create_tables()


def document_as_json(document):
    """Convert a database Document object into JSON-friendly data."""
    return {
        "id": document.id,
        "filename": document.filename,
        "owner_id": document.owner_id,
        "created_at": document.created_at.isoformat(),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/documents")
def list_documents(
    user=Depends(can_view_documents),
    db: Session = Depends(get_db),
):
    # FastAPI calls can_view_documents before running this function.
    documents = db.query(Document).order_by(Document.created_at.desc()).all()

    result = []
    for document in documents:
        result.append(document_as_json(document))

    return result


@app.get("/api/documents/{document_id}")
def download_document(
    document_id: int,
    user=Depends(can_view_documents),
    db: Session = Depends(get_db),
):
    document = db.query(Document).filter(Document.id == document_id).first()

    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    extension = os.path.splitext(document.filename)[1].lower()

    if extension == ".pdf":
        content_type = "application/pdf"
    else:
        content_type = "text/plain; charset=utf-8"

    safe_filename = quote(document.filename)

    return Response(
        content=document.content,
        media_type=content_type,
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + safe_filename
        },
    )


@app.post("/api/documents", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    user=Depends(can_upload_documents),
    db: Session = Depends(get_db),
):
    # basename removes any directory sent as part of the uploaded filename.
    filename = os.path.basename(file.filename or "")
    extension = os.path.splitext(filename)[1].lower()

    if filename == "" or extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=415, detail="Only PDF and TXT files are allowed")

    # Read one extra byte so we can detect files larger than the limit.
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()

    if len(content) == 0:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")

    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="The uploaded file is too large")

    # A real PDF file starts with these five bytes.
    if extension == ".pdf" and not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=415, detail="The file is not a valid PDF")

    # TXT files must contain normal UTF-8 text, not renamed binary data.
    if extension == ".txt":
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            raise HTTPException(status_code=415, detail="The file is not valid UTF-8 text")

    document = Document(
        filename=filename,
        content=content,
        owner_id=user["id"],
    )

    db.add(document)
    db.commit()
    db.refresh(document)

    return document_as_json(document)


# FastAPI serves the frontend. Keep this mount after the API routes.
frontend_folder = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=frontend_folder, html=True), name="frontend")
