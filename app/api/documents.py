from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_session
from app.schemas.documents import DocumentIn, DocumentOut, VersionIn, VersionOut
from app.services import document_service

router = APIRouter(tags=["documents"])


@router.post("/matters/{matter_id}/documents", response_model=DocumentOut, status_code=201)
def create_document(matter_id: int, body: DocumentIn, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    return document_service.create_document(session, current, matter_id, body)


@router.get("/matters/{matter_id}/documents", response_model=list[DocumentOut])
def list_documents(matter_id: int, current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    return document_service.list_documents(session, current, matter_id)


@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: int, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    return document_service.get_document(session, current, document_id)


@router.post("/documents/{document_id}/versions", response_model=VersionOut, status_code=201)
def add_version(document_id: int, body: VersionIn, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return document_service.add_version(session, current, document_id, body)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    document_service.delete_document(session, current, document_id)
