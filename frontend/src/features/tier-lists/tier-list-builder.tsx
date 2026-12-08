import { Plus } from 'lucide-react'
import { useId, useState } from 'react'
import { toast } from 'sonner'

import type { PlayerSummary } from '@/api/players'
import { LastUpdated } from '@/components/last-updated'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { useSession } from '@/features/auth/use-session'
import type { PlayerSearchQuery } from '@/features/players/use-player-search'
import type { Tier } from '@/stores/tier-list-store'

import { DeleteTierDialog } from './delete-tier-dialog'
import { NameField } from './name-field'
import { SaveStatus } from './save-status'
import { ShareControl } from './share-control'
import { TierBoard } from './tier-board'
import { TierPlayerSearch } from './tier-player-search'
import type { OpenTierList } from './use-open-tier-list'
import { useTierBoard } from './use-tier-board'
import {
  MAX_LABEL_LENGTH,
  MAX_NAME_LENGTH,
  MAX_TIERS,
  useTierListEditor,
} from './use-tier-list-editor'

/** Matches from the width at which the player search is beside the tiers, not below them. */
const BESIDE_TIERS = '(min-width: 900px)'

type TierListBuilderProps = { openTierList: OpenTierList; search: PlayerSearchQuery }

/** The Tier List's name and tiers, beside the panel that adds and removes players. */
export function TierListBuilder({ openTierList, search }: TierListBuilderProps) {
  const editor = useTierListEditor(openTierList)
  const board = useTierBoard(editor)
  const nameId = useId()
  const ownerUsername = useSession().data?.user?.username ?? null
  const [addToKey, setAddToKey] = useState(() => editor.tiers.at(-1)?.key)
  const [deletedWasAddTo, setDeletedWasAddTo] = useState(false)
  const [tierToDelete, setTierToDelete] = useState<Tier | null>(null)
  const [isAskingToDelete, setIsAskingToDelete] = useState(false)
  const addTo = editor.tiers.find(({ key }) => key === addToKey)
  const isFull = editor.tiers.length >= MAX_TIERS

  /**
   * Adds the player to the end of the tier. While the search is below the tiers, a toast names
   * the tier.
   */
  function addPlayer(player: PlayerSummary, tier: Tier) {
    editor.addPlayer(player, tier.key)
    if (!window.matchMedia(BESIDE_TIERS).matches) {
      toast.success(`${player.web_name} added to tier ${tier.label}.`)
    }
  }

  /** Sends new players to the tier. A later "Undo" leaves this choice as it is. */
  function chooseTier(tierKey: string) {
    setAddToKey(tierKey)
    setDeletedWasAddTo(false)
  }

  /** Adds a tier. New players go to it when there was no tier for them. */
  function addTier() {
    if (isFull) {
      return
    }
    const key = board.addTier()
    if (!addTo) {
      setAddToKey(key)
    }
  }

  /** Deletes the tier. When new players went to it, they now go to the last tier left. */
  function deleteTier(tier: Tier) {
    const wasAddTo = tier.key === addToKey
    if (wasAddTo) {
      setAddToKey(editor.tiers.findLast(({ key }) => key !== tier.key)?.key)
    }
    setDeletedWasAddTo(wasAddTo)
    board.deleteTier(tier.key)
  }

  /** Deletes an empty tier at once, and asks first about one that holds players. */
  function askToDeleteTier(tier: Tier) {
    if (tier.players.length === 0) {
      deleteTier(tier)
      board.focusDeleteButton(tier.key)
    } else {
      setTierToDelete(tier)
      setIsAskingToDelete(true)
    }
  }

  /** Puts the deleted tier back. New players go to it again when its deletion moved them. */
  function restoreTier() {
    if (deletedWasAddTo) {
      setAddToKey(editor.deletedTier?.tier.key)
    }
    board.restoreTier()
  }

  return (
    <>
      <div className="flex min-h-8 flex-wrap items-center gap-x-6 gap-y-2">
        {search.query.data && <LastUpdated at={search.query.data.data_updated_at} />}
        <div className="ml-auto">
          <SaveStatus
            state={editor.saveState}
            error={editor.saveError}
            onRetry={editor.retrySave}
          />
        </div>
      </div>
      <div className="grid items-start gap-6 min-[900px]:grid-cols-2">
        <div className="flex max-w-md flex-col gap-2">
          <Label htmlFor={nameId} className="text-xs text-muted-foreground">
            Tier List name
          </Label>
          <NameField
            id={nameId}
            name={editor.name}
            maxLength={MAX_NAME_LENGTH}
            onRename={editor.renameTierList}
          />
          <p className="text-xs text-muted-foreground">Up to {MAX_NAME_LENGTH} characters.</p>
        </div>
        <ShareControl
          tierList={openTierList.tierList}
          image={{ name: editor.name, owner_username: ownerUsername, tiers: editor.tiers }}
        />
      </div>
      <div className="grid items-start gap-x-6 gap-y-8 min-[900px]:grid-cols-2">
        <section aria-labelledby="tiers-heading" className="flex min-w-0 flex-col gap-4">
          <div className="flex flex-col gap-1">
            <h2 id="tiers-heading" className="text-xl font-semibold tracking-[-0.03em]">
              Tiers
            </h2>
            <p className="min-h-8 text-xs text-muted-foreground">
              Drag a player to another place or another tier. Or select him, then select where he
              goes. A tier&rsquo;s name takes up to {MAX_LABEL_LENGTH} characters.
            </p>
          </div>
          <TierBoard
            tiers={editor.tiers}
            arrivedId={editor.arrivedId}
            deletedTier={editor.deletedTier}
            board={board}
            onRenameTier={editor.renameTier}
            onDeleteTier={askToDeleteTier}
            onRestoreTier={restoreTier}
          />
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <Button
              variant="secondary"
              size="sm"
              aria-disabled={isFull}
              className="aria-disabled:opacity-50"
              onClick={addTier}
            >
              <Plus aria-hidden />
              Add tier
            </Button>
            <p className="text-xs text-muted-foreground">
              {isFull
                ? `A Tier List has at most ${MAX_TIERS} tiers.`
                : `${editor.tiers.length} of ${MAX_TIERS} tiers.`}
            </p>
          </div>
        </section>
        <TierPlayerSearch
          search={search}
          tiers={editor.tiers}
          addTo={addTo}
          onChooseTier={chooseTier}
          onAdd={addPlayer}
          onRemove={board.removePlayer}
        />
      </div>
      <DeleteTierDialog
        open={isAskingToDelete}
        tier={tierToDelete}
        onConfirm={deleteTier}
        onClose={() => setIsAskingToDelete(false)}
        onClosed={(tier) => board.focusDeleteButton(tier.key)}
      />
    </>
  )
}
