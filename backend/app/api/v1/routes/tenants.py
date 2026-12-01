
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.api.dependencies import require_admin
from backend.app.db.session import get_db
from backend.app.models.user import User
from backend.app.schemas.tenant import TenantResponse, TenantUpdate
from backend.app.services.tenant_service import (
    delete_tenant,
    get_tenant_by_id,
    update_tenant,
)


router = APIRouter(
    prefix="/tenants",
    tags=["Tenants"],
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


@router.get(
    "/{tenant_id}",
    response_model=TenantResponse,
)
def get_tenant_endpoint(
    tenant_id: UUID,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    validate_admin_tenant_access(tenant_id, current_user)

    tenant = get_tenant_by_id(db, tenant_id)

    if tenant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found.",
        )

    return tenant


@router.patch(
    "/{tenant_id}",
    response_model=TenantResponse,
)
def update_tenant_endpoint(
    tenant_id: UUID,
    tenant_data: TenantUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    validate_admin_tenant_access(tenant_id, current_user)

    try:
        tenant = update_tenant(db, tenant_id, tenant_data)

        if tenant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Tenant not found.",
            )

        return tenant

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A tenant with this slug already exists.",
        ) from exc


@router.delete(
    "/{tenant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_tenant_endpoint(
    tenant_id: UUID,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    validate_admin_tenant_access(tenant_id, current_user)

    deleted = delete_tenant(db, tenant_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found.",
        )

    return None
