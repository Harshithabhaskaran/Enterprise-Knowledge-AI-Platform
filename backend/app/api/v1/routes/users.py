
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.schemas.user import UserCreate, UserResponse, UserUpdate
from backend.app.services.user_service import (
    DuplicateUserError,
    TenantNotFoundError,
    create_user,
    delete_user,
    get_user_by_id,
    get_users_by_tenant,
    update_user,
)


router = APIRouter(
    prefix="/tenants/{tenant_id}/users",
    tags=["Users"],
)


@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user_endpoint(
    tenant_id: UUID,
    user_data: UserCreate,
    db: Session = Depends(get_db),
):
    if user_data.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tenant ID in the URL and request body must match.",
        )

    try:
        return create_user(db, user_data)

    except TenantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except DuplicateUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists in this tenant.",
        ) from exc


@router.get(
    "/",
    response_model=list[UserResponse],
)
def list_users_endpoint(
    tenant_id: UUID,
    db: Session = Depends(get_db),
):
    users = get_users_by_tenant(db, tenant_id)
    return users


@router.get(
    "/{user_id}",
    response_model=UserResponse,
)
def get_user_endpoint(
    tenant_id: UUID,
    user_id: UUID,
    db: Session = Depends(get_db),
):
    user = get_user_by_id(db, tenant_id, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    return user


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
)
def update_user_endpoint(
    tenant_id: UUID,
    user_id: UUID,
    user_data: UserUpdate,
    db: Session = Depends(get_db),
):
    try:
        user = update_user(db, tenant_id, user_id, user_data)

        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )

        return user

    except DuplicateUserError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists in this tenant.",
        ) from exc


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_user_endpoint(
    tenant_id: UUID,
    user_id: UUID,
    db: Session = Depends(get_db),
):
    deleted = delete_user(db, tenant_id, user_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    return None
