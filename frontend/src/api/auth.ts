import axios from 'axios'

import { api } from '@/api/client'
import type { AuthPayload, ProfileVersion, Question, User } from '@/api/types'

export const authApi = {
  register: (email: string, password: string, display_name = '') =>
    axios
      .post<AuthPayload>('/api/auth/register/', { email, password, display_name })
      .then((r) => r.data),
  demo: () => axios.post<AuthPayload>('/api/auth/demo/').then((r) => r.data),
  me: () => api.get<User>('/auth/me/').then((r) => r.data),
  updateMe: (patch: Partial<Pick<User, 'display_name' | 'research_consent' | 'language'>>) =>
    api.patch<User>('/auth/me/', patch).then((r) => r.data),
  questionnaire: () =>
    api
      .get<{ questions: Question[] }>('/auth/profile/questionnaire/')
      .then((r) => r.data.questions),
  profile: () => api.get<ProfileVersion>('/auth/profile/').then((r) => r.data),
  profileVersions: () => api.get<ProfileVersion[]>('/auth/profile/versions/').then((r) => r.data),
  previewProfile: (answers: Record<string, unknown>) =>
    api
      .post<
        Omit<ProfileVersion, 'id' | 'version' | 'answers' | 'created_at' | 'excluded_tickers'>
      >('/auth/profile/preview/', { answers })
      .then((r) => r.data),
  submitProfile: (answers: Record<string, unknown>) =>
    api.post<ProfileVersion>('/auth/profile/', { answers }).then((r) => r.data),
}
