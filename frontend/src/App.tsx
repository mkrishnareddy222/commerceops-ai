import { Navigate, Route, Routes } from 'react-router-dom'

import { AppLayout } from './components/AppLayout'
import { RouteGuard } from './components/RouteGuard'
import { AnalyticsPage } from './pages/AnalyticsPage'
import { ApprovalsPage } from './pages/ApprovalsPage'
import { ChatPage } from './pages/ChatPage'
import { LoginPage } from './pages/LoginPage'
import { MarketPage } from './pages/MarketPage'
import { SignupPage } from './pages/SignupPage'

export default function App() {
  return (
    <Routes>
      <Route path="/login"  element={<LoginPage />} />
      <Route path="/signup" element={<SignupPage />} />

      <Route
        path="/"
        element={
          <RouteGuard>
            <AppLayout />
          </RouteGuard>
        }
      >
        <Route index element={<Navigate to="/chat" replace />} />
        <Route path="chat" element={<ChatPage />} />
        <Route
          path="approvals"
          element={
            <RouteGuard>
              <ApprovalsPage />
            </RouteGuard>
          }
        />
        <Route path="analytics"          element={<AnalyticsPage />} />
        <Route path="market-intelligence" element={<MarketPage />} />
        {/* /settings/providers redirect — now opened as overlay from header */}
        <Route path="settings/providers" element={<Navigate to="/chat" replace />} />
      </Route>

      <Route path="*" element={<Navigate to="/chat" replace />} />
    </Routes>
  )
}
