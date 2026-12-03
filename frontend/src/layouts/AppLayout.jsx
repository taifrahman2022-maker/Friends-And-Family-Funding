import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../services/auth'
import { ROLE_LABELS } from '../utils/format'

const NAV = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/members', label: 'Members' },
  { to: '/payments', label: 'Payments' },
  { to: '/expenses', label: 'Expenses' },
  { to: '/ledger', label: 'Ledger' },
  { to: '/proposals', label: 'Voting' },
  { to: '/investments', label: 'Investments' },
  { to: '/reports', label: 'Reports' },
  { to: '/admin', label: 'Admin', finance: true },
]

export default function AppLayout() {
  const { user, logout, isFinance } = useAuth()
  const [open, setOpen] = useState(false)
  const links = NAV.filter((n) => !n.finance || isFinance)

  const nav = (
    <nav className="flex flex-col gap-1">
      {links.map((n) => (
        <NavLink
          key={n.to}
          to={n.to}
          end={n.end}
          onClick={() => setOpen(false)}
          className={({ isActive }) =>
            `rounded-lg px-3 py-2 text-sm font-medium ${isActive ? 'bg-white/15 text-white' : 'text-brand-100 hover:bg-white/10 hover:text-white'}`
          }
        >
          {n.label}
        </NavLink>
      ))}
    </nav>
  )

  const footer = (
    <div className="mt-auto border-t border-white/10 pt-4 text-sm">
      <div className="truncate font-medium text-white">{user.member_name || user.email}</div>
      <div className="text-xs text-brand-100">{ROLE_LABELS[user.role]}</div>
      <button onClick={logout} className="mt-2 text-xs text-brand-100 underline hover:text-white">
        Log out
      </button>
    </div>
  )

  return (
    <div className="min-h-screen lg:flex">
      {/* Desktop sidebar */}
      <aside className="hidden w-60 shrink-0 flex-col gap-6 bg-brand-900 p-4 lg:flex">
        <div className="text-lg font-semibold leading-tight text-white">
          Friends And Family
          <br />
          Funding
        </div>
        {nav}
        {footer}
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-40 flex items-center justify-between bg-brand-900 px-4 py-3 lg:hidden">
        <span className="font-semibold text-white">FAFF</span>
        <button className="text-white" onClick={() => setOpen(!open)} aria-label="Menu">
          ☰
        </button>
      </header>
      {open && (
        <div className="fixed inset-0 z-30 flex flex-col gap-6 bg-brand-900 p-4 pt-16 lg:hidden">
          {nav}
          {footer}
        </div>
      )}

      <main className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6">
        <Outlet />
      </main>
    </div>
  )
}
