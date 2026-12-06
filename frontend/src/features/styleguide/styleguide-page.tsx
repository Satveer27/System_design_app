import { Info } from 'lucide-react'
import { toast } from 'sonner'

import { PageContainer } from '@/components/app-shell'
import { BentoGrid, Metric, Tile } from '@/components/bento'
import { DataUpdated } from '@/components/data-updated'
import { PlayerPortrait } from '@/components/player-portrait'
import { EmptyState, ErrorState, LoadingTiles } from '@/components/states'
import { StatusIndicator } from '@/components/status-indicator'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { Toaster } from '@/components/ui/sonner'
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip'

export function StyleguidePage() {
  return (
    <PageContainer className="flex flex-col gap-8 py-8">
      <h1 className="text-[28px] font-semibold">Styleguide</h1>

      <BentoGrid>
        <Tile title="Buttons" className="md:col-span-6">
          <div className="flex flex-wrap gap-2">
            <Button>Primary</Button>
            <Button variant="secondary">Secondary</Button>
            <Button variant="ghost">Ghost</Button>
          </div>
        </Tile>
        <Tile title="Overlays" className="md:col-span-6">
          <TooltipProvider>
            <div className="flex flex-wrap gap-2">
              <Dialog>
                <DialogTrigger asChild>
                  <Button variant="secondary">Dialog</Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogTitle>Dialog title</DialogTitle>
                  <DialogDescription>Dialog description.</DialogDescription>
                </DialogContent>
              </Dialog>
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="secondary">Menu</Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent>
                  <DropdownMenuItem>First item</DropdownMenuItem>
                  <DropdownMenuItem>Second item</DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button variant="ghost" size="icon" aria-label="Information">
                    <Info />
                  </Button>
                </TooltipTrigger>
                <TooltipContent>Tooltip text</TooltipContent>
              </Tooltip>
              <Button variant="secondary" onClick={() => toast.success('Saved')}>
                Toast
              </Button>
            </div>
          </TooltipProvider>
          <Toaster />
        </Tile>
        <Tile title="Input" className="md:col-span-6">
          <label className="flex flex-col gap-2 font-medium">
            Player name
            <Input placeholder="Search players" />
          </label>
        </Tile>
        <Tile title="Metric" className="md:col-span-3">
          <Metric value="8.4" label="FPL expected points" />
        </Tile>
        <Tile title="Status" className="md:col-span-3">
          <div className="flex flex-col items-start gap-2">
            <StatusIndicator status="ok" label="Available" />
            <StatusIndicator status="warn" label="Doubtful" />
            <StatusIndicator status="bad" label="Out" />
            <StatusIndicator status="idle" label="Disabled" />
          </div>
        </Tile>
        <Tile title="Player portrait" className="md:col-span-6">
          <div className="flex gap-3">
            <PlayerPortrait position="GK" />
            <PlayerPortrait position="DEF" />
            <PlayerPortrait position="MID" />
            <PlayerPortrait position="FWD" />
          </div>
        </Tile>
        <Tile title="Data updated" className="md:col-span-6">
          <DataUpdated at="2026-12-06T09:00:00Z" />
          <DataUpdated at={null} />
        </Tile>
      </BentoGrid>

      <LoadingTiles />
      <EmptyState message="Nothing here yet." action={<Button>Add something</Button>} />
      <ErrorState message="This could not be loaded." onRetry={() => toast('Retried')} />
      <Tile title="Error inside a panel">
        <ErrorState nested message="This list could not be loaded." onRetry={() => toast('Retried')} />
      </Tile>
    </PageContainer>
  )
}
