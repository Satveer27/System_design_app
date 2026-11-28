import type { Status } from '@/lib/status'

export type Player = {
  name: string
  club: string
  position: 'Goalkeeper' | 'Defender' | 'Midfielder' | 'Forward'
  price: number
  expectedPoints: number
  availability: { status: Status; label: string }
}

export type Fixture = { home: string; away: string; kickoff: string }

const available = { status: 'ok', label: 'Available' } as const
const doubtful = { status: 'warn', label: 'Doubtful' } as const
const out = { status: 'bad', label: 'Out' } as const

const topPlayers: Player[] = [
  { name: 'Teo Marquand', club: 'Kestrel City', position: 'Forward', price: 14.2, expectedPoints: 8.4, availability: available },
  { name: 'Ruben Achterberg', club: 'Alderwick', position: 'Midfielder', price: 12.8, expectedPoints: 7.6, availability: available },
  { name: 'Kofi Brennan', club: 'Penrose', position: 'Midfielder', price: 9.4, expectedPoints: 6.9, availability: doubtful },
  { name: 'Luca Ferrante', club: 'Harbury', position: 'Defender', price: 6.1, expectedPoints: 5.8, availability: available },
  { name: 'Jonah Whitlock', club: 'Oakhurst', position: 'Goalkeeper', price: 5.5, expectedPoints: 4.9, availability: out },
]

const fixtures: Fixture[] = [
  { home: 'Alderwick', away: 'Kestrel City', kickoff: '2026-12-05T12:30:00Z' },
  { home: 'Brackenford', away: 'Northcliffe', kickoff: '2026-12-05T15:00:00Z' },
  { home: 'Carrow Vale', away: 'Quarry Bank', kickoff: '2026-12-05T15:00:00Z' },
  { home: 'Dunmere', away: 'Thornby', kickoff: '2026-12-05T15:00:00Z' },
  { home: 'Eastholme', away: 'Marlow End', kickoff: '2026-12-05T15:00:00Z' },
  { home: 'Fallowgate', away: 'Redfern', kickoff: '2026-12-05T17:30:00Z' },
  { home: 'Gorsey Town', away: 'Westerleigh', kickoff: '2026-12-06T14:00:00Z' },
  { home: 'Harbury', away: 'Oakhurst', kickoff: '2026-12-06T14:00:00Z' },
  { home: 'Ironbridge Park', away: 'Saltmarsh', kickoff: '2026-12-06T14:00:00Z' },
  { home: 'Larkfield', away: 'Penrose', kickoff: '2026-12-06T16:30:00Z' },
]

/** Made-up gameweek, players, clubs and fixtures. */
export const sampleData = {
  gameweek: 15,
  deadline: '2026-12-05T11:00:00Z',
  updatedAt: '2026-11-28T18:00:00Z',
  topPlayers,
  fixtures,
}
