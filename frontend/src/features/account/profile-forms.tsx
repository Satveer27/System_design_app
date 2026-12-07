import type { User } from '@/api/session'

import { FieldForm } from './field-form'

const USERNAME_CHARACTERS = /^[A-Za-z0-9_]*$/
const MIN_USERNAME_LENGTH = 3
const MAX_USERNAME_LENGTH = 20
const TEAM_ID_PATTERN = /^[1-9]\d*$/
const MAX_TEAM_ID = 2_147_483_647

const TEAM_ID_HELP =
  'The number in the address of your Points page on the FPL site. Changing it removes the ' +
  'squads imported with the old one. Leave it empty to unlink your team.'

const USERNAME_ERRORS = {
  409: 'That username is taken. Try another.',
}

const TEAM_ID_ERRORS = {
  422: 'FPL has no team with this ID. Check the number and try again.',
  429: 'Too many checks. Wait a minute, then try again.',
  502: 'FPL could not be reached to check this ID. Try again in a minute.',
}

function usernameProblem(username: string): string | null {
  if (!USERNAME_CHARACTERS.test(username)) {
    return 'Only letters, digits and underscores can be used.'
  }
  if (username.length < MIN_USERNAME_LENGTH || username.length > MAX_USERNAME_LENGTH) {
    return (
      `Use ${MIN_USERNAME_LENGTH} to ${MAX_USERNAME_LENGTH} characters. ` +
      `That has ${username.length}.`
    )
  }
  return null
}

/** An empty team ID is allowed: it unlinks the team. */
function teamIdProblem(teamId: string): string | null {
  const isTeamId = TEAM_ID_PATTERN.test(teamId) && Number(teamId) <= MAX_TEAM_ID
  return teamId === '' || isTeamId ? null : 'Enter the ID as a whole number, such as 4120337.'
}

function teamSaveMessage(teamId: string): string {
  return teamId === '' ? 'Team unlinked' : 'Team linked'
}

export function UsernameForm({ user }: { user: User }) {
  return (
    <FieldForm
      label="Username"
      help="3 to 20 letters, digits or underscores. It is shown on Tier Lists you share."
      savedValue={user.username ?? ''}
      inputProps={{ autoComplete: 'username', autoCapitalize: 'none', spellCheck: false }}
      findProblem={usernameProblem}
      toChanges={(username) => ({ username })}
      errorMessages={USERNAME_ERRORS}
    />
  )
}

export function TeamIdForm({ user }: { user: User }) {
  return (
    <FieldForm
      label="FPL team ID"
      help={TEAM_ID_HELP}
      savedValue={user.fpl_team_id?.toString() ?? ''}
      inputProps={{ inputMode: 'numeric', autoComplete: 'off', placeholder: 'For example 4120337' }}
      findProblem={teamIdProblem}
      toChanges={(teamId) => ({ fpl_team_id: teamId === '' ? null : Number(teamId) })}
      errorMessages={TEAM_ID_ERRORS}
      describeSave={teamSaveMessage}
    />
  )
}
