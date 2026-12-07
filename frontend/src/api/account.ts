import { api, csrfHeader, unwrap } from './client'
import type { components } from './schema'
import type { User } from './session'

export type AccountChanges = components['schemas']['MeUpdate']

export async function updateAccount(changes: AccountChanges): Promise<User> {
  return unwrap(api.PATCH('/api/me', { params: { header: await csrfHeader() }, body: changes }))
}

export async function deleteAccount(): Promise<void> {
  await unwrap(api.DELETE('/api/me', { params: { header: await csrfHeader() } }))
}
