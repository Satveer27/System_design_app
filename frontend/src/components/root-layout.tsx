import { Outlet, ScrollRestoration } from 'react-router'

import { Toaster } from '@/components/ui/sonner'
import { SignInPromptProvider } from '@/features/favourites/sign-in-prompt'

const PAGE_LOAD_KEY = `load-${performance.timeOrigin}`

/** The key a history entry's scroll position is saved under. An entry made by a full page load gets a key of its own for each load. */
function scrollKey(location: { key: string }): string {
  return location.key === 'default' ? PAGE_LOAD_KEY : location.key
}

/** Renders the matched route. A link opens its page at the top, or at its `#section`; back and forward within one page load return to the saved position. `ScrollRestoration` comes first, so its scroll runs before the route's layout effects. */
export function RootLayout() {
  return (
    <>
      <ScrollRestoration getKey={scrollKey} />
      <SignInPromptProvider>
        <Outlet />
      </SignInPromptProvider>
      <Toaster />
    </>
  )
}
