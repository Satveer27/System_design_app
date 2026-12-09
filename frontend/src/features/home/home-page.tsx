import './canvas/preflight-reset.css'
import './canvas/page.css'

import { NavMenu } from '@/components/nav-menu'
import { AccountMenu } from '@/features/auth/account-menu'

import CanvasPage from './canvas/logic'
import { GameweekSection } from './gameweek-section'
import { StoryFallback } from './story-fallback'
import { useSmoothScroll } from './use-smooth-scroll'
import { useStorySquad } from './use-story-squad'
import {
  seasonIsOver,
  type UpcomingGameweekQuery,
  useUpcomingGameweek,
} from './use-upcoming-gameweek'

/** What the hero says in place of the countdown while there is no gameweek. */
function deadlineNote(query: UpcomingGameweekQuery): string {
  if (query.isPending) return 'Loading the next deadline'
  if (seasonIsOver(query)) return 'No deadlines left this season'
  return 'The next deadline could not be loaded'
}

export function HomePage() {
  const gameweek = useUpcomingGameweek()
  const story = useStorySquad()
  useSmoothScroll()

  return (
    <>
      <title>FPL Analytics</title>
      <CanvasPage
        gameweek={gameweek.data}
        deadlineNote={deadlineNote(gameweek)}
        story={story.squad}
        storyFallback={<StoryFallback story={story} />}
        gameweekSection={<GameweekSection query={gameweek} />}
        accountEntry={
          <span data-live className="flex items-center text-sm leading-normal text-foreground">
            <AccountMenu />
          </span>
        }
        navMenu={
          <span data-live className="flex items-center text-sm leading-normal text-foreground">
            <NavMenu className="@min-[980px]:hidden" />
          </span>
        }
      />
    </>
  )
}
