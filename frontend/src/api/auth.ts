import axios from 'axios'

import { api } from '@/api/client'
import type {
  Answers,
  AuthPayload,
  Compliance,
  Outcomes,
  OutcomesParams,
  ProfileDraft,
  ProfilePreview,
  ProfileVersion,
  Questionnaire,
  User,
} from '@/api/types'

export const authApi = {
  register: (email: string, password: string, display_name = '') =>
    axios
      .post<AuthPayload>('/api/auth/register/', { email, password, display_name })
      .then((r) => r.data),
  demo: () => axios.post<AuthPayload>('/api/auth/demo/').then((r) => r.data),
  me: () => api.get<User>('/auth/me/').then((r) => r.data),
  updateMe: (patch: Partial<Pick<User, 'display_name' | 'research_consent' | 'language'>>) =>
    api.patch<User>('/auth/me/', patch).then((r) => r.data),
  questionnaire: () => api.get<Questionnaire>('/auth/profile/questionnaire/').then((r) => r.data),
  profile: () => api.get<ProfileVersion>('/auth/profile/').then((r) => r.data),
  profileVersions: () => api.get<ProfileVersion[]>('/auth/profile/versions/').then((r) => r.data),
  previewProfile: (answers: Answers) =>
    api.post<ProfilePreview>('/auth/profile/preview/', { answers }).then((r) => r.data),
  submitProfile: (answers: Answers, acceptedFlags: string[] = []) =>
    api
      .post<ProfileVersion>('/auth/profile/', { answers, accepted_flags: acceptedFlags })
      .then((r) => r.data),
  getDraft: () =>
    api
      .get<ProfileDraft | ''>('/auth/profile/draft/')
      .then((r) => (r.status === 204 || !r.data ? null : (r.data as ProfileDraft))),
  putDraft: (answers: Answers, block: string) =>
    api.put('/auth/profile/draft/', { answers, block }).then((r) => r.data),
  deleteDraft: () => api.delete('/auth/profile/draft/').then(() => undefined),
  profileCompliance: (portfolioId: string) =>
    api
      .get<Compliance>('/auth/profile/compliance/', { params: { portfolio: portfolioId } })
      .then((r) => r.data),
  profileOutcomes: (params: OutcomesParams) =>
    api
      .get<Outcomes>('/auth/profile/outcomes/', {
        params: {
          cap: params.cap,
          sector_cap: params.sector_cap ?? 1,
          min_cash: params.min_cash ?? 0,
          exclude_sectors: (params.exclude_sectors ?? []).join(','),
          exclude_industries: (params.exclude_industries ?? []).join(','),
          exclude_tickers: (params.exclude_tickers ?? []).join(','),
        },
      })
      .then((r) => r.data),
}
