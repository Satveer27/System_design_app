import { ApiError } from '@/api/client'
import { failureMessage } from '@/features/auth/validation'

import { MAX_PLANS_PER_GAMEWEEK } from './use-plans'

const PLAN_LIMIT_STATUS = 409

/** What to say for each error status the API answers a squad import with. */
const SQUAD_IMPORT_ERRORS: Record<number, string> = {
  409: 'FPL has no team with your linked team ID. Check it in your account.',
  429: 'Too many squads are being imported. Wait a minute, then try again.',
  502: 'FPL could not be reached, or your squad has a player this site has not loaded yet. Try again in a minute.',
}

export function planLimitMessage(gameweek: number): string {
  return `You have ${MAX_PLANS_PER_GAMEWEEK} Plans for Gameweek ${gameweek}. That is the limit: delete one to start another.`
}

export function squadImportFailure(error: Error): string {
  const known = error instanceof ApiError ? SQUAD_IMPORT_ERRORS[error.status] : undefined
  return `Your FPL squad was not imported. ${known ?? failureMessage(error)}`
}

export function planStartFailure(error: Error, gameweek: number): string {
  if (error instanceof ApiError && error.status === PLAN_LIMIT_STATUS) {
    return planLimitMessage(gameweek)
  }
  return `The Plan was not started. ${failureMessage(error)}`
}
