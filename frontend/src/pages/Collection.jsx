import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge, ErrorBox, Loading } from '../components/ui'
import { useApi } from '../services/useApi'
import { bdt, dateLabel, monthLabel } from '../utils/format'
import RecordPayment from '../components/RecordPayment'
import { t } from '../i18n/index'
import { tr } from '../i18n/tr'

function shiftMonth(ym, n) {
  const [y, m] = ym.split('-').map(Number)
  const d = new Date(Date.UTC(y, m - 1 + n, 1))
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}`
}

// The stitched progress line: green running stitches for money collected, faint ones for what's left.
function StitchProgress({ value, max }) {
  const pct = max > 0 ? Math.min(100, (value / max) * 100) : 0
  return (
    <div className="relative h-4 w-full overflow-hidden rounded-full bg-brand-50 ring-1 ring-inset ring-brand-100" role="img" aria-label={`${Math.round(pct)}% collected`}>
      <div className="absolute inset-y-0 left-0 rounded-full bg-brand-600 transition-[width] duration-700" style={{ width: `${pct}%` }} />
      <div className="absolute inset-x-2 top-1/2 h-0 -translate-y-1/2 border-t-2 border-dashed border-white/70" />
    </div>
  )
}

function WindowNote({ w }) {
  if (!w) return null
  return w.open ? (
    <p className="rounded-lg bg-marigold-50 px-3 py-2 text-[15px] text-marigold-700 ring-1 ring-inset ring-marigold-100">
      {tr('Collection window is open until {date}: {n} day(s) left for the accountant to record payments.', { date: <b>{dateLabel(w.end)}</b>, n: w.days_left })}
    </p>
  ) : (
    <p className="rounded-lg bg-white px-3 py-2 text-[15px] text-ink-soft ring-1 ring-inset ring-brand-100">
      {tr('The accountant records payments from the {start}th to the {end}th. Next window opens {date}.', { start: w.start_day, end: w.end_day, date: <b>{dateLabel(w.next_open)}</b> })}
    </p>
  )
}

export default function Collection() {
  return <CollectionBoard />
}

export function CollectionBoard({ compact = false }) {
  const [month, setMonth] = useState(null) // null = always the current month, so the list is fresh each month
  const { data, error, loading, reload } = useApi(`/api/collection${month ? `?month=${month}` : ''}`)
  const [recording, setRecording] = useState(null)

  if (loading && !data) return <Loading />
  if (error) return <ErrorBox error={error} />
  const tot = data.totals

  return (
    <>
      <div className="mb-6 grid gap-5 lg:grid-cols-[1fr_auto] lg:items-end">
        <div>
          <div className="flex items-center gap-2 text-[15px] text-ink-soft">
            <button className="btn-secondary px-2.5 py-1" onClick={() => setMonth(shiftMonth(data.month, -1))} aria-label="Previous month">
              ‹
            </button>
            <span>{data.is_current ? t("This month") : t("Viewing")}</span>
            <button className="btn-secondary px-2.5 py-1" onClick={() => setMonth(shiftMonth(data.month, 1))} aria-label="Next month">
              ›
            </button>
            {!data.is_current && (
              <button className="text-brand-600 underline" onClick={() => setMonth(null)}>
                {t("Back to this month")}
              </button>
            )}
          </div>
          <h1 className={`mt-2 font-bold leading-none text-brand-800 ${compact ? 'text-[34px]' : 'text-[44px]'}`}>{monthLabel(data.month)}</h1>
          <p className="mt-2 text-[17px] text-ink-soft">
            {tr('{collected} of {expected} collected. {paid} of {members} members have paid in full.', { collected: <b className="text-brand-700">{bdt(tot.collected)}</b>, expected: bdt(tot.expected), paid: tot.paid, members: tot.members })}
          </p>
        </div>
        <div className="text-right text-[15px] text-ink-soft lg:min-w-[220px]">
          <div className="text-[13px]">{t("Still to collect")}</div>
          <div className={`text-3xl font-bold tabular-nums ${Number(tot.remaining) > 0 ? 'text-marigold-700' : 'text-brand-600'}`}>{bdt(tot.remaining)}</div>
        </div>
      </div>
      <StitchProgress value={Number(tot.collected)} max={Number(tot.expected)} />
      <div className="my-5">{data.is_current && <WindowNote w={data.window} />}</div>

      <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {data.rows.map((r) => (
          <li key={r.member_id} className="card flex flex-col gap-2">
            <div className="flex items-start justify-between gap-2">
              <Link to={`/members/${r.member_id}`} className="text-[17px] font-semibold text-brand-800 hover:underline">
                {r.member}
              </Link>
              <Badge kind={r.status}>{r.status}</Badge>
            </div>
            <div className="flex items-baseline justify-between">
              <span className="text-2xl font-bold tabular-nums">
                {bdt(r.paid)} <span className="text-base font-medium text-ink-faint">/ {bdt(r.amount_due)}</span>
              </span>
              {r.kind === 'booster' && <Badge kind="booster">{t("Booster")}</Badge>}
            </div>
            <div className="stitch" />
            <dl className="grid grid-cols-2 gap-y-1 text-sm text-ink-soft">
              <dt>{t("Total outstanding")}</dt>
              <dd className={`text-right tabular-nums ${Number(r.total_outstanding) > 0 ? 'font-semibold text-flag-500' : ''}`}>{bdt(r.total_outstanding)}</dd>
              {Number(r.credit) > 0 && (
                <>
                  <dt>{t("Paid in advance")}</dt>
                  <dd className="text-right tabular-nums">{bdt(r.credit)}</dd>
                </>
              )}
              {r.pending_count > 0 && (
                <>
                  <dt>{t("Awaiting check")}</dt>
                  <dd className="text-right tabular-nums text-marigold-700">{bdt(r.pending_amount)}</dd>
                </>
              )}
              <dt>{t("Last paid")}</dt>
              <dd className="text-right">{r.last_paid_on ? dateLabel(r.last_paid_on) : '—'}</dd>
            </dl>
            {data.can_record && Number(r.total_outstanding) > 0 && (
              <button className="btn-primary mt-1" onClick={() => setRecording(r)}>
                {t("Receive money")}
              </button>
            )}
          </li>
        ))}
      </ul>

      {recording && (
        <RecordPayment
          window={data.window}
          preset={{
            member_id: recording.member_id,
            member_name: recording.member,
            amount: Number(recording.remaining) > 0 ? recording.remaining : recording.total_outstanding,
            for_period: Number(recording.remaining) > 0 ? data.month : undefined,
          }}
          onClose={() => setRecording(null)}
          onSaved={() => {
            setRecording(null)
            reload()
          }}
        />
      )}
    </>
  )
}
