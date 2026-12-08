import { Plus } from 'lucide-react'
import { useId, useState } from 'react'

import { LastUpdated } from '@/components/last-updated'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import type { PlayerSearchQuery } from '@/features/players/use-player-search'
import type { Tier } from '@/stores/tier-list-store'

import { DeleteTierDialog } from './delete-tier-dialog'
import { NameField } from './name-field'
import { SaveStatus } from './save-status'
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

type TierListBuilderProps = { openTierList: OpenTierList; search: PlayerSearchQuery }

/** The Tier List's name and tiers, beside the panel that adds and removes players. */
export function TierListBuilder({ openTierList, search }: TierListBuilderProps) {
  const editor = useTierListEditor(openTierList)
  const board = useTierBoard(editor)
  const nameId = useId()
  const [addToKey, setAddToKey] = useState(() => editor.tiers.at(-1)?.key)
  const [tierToDelete, setTierToDelete] = useState<Tier | null>(null)
  const [isAskingToDelete, setIsAskingToDelete] = useState(false)
  const addTo = editor.tiers.find(({ key }) => key === addToKey) ?? editor.tiers.at(-1)
  const isFull = editor.tiers.length >= MAX_TIERS

  /** Deletes an empty tier at once, and asks first about one that holds players. */
  function deleteTier(tier: Tier) {
    if (tier.players.length === 0) {
      board.deleteTier(tier.key)
      board.focusBoard()
    } else {
      setTierToDelete(tier)
      setIsAskingToDelete(true)
    }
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
            board={board}
            onRenameTier={editor.renameTier}
            onDeleteTier={deleteTier}
          />
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <Button
              variant="secondary"
              size="sm"
              aria-disabled={isFull}
              className="aria-disabled:opacity-50"
              onClick={() => {
                if (!isFull) {
                  board.addTier()
                }
              }}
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
          onChooseTier={setAddToKey}
          onAdd={editor.addPlayer}
          onRemove={board.removePlayer}
        />
      </div>
      <DeleteTierDialog
        open={isAskingToDelete}
        tier={tierToDelete}
        onConfirm={(tier) => board.deleteTier(tier.key)}
        onClose={() => setIsAskingToDelete(false)}
        onClosed={(tier) => board.focusDeleteButton(tier.key)}
      />
    </>
  )
}
