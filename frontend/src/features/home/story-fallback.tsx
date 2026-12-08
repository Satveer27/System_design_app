import { Link } from 'react-router'

import { failureReason } from '@/api/client'
import { EmptyState, ErrorState } from '@/components/states'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'

import type { StorySquadQuery } from './use-story-squad'

/** Stands in for the hero scene and the Plan demo until the squad of real players has loaded. */
export function StoryFallback({ story }: { story: StorySquadQuery }) {
  return (
    <div data-live className="text-left text-sm leading-normal text-foreground">
      <SkeletonOrState story={story} />
    </div>
  )
}

function SkeletonOrState({ story }: { story: StorySquadQuery }) {
  if (story.isPending) {
    return (
      <Skeleton
        role="status"
        aria-label="Loading players"
        className="aspect-[1240/720] max-h-[70vh] w-full rounded-3xl"
      />
    )
  }
  if (story.error) {
    return (
      <ErrorState
        message={`The players could not be loaded. ${failureReason(story.error)}`}
        onRetry={story.retry}
      />
    )
  }
  return (
    <EmptyState
      message="Not enough players are stored yet to fill a squad."
      action={
        <Button asChild variant="secondary">
          <Link to="/clubs">See the league table</Link>
        </Button>
      }
    />
  )
}
