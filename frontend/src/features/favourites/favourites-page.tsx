import type { ReactNode } from 'react'
import { Link } from 'react-router'

import { failureReason } from '@/api/client'
import type { Favourites } from '@/api/favourites'
import { PageContainer } from '@/components/app-shell'
import { BentoGrid, Tile } from '@/components/bento'
import { TextLink } from '@/components/form'
import { LastUpdated } from '@/components/last-updated'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

import { FavouriteClubs } from './favourite-clubs'
import { FavouritePlayers } from './favourite-players'
import { useFavourites } from './use-favourites'
import { useListedFavourites } from './use-listed-favourites'

function counted(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? '' : 's'}`
}

function PageHeader({ favourites }: { favourites?: Favourites }) {
  return (
    <header className="flex flex-col gap-2">
      <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.04em]">
        Favourites.{' '}
        {favourites && (
          <span className="text-subtle">
            {counted(favourites.players.length, 'player')},{' '}
            {counted(favourites.clubs.length, 'club')}.
          </span>
        )}
      </h1>
      <div className="min-h-4">{favourites && <LastUpdated at={favourites.data_updated_at} />}</div>
    </header>
  )
}

function ListsSkeleton() {
  return (
    <BentoGrid role="status" aria-label="Loading your Favourites">
      <Skeleton className="col-span-12 h-64 rounded-3xl min-[900px]:col-span-8" />
      <Skeleton className="col-span-12 h-64 rounded-3xl min-[900px]:col-span-4" />
    </BentoGrid>
  )
}

type ListSectionProps = {
  id: string
  title: string
  className: string
  /** Shown in place of the list when it has no items. */
  emptyNote: ReactNode
  isEmpty: boolean
  children: ReactNode
}

function ListSection({ id, title, className, emptyNote, isEmpty, children }: ListSectionProps) {
  return (
    <section aria-labelledby={id} className={cn('col-span-12 flex min-w-0 flex-col gap-4', className)}>
      <h2 id={id} className="text-xl font-semibold tracking-[-0.03em]">
        {title}
      </h2>
      <Tile className="p-4">
        {isEmpty ? <p className="p-2 text-muted-foreground">{emptyNote}</p> : children}
      </Tile>
    </section>
  )
}

function FavouriteLists({ favourites }: { favourites: Favourites }) {
  const { players, clubs } = useListedFavourites(favourites)

  if (players.length === 0 && clubs.length === 0) {
    return (
      <EmptyState
        message="You have no Favourites yet. Press the star beside a player or a club to keep it here."
        action={
          <Button asChild>
            <Link to="/players">Find players</Link>
          </Button>
        }
      />
    )
  }

  return (
    <BentoGrid className="gap-x-4 gap-y-8">
      <ListSection
        id="favourite-players-heading"
        title="Players"
        className="min-[900px]:col-span-8"
        isEmpty={players.length === 0}
        emptyNote={
          <>
            No players yet. Press a star on the <TextLink to="/players">Players page</TextLink>.
          </>
        }
      >
        <FavouritePlayers players={players} />
      </ListSection>
      <ListSection
        id="favourite-clubs-heading"
        title="Clubs"
        className="min-[900px]:col-span-4"
        isEmpty={clubs.length === 0}
        emptyNote={
          <>
            No clubs yet. Press a star on the <TextLink to="/clubs">Clubs page</TextLink>.
          </>
        }
      >
        <FavouriteClubs clubs={clubs} />
      </ListSection>
    </BentoGrid>
  )
}

/** The signed-in user's favourite players and clubs. An unpressed star keeps its row until the page is left. */
export function FavouritesPage() {
  const { data, error, isPending, refetch } = useFavourites()

  return (
    <PageContainer className="flex flex-col gap-6 py-8">
      <title>Favourites · FPL Analytics</title>
      <PageHeader favourites={data} />
      {isPending && <ListsSkeleton />}
      {error && !data && (
        <ErrorState
          message={`Your Favourites could not be loaded. ${failureReason(error)}`}
          onRetry={() => void refetch()}
        />
      )}
      {data && <FavouriteLists favourites={data} />}
    </PageContainer>
  )
}
