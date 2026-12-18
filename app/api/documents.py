"""Document endpoints: matter documents and their versions (metadata; bytes live in object storage)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_session
from app.schemas.documents import DocumentIn, DocumentOut, VersionIn, VersionOut
from app.services import document_service

router = APIRouter(tags=["documents"])


@router.post("/matters/{matter_id}/documents", response_model=DocumentOut, status_code=201)
def create_document(matter_id: int, body: DocumentIn, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    """POST /matters/{matter_id}/documents: register a document and its first version on a matter.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    document_service.create_document.
    """
    return document_service.create_document(session, current, matter_id, body)


@router.get("/matters/{matter_id}/documents", response_model=list[DocumentOut])
def list_documents(matter_id: int, current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    """GET /matters/{matter_id}/documents: list a matter's documents.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    document_service.list_documents.
    """
    return document_service.list_documents(session, current, matter_id)


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: int, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    """GET /documents/{document_id}: fetch one document's metadata and versions.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    document_service.get_document.
    """
    return document_service.get_document(session, current, document_id)


@router.post("/documents/{document_id}/versions", response_model=VersionOut, status_code=201)
def add_version(document_id: int, body: VersionIn, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    """POST /documents/{document_id}/versions: add a new version; older versions are kept.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    document_service.add_version.
    """
    return document_service.add_version(session, current, document_id, body)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    """DELETE /documents/{document_id}: delete a document; returns 204.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    document_service.delete_document.
    """
    document_service.delete_document(session, current, document_id)
