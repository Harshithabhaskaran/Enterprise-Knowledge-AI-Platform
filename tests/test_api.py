
import re
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.document_chunk import DocumentChunk


raw_client = TestClient(app)

# Authentication data shared by the API and search tests.
AUTH_TOKENS = {}
AUTH_USER_IDS = {}
LAST_AUTH_TOKEN = None


class AuthenticatedTestClient:
    """Test client that automatically attaches the tenant's JWT."""

    def request(self, method, url, **kwargs):
        global LAST_AUTH_TOKEN

        headers = dict(kwargs.pop("headers", {}) or {})

        match = re.search(r"/tenants/([^/?]+)", url)

        if match:
            tenant_id = match.group(1)
            token = AUTH_TOKENS.get(
                tenant_id,
                LAST_AUTH_TOKEN,
            )

            if token:
                headers["Authorization"] = f"Bearer {token}"

        return raw_client.request(
            method,
            url,
            headers=headers,
            **kwargs,
        )

    def get(self, url, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url, **kwargs):
        return self.request("POST", url, **kwargs)

    def patch(self, url, **kwargs):
        return self.request("PATCH", url, **kwargs)

    def delete(self, url, **kwargs):
        return self.request("DELETE", url, **kwargs)


client = AuthenticatedTestClient()


# --------------------------------------------------
# Test helpers
# --------------------------------------------------

def create_test_tenant():
    global LAST_AUTH_TOKEN

    unique_id = uuid.uuid4().hex[:8]

    payload = {
        "organization_name": f"Test Organization {unique_id}",
        "full_name": "Test Administrator",
        "email": f"admin-{unique_id}@example.com",
        "password": "TestPassword123!",
    }

    response = raw_client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    assert response.status_code == 201, response.text

    data = response.json()

    tenant_id = data["tenant_id"]
    token = data["access_token"]
    admin_id = data["user"]["id"]

    AUTH_TOKENS[tenant_id] = token
    AUTH_USER_IDS[tenant_id] = admin_id
    LAST_AUTH_TOKEN = token

    return {
        "id": tenant_id,
        "name": payload["organization_name"],
        "slug": None,
        "_admin_user_id": admin_id,
    }


def create_test_user(tenant_id, email=None):
    unique_id = uuid.uuid4().hex[:8]

    payload = {
        "tenant_id": tenant_id,
        "email": email or f"user-{unique_id}@example.com",
        "full_name": "Test User",
        "role": "member",
    }

    return client.post(
        f"/api/v1/tenants/{tenant_id}/users/",
        json=payload,
    )


def upload_test_document(
    tenant_id,
    filename="sample.txt",
    content=b"Test enterprise knowledge document.",
    content_type="text/plain",
    uploaded_by_id=None,
):
    files = {
        "file": (filename, content, content_type),
    }

    data = {}

    if uploaded_by_id is not None:
        data["uploaded_by_id"] = uploaded_by_id

    return client.post(
        f"/api/v1/tenants/{tenant_id}/documents/",
        files=files,
        data=data,
    )


def cleanup_test_tenant(tenant_id):
    """Delete test documents and then the organization."""

    documents_response = client.get(
        f"/api/v1/tenants/{tenant_id}/documents/"
    )

    if documents_response.status_code == 200:
        for document in documents_response.json():
            client.delete(
                f"/api/v1/tenants/{tenant_id}/documents/"
                f"{document['id']}"
            )

    client.delete(f"/api/v1/tenants/{tenant_id}")

    AUTH_TOKENS.pop(tenant_id, None)
    AUTH_USER_IDS.pop(tenant_id, None)


# --------------------------------------------------
# Fixtures
# --------------------------------------------------

@pytest.fixture
def test_tenant():
    tenant = create_test_tenant()

    yield tenant

    cleanup_test_tenant(tenant["id"])


# --------------------------------------------------
# Application tests
# --------------------------------------------------

