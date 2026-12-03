import { Navigate, Route, Routes } from 'react-router-dom'
import { Loading } from './components/ui'
import AppLayout from './layouts/AppLayout'
import Account from './pages/Account'
import Collection from './pages/Collection'
import AcceptInvite from './pages/AcceptInvite'
import Admin from './pages/Admin'
import Dashboard from './pages/Dashboard'
import Documents from './pages/Documents'
import Expenses from './pages/Expenses'
import InvestmentDetail from './pages/InvestmentDetail'
import Investments from './pages/Investments'
import Ledger from './pages/Ledger'
import Login from './pages/Login'
import MeetingDetail from './pages/MeetingDetail'
import Meetings from './pages/Meetings'
import MemberDetail from './pages/MemberDetail'
import Members from './pages/Members'
import Notifications from './pages/Notifications'
import Payments from './pages/Payments'
import ProposalDetail from './pages/ProposalDetail'
import Proposals from './pages/Proposals'
import Reports from './pages/Reports'
import Yearly from './pages/Yearly'
import { useAuth } from './services/auth'

export default function App() {
  const { user, loading, isFinance } = useAuth()
  if (loading) return <Loading />

  if (!user) {
    return (
      <Routes>
        <Route path="/accept-invite" element={<AcceptInvite />} />
        <Route path="*" element={<Login />} />
      </Routes>
    )
  }

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Dashboard />} />
        <Route path="members" element={<Members />} />
        <Route path="members/:id" element={<MemberDetail />} />
        <Route path="this-month" element={<Collection />} />
        <Route path="yearly" element={<Yearly />} />
        <Route path="payments" element={<Payments />} />
        <Route path="expenses" element={<Expenses />} />
        <Route path="ledger" element={<Ledger />} />
        <Route path="proposals" element={<Proposals />} />
        <Route path="proposals/:id" element={<ProposalDetail />} />
        <Route path="investments" element={<Investments />} />
        <Route path="investments/:id" element={<InvestmentDetail />} />
        <Route path="documents" element={<Documents />} />
        <Route path="meetings" element={<Meetings />} />
        <Route path="meetings/:id" element={<MeetingDetail />} />
        <Route path="notifications" element={<Notifications />} />
        <Route path="account" element={<Account />} />
        <Route path="reports" element={<Reports />} />
        {isFinance && <Route path="admin" element={<Admin />} />}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
