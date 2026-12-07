import { api, unwrap } from './client'
import type { components } from './schema'

export type Session = components['schemas']['SessionResponse']
export type User = components['schemas']['User']

export function fetchSession(): Promise<Session> {
  return unwrap(api.GET('/api/session'))
}