def test_root_endpoint():
    response = raw_client.get("/")

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Enterprise Knowledge AI Platform"
    assert data["version"]


def test_health_endpoint():
    response = raw_client.get("/api/v1/health")

    assert response.status_code == 200

    assert response.json()["status"] == "healthy"


def test_database_health_endpoint():
    response = raw_client.get("/api/v1/health/database")

    assert response.status_code == 200

    assert response.json()["status"] == "healthy"


def test_invalid_endpoint():
    response = raw_client.get("/invalid-endpoint")

    assert response.status_code == 404


# --------------------------------------------------
# User API tests
# --------------------------------------------------

def test_create_user(test_tenant):
    tenant_id = test_tenant["id"]

    response = create_test_user(tenant_id)

    assert response.status_code == 201

    data = response.json()

    assert data["tenant_id"] == tenant_id
    assert data["full_name"] == "Test User"
    assert data["role"] == "member"


def test_list_users_by_tenant(test_tenant):
    tenant_id = test_tenant["id"]

    create_response = create_test_user(tenant_id)
    assert create_response.status_code == 201

    response = client.get(
        f"/api/v1/tenants/{tenant_id}/users/"
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_get_user_by_id(test_tenant):
    tenant_id = test_tenant["id"]

    create_response = create_test_user(tenant_id)
    user_id = create_response.json()["id"]

    response = client.get(
        f"/api/v1/tenants/{tenant_id}/users/{user_id}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == user_id


def test_update_user(test_tenant):
    tenant_id = test_tenant["id"]

    create_response = create_test_user(tenant_id)
    user_id = create_response.json()["id"]

    response = client.patch(
        f"/api/v1/tenants/{tenant_id}/users/{user_id}",
        json={"full_name": "Updated User"},
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "Updated User"


def test_delete_user(test_tenant):
    tenant_id = test_tenant["id"]

    create_response = create_test_user(tenant_id)
    user_id = create_response.json()["id"]

    response = client.delete(
        f"/api/v1/tenants/{tenant_id}/users/{user_id}"
    )

    assert response.status_code == 204


def test_duplicate_email_rejected(test_tenant):
    tenant_id = test_tenant["id"]
    email = "duplicate@example.com"

    first_response = create_test_user(tenant_id, email)
    second_response = create_test_user(tenant_id, email)

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_invalid_user_role_rejected(test_tenant):
    tenant_id = test_tenant["id"]

    payload = {
        "tenant_id": tenant_id,
        "email": "invalid-role@example.com",
        "full_name": "Invalid Role",
        "role": "superadmin",
    }

    response = client.post(
        f"/api/v1/tenants/{tenant_id}/users/",
        json=payload,
    )

    assert response.status_code == 422


def test_user_creation_with_nonexistent_tenant(test_tenant):
    fake_tenant_id = str(uuid.uuid4())

    payload = {
        "tenant_id": fake_tenant_id,
        "email": "ghost@example.com",
        "full_name": "Ghost User",
        "role": "member",
    }

    response = client.post(
        f"/api/v1/tenants/{fake_tenant_id}/users/",
        json=payload,
    )

    assert response.status_code == 404


# --------------------------------------------------
# Document API tests
# --------------------------------------------------

def test_upload_document(test_tenant):
    tenant_id = test_tenant["id"]
    uploaded_content = b"Test enterprise knowledge document."

    response = upload_test_document(
        tenant_id,
        content=uploaded_content,
    )

    assert response.status_code == 201, response.text

    data = response.json()

    assert data["tenant_id"] == tenant_id
    assert data["filename"] == "sample.txt"
    assert data["content_type"] == "text/plain"
    assert data["file_size"] == len(uploaded_content)
    assert data["status"] == "completed"
    assert data["uploaded_by_id"] == test_tenant["_admin_user_id"]
    assert "id" in data
    assert "created_at" in data
    assert "storage_key" not in data

    with SessionLocal() as db:
        statement = (
            select(DocumentChunk)
            .where(
                DocumentChunk.document_id == uuid.UUID(data["id"]),
                DocumentChunk.tenant_id == uuid.UUID(tenant_id),
            )
            .order_by(DocumentChunk.chunk_index.asc())
        )

        chunks = list(
            db.execute(statement).scalars().all()
        )

        assert len(chunks) >= 1
        assert chunks[0].chunk_index == 0
        assert chunks[0].content == uploaded_content.decode("utf-8")


def test_list_documents_by_tenant(test_tenant):
    tenant_id = test_tenant["id"]

    upload_response = upload_test_document(tenant_id)
    assert upload_response.status_code == 201

    response = client.get(
        f"/api/v1/tenants/{tenant_id}/documents/"
    )

    assert response.status_code == 200

    documents = response.json()

    assert len(documents) == 1
    assert documents[0]["id"] == upload_response.json()["id"]


def test_get_document_by_id(test_tenant):
    tenant_id = test_tenant["id"]

    upload_response = upload_test_document(tenant_id)
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]

    response = client.get(
        f"/api/v1/tenants/{tenant_id}/documents/{document_id}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == document_id


def test_delete_document(test_tenant):
    tenant_id = test_tenant["id"]

    upload_response = upload_test_document(tenant_id)
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]

    response = client.delete(
        f"/api/v1/tenants/{tenant_id}/documents/{document_id}"
    )

    assert response.status_code == 204

    get_response = client.get(
        f"/api/v1/tenants/{tenant_id}/documents/{document_id}"
    )

    assert get_response.status_code == 404


def test_unsupported_document_format_rejected(test_tenant):
    tenant_id = test_tenant["id"]

    response = upload_test_document(
        tenant_id,
        filename="sample.exe",
        content=b"invalid executable",
        content_type="application/octet-stream",
    )

    assert response.status_code == 400


def test_invalid_document_content_rejected(test_tenant):
    tenant_id = test_tenant["id"]

    response = upload_test_document(
        tenant_id,
        filename="sample.pdf",
        content=b"This is not a PDF document.",
        content_type="application/pdf",
    )

    assert response.status_code == 400


def test_empty_document_rejected(test_tenant):
    tenant_id = test_tenant["id"]

    response = upload_test_document(
        tenant_id,
        content=b"",
    )

    assert response.status_code == 400


def test_oversized_document_rejected(test_tenant):
    tenant_id = test_tenant["id"]

    content = b"A" * (10 * 1024 * 1024 + 1)

    response = upload_test_document(
        tenant_id,
        content=content,
    )

    assert response.status_code == 400


def test_document_upload_uses_authenticated_user(test_tenant):
    tenant_id = test_tenant["id"]
    fake_user_id = str(uuid.uuid4())

    response = upload_test_document(
        tenant_id,
        uploaded_by_id=fake_user_id,
    )

    assert response.status_code == 201

    # The client-supplied uploader ID must never override the JWT identity.
    assert response.json()["uploaded_by_id"] == test_tenant["_admin_user_id"]


def test_document_upload_with_nonexistent_tenant(test_tenant):
    fake_tenant_id = str(uuid.uuid4())

    response = upload_test_document(fake_tenant_id)

    assert response.status_code == 404


def test_document_not_accessible_from_another_tenant(test_tenant):
    tenant_id = test_tenant["id"]

    upload_response = upload_test_document(tenant_id)
    assert upload_response.status_code == 201

    document_id = upload_response.json()["id"]

    another_tenant = create_test_tenant()
    another_tenant_id = another_tenant["id"]

    response = client.get(
        f"/api/v1/tenants/{another_tenant_id}/documents/{document_id}"
    )

    assert response.status_code == 404

    cleanup_test_tenant(another_tenant_id)


def test_document_not_found(test_tenant):
    tenant_id = test_tenant["id"]
    fake_document_id = str(uuid.uuid4())

    response = client.get(
        f"/api/v1/tenants/{tenant_id}/documents/{fake_document_id}"
    )

    assert response.status_code == 404


# --------------------------------------------------
# Authentication tests
# --------------------------------------------------

def test_registration_creates_organization_and_admin():
    unique_id = uuid.uuid4().hex[:8]

    response = raw_client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Registration Test {unique_id}",
            "full_name": "Registration Admin",
            "email": f"registration-{unique_id}@example.com",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["access_token"]
    assert data["token_type"] == "bearer"
    assert data["tenant_id"]
    assert data["user"]["role"] == "admin"

    tenant_id = data["tenant_id"]
    AUTH_TOKENS[tenant_id] = data["access_token"]
    AUTH_USER_IDS[tenant_id] = data["user"]["id"]

    cleanup_test_tenant(tenant_id)


def test_duplicate_registration_email_rejected():
    unique_id = uuid.uuid4().hex[:8]
    email = f"duplicate-registration-{unique_id}@example.com"

    payload = {
        "organization_name": f"Duplicate Test {unique_id}",
        "full_name": "Registration Admin",
        "email": email,
        "password": "TestPassword123!",
    }

    first_response = raw_client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    assert first_response.status_code == 201

    second_payload = {
        **payload,
        "organization_name": f"Another Organization {unique_id}",
    }

    second_response = raw_client.post(
        "/api/v1/auth/register",
        json=second_payload,
    )

    assert second_response.status_code == 409

    tenant_id = first_response.json()["tenant_id"]
    AUTH_TOKENS[tenant_id] = first_response.json()["access_token"]
    AUTH_USER_IDS[tenant_id] = first_response.json()["user"]["id"]

    cleanup_test_tenant(tenant_id)


def test_login_with_valid_credentials():
    unique_id = uuid.uuid4().hex[:8]

    registration = raw_client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Login Test {unique_id}",
            "full_name": "Login Admin",
            "email": f"login-{unique_id}@example.com",
            "password": "TestPassword123!",
        },
    )

    assert registration.status_code == 201

    data = registration.json()

    login = raw_client.post(
        "/api/v1/auth/login",
        json={
            "email": f"login-{unique_id}@example.com",
            "password": "TestPassword123!",
        },
    )

    assert login.status_code == 200
    assert login.json()["access_token"]
    assert login.json()["user"]["id"] == data["user"]["id"]

    tenant_id = data["tenant_id"]
    AUTH_TOKENS[tenant_id] = data["access_token"]
    AUTH_USER_IDS[tenant_id] = data["user"]["id"]

    cleanup_test_tenant(tenant_id)


def test_login_with_invalid_password():
    unique_id = uuid.uuid4().hex[:8]

    registration = raw_client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": f"Invalid Login Test {unique_id}",
            "full_name": "Login Admin",
            "email": f"invalid-login-{unique_id}@example.com",
            "password": "TestPassword123!",
        },
    )

    assert registration.status_code == 201

    response = raw_client.post(
        "/api/v1/auth/login",
        json={
            "email": f"invalid-login-{unique_id}@example.com",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401

    data = registration.json()
    tenant_id = data["tenant_id"]
    AUTH_TOKENS[tenant_id] = data["access_token"]
    AUTH_USER_IDS[tenant_id] = data["user"]["id"]

    cleanup_test_tenant(tenant_id)


def test_protected_document_endpoint_rejects_missing_token(test_tenant):
    response = raw_client.get(
        f"/api/v1/tenants/{test_tenant['id']}/documents/"
    )

    assert response.status_code == 401


def test_protected_chat_endpoint_rejects_missing_token(test_tenant):
    response = raw_client.post(
        f"/api/v1/tenants/{test_tenant['id']}/chat/",
        json={"query": "What information is available?"},
    )

    assert response.status_code == 401
