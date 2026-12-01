
import api from './api'

export interface Document {
  id: string
  tenant_id: string
  uploaded_by_id: string | null
  filename: string
  content_type: string
  file_size: number
  status: string
  created_at: string
}

function getTenantId(): string {
  const tenantId = localStorage.getItem('tenant_id')

  if (!tenantId) {
    throw new Error('Workspace information is missing. Please log in again.')
  }

  return tenantId
}

export const documentService = {
  async upload(file: File): Promise<Document> {
    const tenantId = getTenantId()
    const formData = new FormData()

    formData.append('file', file)

    const response = await api.post<Document>(
      `/tenants/${tenantId}/documents/`,
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        timeout: 120000,
      },
    )

    return response.data
  },

  async list(): Promise<Document[]> {
    const tenantId = getTenantId()

    const response = await api.get<Document[]>(
      `/tenants/${tenantId}/documents/`,
    )

    return response.data
  },

  async get(documentId: string): Promise<Document> {
    const tenantId = getTenantId()

    const response = await api.get<Document>(
      `/tenants/${tenantId}/documents/${documentId}`,
    )

    return response.data
  },

  async delete(documentId: string): Promise<void> {
    const tenantId = getTenantId()

    await api.delete(
      `/tenants/${tenantId}/documents/${documentId}`,
    )
  },
}
