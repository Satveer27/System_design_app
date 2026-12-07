import { useLocation, useSearchParams } from 'react-router'

const AUTH_PATHS = new Set([
  '/sign-in',
  '/sign-up',
  '/resend-verification',
  '/forgot-password',
  '/reset-password',
])

/** The sign-in page saying that the password was changed. */
export const PASSWORD_CHANGED_PATH = '/sign-in?notice=password_changed'

const CONTROL_CHARACTER = /\p{Cc}/u

function isSitePath(path: string | null): path is string {
  return (
    path !== null &&
    path.startsWith('/') &&
    !path.startsWith('//') &&
    !path.includes('\\') &&
    !CONTROL_CHARACTER.test(path)
  )
}

/** The site path in `?return_to=`, or the home page when it is missing or not a site path. */
export function useReturnTo(): string {
  const [params] = useSearchParams()
  const returnTo = params.get('return_to')
  return isSitePath(returnTo) ? returnTo : '/'
}

/** `path` carrying `returnTo` as its `return_to` parameter, left out for the home page. */
export function withReturnTo(path: string, returnTo: string): string {
  return returnTo === '/' ? path : `${path}?return_to=${encodeURIComponent(returnTo)}`
}

/** The sign-in link for the current page. It returns to this page, or from an auth page to that page's own `return_to`. */
export function useSignInPath(): string {
  const location = useLocation()
  const returnTo = useReturnTo()
  const here = location.pathname + location.search
  return withReturnTo('/sign-in', AUTH_PATHS.has(location.pathname) ? returnTo : here)
}
