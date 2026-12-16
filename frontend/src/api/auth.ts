import { apiClient } from './client'
import type { AuthUserResponse, LoginRequest, RegisterRequest, TokenPair } from './types'

export const authApi = {
  login(payload: LoginRequest) {
    return apiClient.post<TokenPair>('/v1/auth/login', payload).then(({ data }) => data)
  },
  register(payload: RegisterRequest) {
    return apiClient.post<AuthUserResponse>('/v1/auth/register', payload).then(({ data }) => data)
  },
  me() {
    return apiClient.get<AuthUserResponse>('/v1/auth/me').then(({ data }) => data)
  },
  logout(refreshToken: string) {
    return apiClient.post<void>('/v1/auth/logout', { refresh_token: refreshToken })
  },
  updateProfile(payload: { nickname?: string | null; college?: string | null; class_name?: string | null }) {
    return apiClient.patch<AuthUserResponse>('/v1/auth/me/profile', payload).then(({ data }) => data)
  },
  sendEmailVerification() {
    return apiClient.post<void>('/v1/auth/me/verify-email/send')
  },
  confirmEmailVerification(code: string) {
    return apiClient.post<void>('/v1/auth/me/verify-email/confirm', { code })
  },
  sendPasswordReset(email: string) {
    return apiClient.post<void>('/v1/auth/password-reset/send', { email })
  },
  confirmPasswordReset(payload: { email: string; code: string; new_password: string }) {
    return apiClient.post<void>('/v1/auth/password-reset/confirm', payload)
  },
}
