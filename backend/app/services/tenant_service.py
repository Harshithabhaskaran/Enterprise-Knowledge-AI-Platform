
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.tenant import Tenant
from backend.app.schemas.tenant import TenantCreate, TenantUpdate


def create_tenant(db: Session, tenant_data: TenantCreate) -> Tenant:
    existing_tenant = db.execute(
        select(Tenant).where(Tenant.slug == tenant_data.slug)
    ).scalar_one_or_none()

    if existing_tenant:
        raise ValueError("A tenant with this slug already exists.")

    tenant = Tenant(
        name=tenant_data.name,
        slug=tenant_data.slug,
    )

    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    return tenant


def get_tenants(db: Session) -> list[Tenant]:
    statement = select(Tenant).order_by(Tenant.created_at.desc())

    return list(db.execute(statement).scalars().all())


def get_tenant_by_id(db: Session, tenant_id: UUID) -> Tenant | None:
    return db.get(Tenant, tenant_id)


def update_tenant(
    db: Session,
    tenant_id: UUID,
    tenant_data: TenantUpdate,
) -> Tenant | None:
    tenant = get_tenant_by_id(db, tenant_id)

    if tenant is None:
        return None

    update_data = tenant_data.model_dump(exclude_unset=True)

    if not update_data:
        raise ValueError("Provide at least one field to update.")

    if any(value is None for value in update_data.values()):
        raise ValueError("Tenant fields cannot be null.")

    if "slug" in update_data:
        existing_tenant = db.execute(
            select(Tenant).where(
                Tenant.slug == update_data["slug"],
                Tenant.id != tenant_id,
            )
        ).scalar_one_or_none()

        if existing_tenant:
            raise ValueError("A tenant with this slug already exists.")

    for field, value in update_data.items():
        setattr(tenant, field, value)

    db.commit()
    db.refresh(tenant)

    return tenant


def delete_tenant(db: Session, tenant_id: UUID) -> bool:
    tenant = get_tenant_by_id(db, tenant_id)

    if tenant is None:
        return False

    db.delete(tenant)
    db.commit()

    return True
