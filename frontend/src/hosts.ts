/**
 * One build serves two public hosts in production: the landing page (fin-radar.net) and the
 * application (app.fin-radar.net). `VITE_LANDING_HOST` names the landing host; on it the
 * root route shows the landing and every link into the app points at `VITE_APP_ORIGIN`.
 * Both are unset in development, so everything lives on one origin.
 */
const env = import.meta.env as Record<string, string | undefined>

export const APP_ORIGIN = (env.VITE_APP_ORIGIN ?? '').replace(/\/$/, '')
const LANDING_HOST = env.VITE_LANDING_HOST ?? ''

export const isLandingHost =
  typeof window !== 'undefined' && LANDING_HOST !== '' && window.location.hostname === LANDING_HOST

/** Absolute URL into the app when rendered on the landing host, a plain path otherwise. */
export function appUrl(path: string): string {
  return isLandingHost && APP_ORIGIN ? `${APP_ORIGIN}${path}` : path
}

/** Author's contact: accounts are issued on request, questions go here too. */
export const CONTACT_EMAIL = 'oleksii.ivanov@university.kherson.ua'
