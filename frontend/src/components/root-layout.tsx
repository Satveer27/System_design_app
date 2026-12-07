import { Outlet, ScrollRestoration } from 'react-router'

/** Renders the matched route. A new page opens at the top; back and forward return to where the page was. */
export function RootLayout() {
  return (
    <>
      <Outlet />
      <ScrollRestoration />
    </>
  )
}
