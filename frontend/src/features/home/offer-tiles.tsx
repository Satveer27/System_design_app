import { ChartLine, ListOrdered, Shirt, Star } from 'lucide-react'

import { Tile } from '@/components/bento'

const OFFERS = [
  {
    Icon: ChartLine,
    title: 'Player and club analysis',
    text: 'Form, fixture difficulty, injuries and the league table, built around FPL decisions.',
  },
  {
    Icon: Shirt,
    title: 'Plans on a pitch',
    text: 'Drag players onto a pitch, with budget, formation and club limits checked as you go.',
  },
  {
    Icon: ListOrdered,
    title: 'Tier lists',
    text: 'Rank players into your own tiers and share the list with a link or an image.',
  },
  {
    Icon: Star,
    title: 'Favourites',
    text: 'Keep the players and clubs you follow together in one place.',
  },
]

export function OfferTiles() {
  return OFFERS.map(({ Icon, title, text }) => (
    <Tile key={title} className="sm:col-span-6 lg:col-span-3">
      <Icon aria-hidden className="mb-4 size-6 text-muted-foreground" />
      <h3 className="mb-2 text-base font-semibold">{title}</h3>
      <p className="text-muted-foreground">{text}</p>
    </Tile>
  ))
}
