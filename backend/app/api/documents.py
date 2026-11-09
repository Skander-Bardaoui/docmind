from __future__ import annotations

import logging
import shutil
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.db.models import Document, DocumentStatus, User
from app.db.session import get_session
from app.schemas.document import DocumentRead
from app.services.ingestion.pipeline import document_file_path, index_document

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])

ALLOWED_MIME_TYPES: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".txt": {"text/plain"},
    ".md": {"text/markdown", "text/plain"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    },
    ".pptx": {
        "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    },
}
GENERIC_MIME_TYPES = {"", "application/octet-stream"}
MAX_FILENAME_LENGTH = 255
READ_CHUNK_SIZE = 1024 * 1024


def _validate_upload(upload: UploadFile) -> tuple[str, str]:
    filename = Path(upload.filename or "").name
    if not filename or filename in {".", ".."}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A filename is required.",
        )
    if len(filename) > MAX_FILENAME_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Filename exceeds {MAX_FILENAME_LENGTH} characters.",
        )

    suffix = Path(filename).suffix.lower()
    allowed_types = ALLOWED_MIME_TYPES.get(suffix)
    if allowed_types is None:
        allowed = ", ".join(sorted(ALLOWED_MIME_TYPES))
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported extension '{suffix or '(none)'}'. Allowed: {allowed}.",
        )

    content_type = (upload.content_type or "").split(";")[0].strip().lower()
    if content_type not in GENERIC_MIME_TYPES and content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Content type '{content_type}' does not match extension '{suffix}'.",
        )
    return filename, content_type or "application/octet-stream"


async def _save_upload(upload: UploadFile, destination: Path) -> int:
    max_bytes = settings.max_upload_mb * 1024 * 1024
    size = 0
    with destination.open("wb") as buffer:
        while chunk := await upload.read(READ_CHUNK_SIZE):
            size += len(chunk)
            if size > max_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail=f"File exceeds the {settings.max_upload_mb} MB limit.",
                )
            buffer.write(chunk)
    if size == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    return size


@router.post("", response_model=DocumentRead, status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Document:
    """Store an upload in pending state and schedule its indexing."""
    filename, content_type = _validate_upload(file)

    document_id = uuid4()
    destination = document_file_path(document_id, filename)
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        size = await _save_upload(file, destination)
        document = Document(
            id=document_id,
            user_id=user.id,
            filename=filename,
            mime_type=content_type,
            size=size,
            status=DocumentStatus.PENDING,
        )
        session.add(document)
        await session.commit()
        await session.refresh(document)
    except Exception:
        shutil.rmtree(destination.parent, ignore_errors=True)
        raise
    finally:
        await file.close()

    background_tasks.add_task(index_document, document.id)
    logger.info(
        "document_id=%s user_id=%s uploaded filename=%s size=%d",
        document.id,
        user.id,
        filename,
        size,
    )
    return document


@router.get("", response_model=list[DocumentRead])
async def list_documents(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[Document]:
    """List the current user's documents, newest first."""
    result = await session.execute(
        select(Document)
        .where(Document.user_id == user.id)
        .order_by(Document.created_at.desc())
    )
    return list(result.scalars())


@router.get("/{document_id}", response_model=DocumentRead)
async def get_document(
    document_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Document:
    """Return one document owned by the current user."""
    document = await session.scalar(
        select(Document).where(
            Document.id == document_id, Document.user_id == user.id
        )
    )
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Document not found."
        )
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Delete the document row (chunks cascade) and its stored file."""
    document = await session.scalar(
        select(Document).where(
            Document.id == document_id, Document.user_id == user.id
        )
    )
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Document not found."
        )

    storage_dir = document_file_path(document.id, document.filename).parent
    await session.delete(document)
    await session.commit()
    shutil.rmtree(storage_dir, ignore_errors=True)
    logger.info("document_id=%s user_id=%s deleted", document_id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
