import { useEffect } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router'

import { useSession } from './api/hooks'
import { AppLayout } from './components/AppLayout'
import { Loaded } from './components/ui'
import { InvoicePage } from './pages/InvoicePage'
import { InvoicesPage } from './pages/InvoicesPage'
import { LandingPage } from './pages/LandingPage'
import { ImprintPage, PrivacyPage } from './pages/LegalPages'
import { LoginPage } from './pages/LoginPage'
import { OverviewPage } from './pages/OverviewPage'
import { SuppliersPage } from './pages/SuppliersPage'
import { UsersPage } from './pages/UsersPage'

const APP_PATHS = ['/uebersicht', '/rechnungen', '/rechnungen/:id', '/lieferanten', '/benutzer']

export function App() {
  const session = useSession()
  const { pathname } = useLocation()

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <Routes>
      <Route path="/impressum" element={<ImprintPage />} />
      <Route path="/datenschutz" element={<PrivacyPage />} />
      <Route
        path="*"
        element={
          <Loaded query={session}>
            {(data) => {
              const home = data.user ? '/uebersicht' : '/anmelden'
              return (
                <Routes>
                  {data.demo_mode ? (
                    <Route path="/" element={<LandingPage session={data} />} />
                  ) : (
                    <>
                      <Route path="/" element={<Navigate to={home} replace />} />
                      <Route
                        path="/anmelden"
                        element={data.user ? <Navigate to={home} replace /> : <LoginPage />}
                      />
                    </>
                  )}
                  {data.user ? (
                    <Route element={<AppLayout session={data} />}>
                      <Route path="/uebersicht" element={<OverviewPage user={data.user} />} />
                      <Route
                        path="/rechnungen"
                        element={
                          <InvoicesPage
                            canCapture={data.user.role !== 'approver'}
                            demo={data.demo_mode}
                            aiEnabled={data.ai_enabled}
                          />
                        }
                      />
                      <Route path="/rechnungen/:id" element={<InvoicePage />} />
                      <Route path="/lieferanten" element={<SuppliersPage />} />
                      {data.user.role === 'admin' && (
                        <Route
                          path="/benutzer"
                          element={<UsersPage demo={data.demo_mode} ownId={data.user.id} />}
                        />
                      )}
                    </Route>
                  ) : (
                    APP_PATHS.map((path) => (
                      <Route
                        key={path}
                        path={path}
                        element={
                          <Navigate
                            to={data.demo_mode ? '/' : '/anmelden'}
                            state={{ expired: true }}
                            replace
                          />
                        }
                      />
                    ))
                  )}
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              )
            }}
          </Loaded>
        }
      />
    </Routes>
  )
}
