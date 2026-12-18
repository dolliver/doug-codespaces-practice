from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_session
from app.schemas.documents import DocumentIn, DocumentOut, VersionIn, VersionOut
from app.services import document_service

router = APIRouter(tags=["documents"])


# Registers a new document on a matter from a DocumentIn body; responds 201.
# Thin HTTP wrapper around document_service.create_document.
@router.post("/matters/{matter_id}/documents", response_model=DocumentOut, status_code=201)
def create_document(matter_id: int, body: DocumentIn, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    return document_service.create_document(session, current, matter_id, body)


# Lists the documents filed under one matter.
# Delegates to document_service.list_documents with the current user and matter id.
@router.get("/matters/{matter_id}/documents", response_model=list[DocumentOut])
def list_documents(matter_id: int, current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    return document_service.list_documents(session, current, matter_id)


# Fetches a single document by id.
# Delegates to document_service.get_document, which does the lookup for the current user.
@router.get("/documents/{document_id}", response_model=DocumentOut)
def get_document(document_id: int, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    return document_service.get_document(session, current, document_id)


# Adds a new version to an existing document; responds 201 with the created version.
# Versions are separate rows, so this is a POST on a sub-resource handled by document_service.
@router.post("/documents/{document_id}/versions", response_model=VersionOut, status_code=201)
def add_version(document_id: int, body: VersionIn, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return document_service.add_version(session, current, document_id, body)


# Deletes a document through document_service.delete_document.
# Returns nothing on purpose: the route is declared with a 204 No Content status.
@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    document_service.delete_document(session, current, document_id)
