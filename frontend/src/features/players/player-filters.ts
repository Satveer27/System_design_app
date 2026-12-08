import type { PlayerListQuery, PlayerSort, Position, SortOrder, TopBy } from '@/api/players'
import { POSITIONS } from '@/lib/positions'

import { PLAYER_COLUMNS } from './player-columns'

export const PAGE_SIZE = 50
export const NAME_MAX_LENGTH = 50

const MAX_PRICE = 999.9
const MAX_INTEGER = 2147483647
const MAX_PAGE = Math.floor(MAX_INTEGER / PAGE_SIZE)

const POSITION_CODES = POSITIONS.map((position) => position.code)
const SORTS = PLAYER_COLUMNS.map((column) => column.sort)
const ORDERS: SortOrder[] = ['desc', 'asc']
const TOP_RANKINGS: TopBy[] = ['total_points', 'form']

/** The page's view as the URL holds it. `name` and `maxPrice` are the text as typed. */
export type PlayerFilters = {
  name: string
  position: Position | null
  clubId: number | null
  maxPrice: string
  sort: PlayerSort
  order: SortOrder
  page: number
  topBy: TopBy
}

export const DEFAULT_FILTERS: PlayerFilters = {
  name: '',
  position: null,
  clubId: null,
  maxPrice: '',
  sort: 'total_points',
  order: 'desc',
  page: 1,
  topBy: 'total_points',
}

/** The change that removes the name, position, club and price filters. */
export const CLEARED_FILTERS = {
  name: '',
  position: null,
  clubId: null,
  maxPrice: '',
} satisfies Partial<PlayerFilters>

function oneOf<T extends string>(value: string | null, allowed: T[]): T | undefined {
  return allowed.find((item) => item === value)
}

/** A whole number from 1 to `max`, or undefined for any other text. */
function positiveInteger(value: string | null, max: number): number | undefined {
  const number = Number(value)
  return Number.isInteger(number) && number >= 1 && number <= max ? number : undefined
}

/** The price in £m that `text` states, or undefined when it is empty or not from 0 to 999.9. */
export function parseMaxPrice(text: string): number | undefined {
  const price = Number(text)
  return text.trim() !== '' && price >= 0 && price <= MAX_PRICE ? price : undefined
}

/** Reads the view from the URL. A missing or invalid parameter gives its default. */
export function readFilters(params: URLSearchParams): PlayerFilters {
  return {
    name: (params.get('q') ?? '').slice(0, NAME_MAX_LENGTH),
    position: oneOf(params.get('position'), POSITION_CODES) ?? null,
    clubId: positiveInteger(params.get('club'), MAX_INTEGER) ?? null,
    maxPrice: params.get('max_price') ?? '',
    sort: oneOf(params.get('sort'), SORTS) ?? DEFAULT_FILTERS.sort,
    order: oneOf(params.get('order'), ORDERS) ?? DEFAULT_FILTERS.order,
    page: positiveInteger(params.get('page'), MAX_PAGE) ?? DEFAULT_FILTERS.page,
    topBy: oneOf(params.get('top'), TOP_RANKINGS) ?? DEFAULT_FILTERS.topBy,
  }
}

/** The URL parameters for the view. A value equal to its default is left out. */
export function writeFilters(filters: PlayerFilters): URLSearchParams {
  const values = {
    q: filters.name,
    position: filters.position ?? '',
    club: filters.clubId === null ? '' : String(filters.clubId),
    max_price: filters.maxPrice,
    sort: filters.sort === DEFAULT_FILTERS.sort ? '' : filters.sort,
    order: filters.order === DEFAULT_FILTERS.order ? '' : filters.order,
    page: filters.page === DEFAULT_FILTERS.page ? '' : String(filters.page),
    top: filters.topBy === DEFAULT_FILTERS.topBy ? '' : filters.topBy,
  }
  return new URLSearchParams(Object.entries(values).filter(([, value]) => value !== ''))
}

/** True when the view narrows the list by name, position, club or price. */
export function hasActiveFilter(filters: PlayerFilters): boolean {
  return (
    filters.name !== '' ||
    filters.position !== null ||
    filters.clubId !== null ||
    filters.maxPrice !== ''
  )
}

/** The players list request for the view, `pageSize` players a page. An invalid maximum price is not sent. */
export function toListQuery(filters: PlayerFilters, pageSize = PAGE_SIZE): PlayerListQuery {
  return {
    q: filters.name.trim() || undefined,
    position: filters.position ?? undefined,
    club_id: filters.clubId ?? undefined,
    max_price: parseMaxPrice(filters.maxPrice),
    sort: filters.sort,
    order: filters.order,
    limit: pageSize,
    offset: (filters.page - 1) * pageSize,
  }
}
