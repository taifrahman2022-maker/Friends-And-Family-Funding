import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { api } from '../services/api'
import { useAuth } from '../services/auth'
import { ROLE_LABELS } from '../utils/format'

// Grouped by what people come here to do: money first, then the group's shared life.
const GROUPS = [
  {
    name: 'Money',
    items: [
      { to: '/', label: 'Dashboard', end: true },
      { to: '/this-month', label: 'This month' },
      { to: '/payments', label: 'Payment history' },
      { to: '/yearly', label: 'Yearly summary' },
      { to: '/ledger', label: 'Ledger' },
      { to: '/expenses', label: 'Expenses' },
      { to: '/reports', label: 'Reports' },
    ],
  },
  {
    name: 'Group',
    items: [
      { to: '/members', label: 'Members' },
      { to: '/proposals', label: 'Voting' },
      { to: '/investments', label: 'Investments' },
      { to: '/meetings', label: 'Meetings' },
      { to: '/documents', label: 'Documents' },
      { to: '/notifications', label: 'Notifications', badge: true },
    ],
  },
  { name: 'Manage', finance: true, items: [{ to: '/admin', label: 'Admin' }] },
]

export function TakaSeal({ size = 40 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden="true">
      <circle cx="20" cy="20" r="19" fill="#145E42" />
      <circle cx="20" cy="20" r="14.5" fill="none" stroke="#E3A13A" strokeWidth="1.6" strokeDasharray="3 2.4" />
      <text x="20" y="26.5" textAnchor="middle" fontSize="18" fontWeight="700" fill="#E3A13A" fontFamily="Hind Siliguri, sans-serif">
        ৳
      </text>
    </svg>
  )
}

export default function AppLayout() {
  const { user, logout, isFinance } = useAuth()
  const [open, setOpen] = useState(false)
  const [unread, setUnread] = useState(0)
  const [driveUrl, setDriveUrl] = useState(null)

  useEffect(() => {
    const load = () => api.get('/api/settings').then((s) => setDriveUrl(s.drive_folder_url)).catch(() => {})
    load()
    window.addEventListener('faff:settings', load)
    return () => window.removeEventListener('faff:settings', load)
  }, [])

  // Check for new notifications every minute, and right after they are read
  useEffect(() => {
    const load = () => api.get('/api/notifications?unread=1').then((d) => setUnread(d.unread)).catch(() => {})
    load()
    const t = setInterval(load, 60000)
    window.addEventListener('faff:notifications', load)
    return () => {
      clearInterval(t)
      window.removeEventListener('faff:notifications', load)
    }
  }, [])

  const nav = (
    <nav className="flex flex-col gap-5">
      {GROUPS.filter((g) => !g.finance || isFinance).map((g) => (
        <div key={g.name}>
          <div className="mb-1.5 px-3 text-[13px] font-medium text-brand-300">{g.name}</div>
          <div className="flex flex-col gap-0.5">
            {g.items.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                end={n.end}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  `flex items-center justify-between rounded-lg px-3 py-2 text-[15px] font-medium transition-colors ${
                    isActive ? 'bg-marigold-500 text-brand-900' : 'text-brand-50 hover:bg-white/10'
                  }`
                }
              >
                {n.label}
                {n.badge && unread > 0 && <span className="rounded-full bg-flag-500 px-2 text-xs font-bold text-white">{unread}</span>}
              </NavLink>
            ))}
            {g.name === 'Group' && driveUrl && (
              <a
                href={driveUrl}
                target="_blank"
                rel="noreferrer"
                className="flex items-center justify-between rounded-lg px-3 py-2 text-[15px] font-medium text-brand-50 hover:bg-white/10"
              >
                Drive folder
                <span aria-hidden="true" className="text-marigold-400">↗</span>
              </a>
            )}
          </div>
        </div>
      ))}
    </nav>
  )

  const footer = (
    <div className="mt-auto">
      <div className="stitch-light mb-4" />
      <div className="truncate font-semibold text-white">{user.member_name || user.email}</div>
      <div className="text-sm text-marigold-400">{ROLE_LABELS[user.role]}</div>
      <button onClick={logout} className="mt-2 text-sm text-brand-200 underline-offset-2 hover:text-white hover:underline">
        Log out
      </button>
    </div>
  )

  const brand = (
    <div className="flex items-center gap-3">
      <TakaSeal />
      <div className="leading-tight">
        <div className="text-[17px] font-bold text-white">Friends And Family</div>
        <div className="text-[13px] text-marigold-400">Funding circle</div>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen lg:flex">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col gap-6 overflow-y-auto bg-brand-800 p-5 lg:flex">
        {brand}
        <div className="stitch-light" />
        {nav}
        {footer}
      </aside>

      <header className="sticky top-0 z-40 flex items-center justify-between bg-brand-800 px-4 py-3 lg:hidden">
        <div className="flex items-center gap-2">
          <TakaSeal size={32} />
          <span className="font-bold text-white">FAFF</span>
          {unread > 0 && <span className="rounded-full bg-flag-500 px-2 text-xs font-bold text-white">{unread}</span>}
        </div>
        <button className="rounded-lg px-3 py-1.5 text-white ring-1 ring-white/30" onClick={() => setOpen(!open)} aria-expanded={open} aria-label="Menu">
          {open ? 'Close' : 'Menu'}
        </button>
      </header>
      {open && (
        <div className="fixed inset-0 z-30 flex flex-col gap-6 overflow-y-auto bg-brand-800 p-5 pt-20 lg:hidden">
          {nav}
          {footer}
        </div>
      )}

      <main className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-8">
        <Outlet />
      </main>
    </div>
  )
}
