
import api from './api'

export interface RegisterRequest {
  organization_name: string
  full_name: string
  email: string
  password: string
}

export interface LoginRequest {
  email: string
  password: string
}

export interface AuthUser {
  id: string
  email: string
  full_name: string
  role: string
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: AuthUser
  tenant_id: string
}

export const authService = {
  async register(data: RegisterRequest): Promise<AuthResponse> {
    const response = await api.post<AuthResponse>(
      '/auth/register',
      data,
    )

    return response.data
  },

  async login(data: LoginRequest): Promise<AuthResponse> {
    const response = await api.post<AuthResponse>(
      '/auth/login',
      data,
    )

    return response.data
  },

  saveSession(data: AuthResponse): void {
    localStorage.setItem('access_token', data.access_token)
    localStorage.setItem('auth_user', JSON.stringify(data.user))
    localStorage.setItem('tenant_id', data.tenant_id)
  },

  getUser(): AuthUser | null {
    const storedUser = localStorage.getItem('auth_user')

    if (!storedUser) {
      return null
    }

    try {
      return JSON.parse(storedUser) as AuthUser
    } catch {
      return null
    }
  },

  logout(): void {
    localStorage.removeItem('access_token')
    localStorage.removeItem('auth_user')
    localStorage.removeItem('tenant_id')
  },

  isAuthenticated(): boolean {
    return Boolean(localStorage.getItem('access_token'))
  },
}
