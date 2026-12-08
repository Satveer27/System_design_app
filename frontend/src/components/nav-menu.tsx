import { Check, Menu } from 'lucide-react'
import { NavLink } from 'react-router'

import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { cn } from '@/lib/utils'

/** The top-level pages, in the order the top bar lists them. */
export const NAV_LINKS = [
  { to: '/players', label: 'Players' },
  { to: '/clubs', label: 'Clubs' },
  { to: '/fixtures', label: 'Fixtures' },
  { to: '/insights', label: 'Insights' },
  { to: '/plans', label: 'Plans' },
  { to: '/tier-lists', label: 'Tier Lists' },
]

/** The page links in a menu behind one button, for a top bar too narrow to show them in a row. */
export function NavMenu({ className }: { className?: string }) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label="Pages"
          className={cn('relative after:absolute after:-inset-x-1 after:-inset-y-1.5', className)}
        >
          <Menu aria-hidden className="size-[18px]" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="z-70 min-w-48 rounded-2xl border-border-strong p-2 shadow-(--shadow-float)"
      >
        {NAV_LINKS.map((link) => (
          <DropdownMenuItem key={link.to} asChild className="min-h-11 justify-between">
            <NavLink to={link.to}>
              {({ isActive }) => (
                <>
                  {link.label}
                  {isActive && <Check aria-hidden />}
                </>
              )}
            </NavLink>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
