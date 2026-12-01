
import re
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from backend.app.models.tenant import Tenant
from backend.app.models.user import User
from backend.app.schemas.auth import (
    AuthResponse,
    AuthUserResponse,
    LoginRequest,
    RegisterRequest,
)


class DuplicateEmailError(Exception):
    """Raised when an account with the email already exists."""


class InvalidCredentialsError(Exception):
    """Raised when login credentials are invalid."""


def create_organization_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or f"organization-{uuid.uuid4().hex[:8]}"


def register_organization(
    db: Session,
    registration: RegisterRequest,
) -> AuthResponse:
    email = str(registration.email).strip().lower()

    existing_user = db.execute(
        select(User).where(User.email == email)
    ).scalar_one_or_none()

    if existing_user:
        raise DuplicateEmailError(
            "An account with this email already exists."
        )

    base_slug = create_organization_slug(
        registration.organization_name
    )
    slug = base_slug
    suffix = 1

    while db.execute(
        select(Tenant.id).where(Tenant.slug == slug)
    ).scalar_one_or_none():
        slug = f"{base_slug}-{suffix}"
        suffix += 1

    tenant = Tenant(
        name=registration.organization_name.strip(),
        slug=slug,
    )

    try:
        db.add(tenant)
        db.flush()

        user = User(
            tenant_id=tenant.id,
            email=email,
            full_name=registration.full_name.strip(),
            password_hash=hash_password(registration.password),
            role="admin",
        )

        db.add(user)
        db.flush()

        access_token = create_access_token(
            subject=str(user.id),
            tenant_id=str(tenant.id),
            role=user.role,
        )

        response = AuthResponse(
            access_token=access_token,
            user=AuthUserResponse(
                id=str(user.id),
                email=user.email,
                full_name=user.full_name,
                role=user.role,
            ),
            tenant_id=str(tenant.id),
        )

        db.commit()
        return response

    except IntegrityError:
        db.rollback()
        raise DuplicateEmailError(
            "The account or organization could not be created. "
            "Please retry with a different email."
        )


def login_user(
    db: Session,
    credentials: LoginRequest,
) -> AuthResponse:
    email = str(credentials.email).strip().lower()

    user = db.execute(
        select(User).where(User.email == email)
    ).scalars().first()

    if (
        user is None
        or user.password_hash is None
        or not verify_password(
            credentials.password,
            user.password_hash,
        )
    ):
        raise InvalidCredentialsError(
            "Invalid email or password."
        )

    access_token = create_access_token(
        subject=str(user.id),
        tenant_id=str(user.tenant_id),
        role=user.role,
    )

    return AuthResponse(
        access_token=access_token,
        user=AuthUserResponse(
            id=str(user.id),
            email=user.email,
            full_name=user.full_name,
            role=user.role,
        ),
        tenant_id=str(user.tenant_id),
    )
