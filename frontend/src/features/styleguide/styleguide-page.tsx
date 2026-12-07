import { Info } from 'lucide-react'
import { toast } from 'sonner'

import { PageContainer } from '@/components/app-shell'
import { BentoGrid, Metric, Tile } from '@/components/bento'
import { BlankChip, FixtureChip } from '@/components/fixture-chip'
import { Field, FormMessage, PasswordField, TextLink } from '@/components/form'
import { LastUpdated } from '@/components/last-updated'
import { PlayerPortrait } from '@/components/player-portrait'
import { StatCell } from '@/components/stat-cell'
import { EmptyState, ErrorState, LoadingTiles } from '@/components/states'
import { StatusIndicator } from '@/components/status-indicator'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog'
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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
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
              <AlertDialog>
                <AlertDialogTrigger asChild>
                  <Button variant="secondary">Alert dialog</Button>
                </AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader>
                    <AlertDialogTitle>Alert dialog title</AlertDialogTitle>
                    <AlertDialogDescription>Alert dialog description.</AlertDialogDescription>
                  </AlertDialogHeader>
                  <AlertDialogFooter>
                    <AlertDialogCancel size="lg">Cancel</AlertDialogCancel>
                    <AlertDialogAction variant="destructive" size="lg">
                      Confirm
                    </AlertDialogAction>
                  </AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>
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
        </Tile>
        <Tile title="Input" className="md:col-span-6">
          <label className="flex flex-col gap-2 font-medium">
            Player name
            <Input placeholder="Search players" />
          </label>
        </Tile>
        <Tile title="Select" className="md:col-span-6">
          <Select defaultValue="all">
            <SelectTrigger aria-label="Club" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent position="popper">
              <SelectItem value="all">All clubs</SelectItem>
              <SelectItem value="first">First club</SelectItem>
              <SelectItem value="second">Second club</SelectItem>
            </SelectContent>
          </Select>
        </Tile>
        <Tile title="Form field and messages" className="flex flex-col gap-4 md:col-span-6">
          <Field label="Username" name="username" hint="3 to 20 letters, digits or underscores." />
          <Field label="Email" name="email" defaultValue="sample" error="Enter your email address." />
          <PasswordField label="Password" name="password" defaultValue="sample password" />
          <FormMessage tone="ok">A link is on its way.</FormMessage>
          <FormMessage tone="bad">
            This link is invalid or has expired. <TextLink to="/styleguide">Send a new link</TextLink>
          </FormMessage>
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
        <Tile title="Fixture chips" className="md:col-span-6">
          <div className="flex flex-wrap gap-2">
            {[1, 2, 3, 4, 5].map((difficulty) => (
              <FixtureChip key={difficulty} opponent="CHE" wasHome difficulty={difficulty} />
            ))}
            <BlankChip />
          </div>
        </Tile>
        <Tile title="Filter chips" className="md:col-span-6">
          <ToggleGroup
            type="single"
            variant="outline"
            size="sm"
            spacing={2}
            defaultValue="all"
            aria-label="Position"
          >
            <ToggleGroupItem value="all">All</ToggleGroupItem>
            <ToggleGroupItem value="def">DEF</ToggleGroupItem>
            <ToggleGroupItem value="mid">MID</ToggleGroupItem>
          </ToggleGroup>
        </Tile>
        <Tile title="Stat cells" className="md:col-span-6">
          <div className="grid grid-cols-2 gap-2">
            <StatCell label="Form" value="5.4" />
            <StatCell label="FPL, next gameweek" value="5.4 pts" fpl />
          </div>
        </Tile>
        <Tile title="Data table">
          <Table>
            <TableHeader>
              <TableRow className="hover:bg-transparent">
                <TableHead>Player</TableHead>
                <TableHead className="text-right">Pts</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow>
                <TableCell>Sample player</TableCell>
                <TableCell className="text-right font-mono tabular-nums">95</TableCell>
              </TableRow>
            </TableBody>
          </Table>
        </Tile>
        <Tile title="Last updated" className="md:col-span-6">
          <div className="flex flex-col gap-2">
            <LastUpdated at="2026-12-06T09:00:00Z" />
            <LastUpdated at={null} />
          </div>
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
