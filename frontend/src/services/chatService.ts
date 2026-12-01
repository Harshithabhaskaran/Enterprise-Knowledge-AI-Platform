
import api from './api'

export interface ChatRequest {
  query: string
  limit?: number
  document_id?: string | null
}

export interface ChatCitation {
  citation_id: number
  document_id: string
  filename: string
  chunk_id: string
  chunk_index: number
  retrieval_sources: string[]
}

export interface ChatResponse {
  answer: string
  citations: ChatCitation[]
}

export const chatService = {
  async ask(
    query: string,
    limit: number = 5,
    documentId?: string | null,
  ): Promise<ChatResponse> {
    const tenantId = localStorage.getItem('tenant_id')

    if (!tenantId) {
      throw new Error(
        'Workspace information is missing. Please log in again.',
      )
    }

    const request: ChatRequest = {
      query,
      limit,
      ...(documentId ? { document_id: documentId } : {}),
    }

    const response = await api.post<ChatResponse>(
      `/tenants/${tenantId}/chat/`,
      request,
      {
        timeout: 90000,
      },
    )

    return response.data
  },
}
