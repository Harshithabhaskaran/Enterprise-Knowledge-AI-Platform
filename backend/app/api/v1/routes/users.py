
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.api.dependencies import require_admin
from backend.app.db.session import get_db
from backend.app.models.user import User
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


def validate_admin_tenant_access(
    tenant_id: UUID,
    current_user: User,
):
    if current_user.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found.",
        )


@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user_endpoint(
    tenant_id: UUID,
    user_data: UserCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    validate_admin_tenant_access(tenant_id, current_user)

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
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    validate_admin_tenant_access(tenant_id, current_user)
    return get_users_by_tenant(db, tenant_id)


@router.get(
    "/{user_id}",
    response_model=UserResponse,
)
def get_user_endpoint(
    tenant_id: UUID,
    user_id: UUID,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    validate_admin_tenant_access(tenant_id, current_user)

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
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    validate_admin_tenant_access(tenant_id, current_user)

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
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    validate_admin_tenant_access(tenant_id, current_user)

    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own administrator account.",
        )

    deleted = delete_user(db, tenant_id, user_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    return None
