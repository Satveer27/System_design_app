import type { RouteObject } from 'react-router'

import { AppShell } from '@/components/app-shell'
import { RootLayout } from '@/components/root-layout'
import { LoadingTiles, PageTitle } from '@/components/states'
import { AccountPage } from '@/features/account/account-page'
import { ChangePasswordPage } from '@/features/auth/change-password-page'
import { EmailVerifiedPage } from '@/features/auth/email-verified-page'
import { ForgotPasswordPage } from '@/features/auth/forgot-password-page'
import { RequireSignIn } from '@/features/auth/require-sign-in'
import { ResendVerificationPage } from '@/features/auth/resend-verification-page'
import { ResetPasswordPage } from '@/features/auth/reset-password-page'
import { SignInPage } from '@/features/auth/sign-in-page'
import { SignUpPage } from '@/features/auth/sign-up-page'
import { ClubsPage } from '@/features/clubs/clubs-page'
import { FixturesPage } from '@/features/clubs/fixtures-page'
import { FavouritesPage } from '@/features/favourites/favourites-page'
import { HomePage } from '@/features/home/home-page'
import { InsightsPage } from '@/features/insights/insights-page'
import { PrivacyPage } from '@/features/legal/privacy-page'
import { NotFoundPage } from '@/features/not-found/not-found-page'
import { PlanPage } from '@/features/plans/plan-page'
import { PlansPage } from '@/features/plans/plans-page'
import { PlayersPage } from '@/features/players/players-page'
import { RouteErrorPage } from '@/features/route-error/route-error-page'
import { SharedTierListPage } from '@/features/tier-lists/shared-tier-list-page'
import { TierListsPage } from '@/features/tier-lists/tier-lists-page'

const developmentRoutes: RouteObject[] = import.meta.env.DEV
  ? [
      {
        path: 'styleguide',
        lazy: async () => {
          const { StyleguidePage } = await import('@/features/styleguide/styleguide-page')
          return { Component: StyleguidePage }
        },
      },
    ]
  : []

export const routes: RouteObject[] = [
  {
    element: <RootLayout />,
    children: [
      { path: '/', element: <HomePage />, errorElement: <RouteErrorPage /> },
      {
        element: <AppShell />,
        errorElement: <RouteErrorPage />,
        hydrateFallbackElement: (
          <>
            <PageTitle title="Loading" />
            <LoadingTiles />
          </>
        ),
        children: [
          { path: 'players', element: <PlayersPage /> },
          { path: 'clubs', element: <ClubsPage /> },
          { path: 'fixtures', element: <FixturesPage /> },
          { path: 'insights', element: <InsightsPage /> },
          { path: 'privacy', element: <PrivacyPage /> },
          { path: 'sign-in', element: <SignInPage /> },
          { path: 'sign-up', element: <SignUpPage /> },
          { path: 'resend-verification', element: <ResendVerificationPage /> },
          { path: 'forgot-password', element: <ForgotPasswordPage /> },
          { path: 'reset-password', element: <ResetPasswordPage /> },
          { path: 'shared/tier-lists/:token', element: <SharedTierListPage /> },
          {
            element: <RequireSignIn />,
            children: [
              { path: 'email-verified', element: <EmailVerifiedPage /> },
              { path: 'account', element: <AccountPage /> },
              { path: 'account/password', element: <ChangePasswordPage /> },
              { path: 'favourites', element: <FavouritesPage /> },
              { path: 'plans', element: <PlansPage /> },
              { path: 'plans/:planId', element: <PlanPage /> },
              { path: 'tier-lists', element: <TierListsPage /> },
            ],
          },
          ...developmentRoutes,
          {
            path: 'players/:playerId',
            lazy: async () => {
              const { PlayerPage } = await import('@/features/players/player-page')
              return { Component: PlayerPage }
            },
          },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]
