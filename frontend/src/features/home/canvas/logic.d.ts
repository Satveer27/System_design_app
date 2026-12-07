import type { ComponentType, ReactNode } from 'react'

import type { GameweekFixtures } from '@/api/fixtures'

import type { StorySquad } from '../story-squad'

export type CanvasPageProps = {
  /** The gameweek with the next deadline, once it has loaded. */
  gameweek?: GameweekFixtures
  /** Shown in place of the countdown while there is no gameweek. */
  deadlineNote: string
  /** The squad of real players, once it has loaded. */
  story?: StorySquad
  /** Shown in place of the hero scene and the Plan demo while there is no squad. */
  storyFallback: ReactNode
  /** The live section under the hero. */
  gameweekSection: ReactNode
  /** The top bar's account entry. */
  accountEntry: ReactNode
  /** The top bar's menu of page links, for a bar too narrow to show its links. */
  navMenu: ReactNode
}

declare const CanvasPage: ComponentType<CanvasPageProps>
export default CanvasPage
