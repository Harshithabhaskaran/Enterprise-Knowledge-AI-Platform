
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.app.main import app
from backend.app.db.session import SessionLocal
from backend.app.models.document_chunk import DocumentChunk


client = TestClient(app)


# --------------------------------------------------
# Test helpers
# --------------------------------------------------

def create_test_tenant():
    unique_id = uuid.uuid4().hex[:8]

    payload = {
        "name": f"Test Tenant {unique_id}",
        "slug": f"test-tenant-{unique_id}",
    }

    response = client.post("/api/v1/tenants/", json=payload)

    assert response.status_code == 201

    return response.json()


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


# --------------------------------------------------
# Fixtures
# --------------------------------------------------

@pytest.fixture
def test_tenant():
    tenant = create_test_tenant()
    tenant_id = tenant["id"]

    yield tenant

    # Clean up documents and their stored files.
    documents_response = client.get(
        f"/api/v1/tenants/{tenant_id}/documents/"
    )

    if documents_response.status_code == 200:
        for document in documents_response.json():
            client.delete(
                f"/api/v1/tenants/{tenant_id}/documents/"
                f"{document['id']}"
            )

    # Clean up users belonging to this test tenant.
    users_response = client.get(
        f"/api/v1/tenants/{tenant_id}/users/"
    )

    if users_response.status_code == 200:
        for user in users_response.json():
            client.delete(
                f"/api/v1/tenants/{tenant_id}/users/{user['id']}"
            )

    # Clean up the test tenant.
    client.delete(f"/api/v1/tenants/{tenant_id}")


# --------------------------------------------------
# Existing application tests
# --------------------------------------------------

def test_root_endpoint():
    response = client.get("/")

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Enterprise Knowledge AI Platform"
    assert data["version"]


def test_health_endpoint():
    response = client.get("/api/v1/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"


def test_database_health_endpoint():
    response = client.get("/api/v1/health/database")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"


def test_invalid_endpoint():
    response = client.get("/invalid-endpoint")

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

    create_test_user(tenant_id)

    response = client.get(
        f"/api/v1/tenants/{tenant_id}/users/"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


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


def test_user_creation_with_nonexistent_tenant():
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

    assert response.status_code == 201

    data = response.json()

    assert data["tenant_id"] == tenant_id
    assert data["filename"] == "sample.txt"
    assert data["content_type"] == "text/plain"
    assert data["file_size"] == len(uploaded_content)
    assert data["status"] == "completed"
    assert data["uploaded_by_id"] is None
    assert "id" in data
    assert "created_at" in data
    assert "storage_key" not in data

    # Verify that processed chunks were saved in PostgreSQL.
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


def test_document_upload_with_invalid_uploader_rejected(test_tenant):
    tenant_id = test_tenant["id"]
    fake_user_id = str(uuid.uuid4())

    response = upload_test_document(
        tenant_id,
        uploaded_by_id=fake_user_id,
    )

    assert response.status_code == 400


def test_document_upload_with_nonexistent_tenant():
    fake_tenant_id = str(uuid.uuid4())

    response = upload_test_document(fake_tenant_id)

    assert response.status_code == 404


def test_document_not_accessible_from_another_tenant(
    test_tenant,
):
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

    client.delete(
        f"/api/v1/tenants/{another_tenant_id}"
    )


def test_document_not_found(test_tenant):
    tenant_id = test_tenant["id"]
    fake_document_id = str(uuid.uuid4())

    response = client.get(
        f"/api/v1/tenants/{tenant_id}/documents/{fake_document_id}"
    )

    assert response.status_code == 404
