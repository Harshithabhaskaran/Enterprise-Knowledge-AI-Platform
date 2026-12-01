
import {
  useState,
  type ReactNode,
} from 'react'

import {
  authService,
  type AuthUser,
  type LoginRequest,
  type RegisterRequest,
} from '../services/authService'

import { AuthContext } from './auth-context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(() =>
    authService.getUser(),
  )

  const [isLoading] = useState(false)

  const isAuthenticated =
    Boolean(user) && authService.isAuthenticated()

  const login = async (data: LoginRequest): Promise<void> => {
    const response = await authService.login(data)

    authService.saveSession(response)
    setUser(response.user)
  }

  const register = async (data: RegisterRequest): Promise<void> => {
    const response = await authService.register(data)

    authService.saveSession(response)
    setUser(response.user)
  }

  const logout = (): void => {
    authService.logout()
    setUser(null)
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated,
        isLoading,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
