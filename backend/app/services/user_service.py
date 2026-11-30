
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.user import User
from backend.app.models.tenant import Tenant
from backend.app.schemas.user import UserCreate, UserUpdate


class TenantNotFoundError(Exception):
    """Raised when the requested tenant does not exist."""


class DuplicateUserError(Exception):
    """Raised when a user email already exists within a tenant."""


def create_user(db: Session, user_data: UserCreate) -> User:
    tenant = db.get(Tenant, user_data.tenant_id)

    if tenant is None:
        raise TenantNotFoundError("Tenant not found.")

    existing_user = db.execute(
        select(User).where(
            User.tenant_id == user_data.tenant_id,
            User.email == user_data.email,
        )
    ).scalar_one_or_none()

    if existing_user:
        raise DuplicateUserError(
            "A user with this email already exists in this tenant."
        )

    user = User(
        tenant_id=user_data.tenant_id,
        email=user_data.email,
        full_name=user_data.full_name,
        role=user_data.role,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user


def get_users_by_tenant(db: Session, tenant_id: UUID) -> list[User]:
    statement = (
        select(User)
        .where(User.tenant_id == tenant_id)
        .order_by(User.created_at.desc())
    )

    return list(db.execute(statement).scalars().all())


def get_user_by_id(
    db: Session,
    tenant_id: UUID,
    user_id: UUID,
) -> User | None:
    statement = select(User).where(
        User.id == user_id,
        User.tenant_id == tenant_id,
    )

    return db.execute(statement).scalar_one_or_none()


def update_user(
    db: Session,
    tenant_id: UUID,
    user_id: UUID,
    user_data: UserUpdate,
) -> User | None:
    user = get_user_by_id(db, tenant_id, user_id)

    if user is None:
        return None

    update_data = user_data.model_dump(exclude_unset=True)

    if not update_data:
        raise ValueError("Provide at least one field to update.")

    if any(value is None for value in update_data.values()):
        raise ValueError("User fields cannot be null.")

    if "email" in update_data:
        existing_user = db.execute(
            select(User).where(
                User.tenant_id == tenant_id,
                User.email == update_data["email"],
                User.id != user_id,
            )
        ).scalar_one_or_none()

        if existing_user:
            raise DuplicateUserError(
                "A user with this email already exists in this tenant."
            )

    for field, value in update_data.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)

    return user


def delete_user(
    db: Session,
    tenant_id: UUID,
    user_id: UUID,
) -> bool:
    user = get_user_by_id(db, tenant_id, user_id)

    if user is None:
        return False

    db.delete(user)
    db.commit()

    return True
