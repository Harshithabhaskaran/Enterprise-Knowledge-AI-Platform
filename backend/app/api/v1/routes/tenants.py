
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.schemas.tenant import (
    TenantCreate,
    TenantResponse,
    TenantUpdate,
)
from backend.app.services.tenant_service import (
    create_tenant,
    delete_tenant,
    get_tenants,
    get_tenant_by_id,
    update_tenant,
)


router = APIRouter(
    prefix="/tenants",
    tags=["Tenants"],
)


@router.post(
    "/",
    response_model=TenantResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_tenant_endpoint(
    tenant_data: TenantCreate,
    db: Session = Depends(get_db),
):
    try:
        return create_tenant(db, tenant_data)

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A tenant with this slug already exists.",
        ) from exc


@router.get(
    "/",
    response_model=list[TenantResponse],
)
def list_tenants_endpoint(
    db: Session = Depends(get_db),
):
    return get_tenants(db)


@router.get(
    "/{tenant_id}",
    response_model=TenantResponse,
)
def get_tenant_endpoint(
    tenant_id: UUID,
    db: Session = Depends(get_db),
):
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
    db: Session = Depends(get_db),
):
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
    db: Session = Depends(get_db),
):
    deleted = delete_tenant(db, tenant_id)

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found.",
        )

    return None
