import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Badge, ErrorBox, Field, Loading, Modal, PageHeader, ReasonModal, Select, Table } from '../components/ui'
import BulkUpload from '../components/BulkUpload'
import { api, download } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { dateLabel, DOC_CATEGORIES, fileSize, labelOf } from '../utils/format'

export default function Documents() {
  const { user, isFinance, isAdmin } = useAuth()
  const [category, setCategory] = useState('')
  const [folder, setFolder] = useState('')
  const [bulk, setBulk] = useState(false)
  const [archived, setArchived] = useState(false)
  const qs = new URLSearchParams({ ...(category && { category }), ...(folder && { folder }), ...(archived && { archived: '1' }) }).toString()
  const { data, error, loading, reload } = useApi(`/api/documents${qs ? `?${qs}` : ''}`)
  const folders = useApi('/api/documents/folders')
  const refresh = () => {
    reload()
    folders.reload()
  }
  const [adding, setAdding] = useState(false)
  const [archiving, setArchiving] = useState(null)
  const [actionError, setActionError] = useState(null)

  return (
    <>
      <PageHeader
        title="Documents"
        subtitle="Agreements, receipts, statements and minutes. Files are private to logged-in members; 'Treasurer only' files are hidden from other members."
        actions={
          <>
            <button className="btn-secondary" onClick={() => setBulk(true)}>
              Upload folder
            </button>
            <button className="btn-primary" onClick={() => setAdding(true)}>
              Add document
            </button>
          </>
        }
      />
      <DriveFolder canEdit={isAdmin} />
      {folders.data?.folders.length > 0 && (
        <div className="mb-3 flex flex-wrap gap-1.5" role="group" aria-label="Folders">
          {[['', 'All folders'], ...folders.data.folders.map((f) => [f.folder, `${f.folder} (${f.count})`])].map(([k, label]) => (
            <button
              key={k || 'all'}
              onClick={() => setFolder(k)}
              className={`rounded-full px-3 py-1 text-sm ${folder === k ? 'bg-brand-700 text-white' : 'bg-white text-ink-soft ring-1 ring-brand-100 hover:ring-brand-300'}`}
            >
              {label}
            </button>
          ))}
        </div>
      )}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div className="w-56">
          <Select value={category} onChange={(e) => setCategory(e.target.value)} options={[['', 'All categories'], ...DOC_CATEGORIES]} />
        </div>
        <label className="flex items-center gap-2 text-sm text-ink-soft">
          <input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} /> Show archived
        </label>
        {folders.data && <span className="ml-auto text-sm text-ink-faint">Uploads use {fileSize(folders.data.storage_used_bytes) || '0 KB'}</span>}
      </div>
      <ErrorBox error={error || actionError} />
      {loading && !data ? (
        <Loading />
      ) : (
        <Table head={['Document', 'Category', 'Linked to', 'Date', 'Added by', '']} empty="No documents yet.">
          {(data || []).map((d) => (
            <tr key={d.id}>
              <td className="td">
                {d.source === 'link' ? (
                  <a href={d.url} target="_blank" rel="noreferrer" className="font-medium text-brand-600 hover:underline">
                    {d.title} ↗
                  </a>
                ) : (
                  <button
                    className="font-medium text-brand-600 hover:underline"
                    onClick={() => download(`/api/documents/${d.id}/download`, d.filename).catch(setActionError)}
                  >
                    {d.title}
                  </button>
                )}
                <div className="text-xs text-ink-faint">
                  {d.folder && <span className="mr-1 text-brand-600">{d.folder} /</span>}
                  {d.source === 'link' ? 'Link' : `${d.filename}, ${fileSize(d.size_bytes)}`}
                  {d.visibility === 'finance' && (
                    <span className="ml-2">
                      <Badge kind="pending">Treasurer only</Badge>
                    </span>
                  )}
                </div>
              </td>
              <td className="td">{labelOf(DOC_CATEGORIES, d.category)}</td>
              <td className="td text-xs">
                {d.member_name && <div>{d.member_name}</div>}
                {d.investment_id && <Link className="text-brand-600 underline" to={`/investments/${d.investment_id}`}>{d.investment_name}</Link>}
                {d.meeting_id && <Link className="text-brand-600 underline" to={`/meetings/${d.meeting_id}`}>{d.meeting_title}</Link>}
                {!d.member_name && !d.investment_id && !d.meeting_id && '—'}
              </td>
              <td className="td">{dateLabel(d.document_date || d.created_at)}</td>
              <td className="td">{d.uploaded_by}</td>
              <td className="td text-right">
                {!d.archived && (isFinance || d.uploaded_by === user.member_name) && (
                  <button className="btn-secondary px-2 py-1" onClick={() => setArchiving(d)}>
                    Archive
                  </button>
                )}
              </td>
            </tr>
          ))}
        </Table>
      )}
      {bulk && <BulkUpload onClose={() => setBulk(false)} onDone={refresh} />}
      {adding && (
        <AddDocument
          onClose={() => setAdding(false)}
          onSaved={() => {
            setAdding(false)
            reload()
          }}
        />
      )}
      {archiving && (
        <ReasonModal
          title={`Archive "${archiving.title}"`}
          confirmLabel="Archive"
          onClose={() => setArchiving(null)}
          onSubmit={async (reason) => {
            try {
              await api.post(`/api/documents/${archiving.id}/archive`, { reason })
              reload()
            } catch (err) {
              setActionError(err)
            }
            setArchiving(null)
          }}
        />
      )}
    </>
  )
}

// The group's shared Google Drive folder: one link every member can open.
function DriveFolder({ canEdit }) {
  const { data, reload } = useApi('/api/settings')
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState(null)
  const url = data?.drive_folder_url

  async function save(e) {
    e.preventDefault()
    const value = new FormData(e.currentTarget).get('url')
    try {
      await api.put('/api/settings', { drive_folder_url: value })
      setEditing(false)
      setError(null)
      reload()
      window.dispatchEvent(new Event('faff:settings'))
    } catch (err) {
      setError(err)
    }
  }

  async function remove() {
    if (!window.confirm('Remove the Drive folder link? Members will no longer see the button. The folder itself stays in Google Drive.')) return
    try {
      await api.put('/api/settings', { drive_folder_url: '' })
      setEditing(false)
      setError(null)
      reload()
      window.dispatchEvent(new Event('faff:settings'))
    } catch (err) {
      setError(err)
    }
  }

  if (!url && !canEdit) return null
  return (
    <section className="mb-6 rounded-2xl bg-brand-800 p-5 text-white" style={{ backgroundImage: 'var(--stitch-bg)' }}>
      {editing || (!url && canEdit) ? (
        <form onSubmit={save}>
          <h2 className="text-lg font-bold text-white">Group documents folder</h2>
          <p className="mb-3 mt-1 text-sm text-brand-100">
            Paste the link to the Google Drive folder that holds the group's documents. In Drive: right-click the folder, Share, then Copy link.
          </p>
          {error && <p className="mb-2 rounded bg-flag-50 px-2 py-1 text-sm text-flag-700">{error.message}</p>}
          <div className="flex flex-col gap-2 sm:flex-row">
            <input name="url" type="url" defaultValue={url || ''} placeholder="https://drive.google.com/drive/folders/…" className="input flex-1" required={!url} />
            <button className="btn-gold">Save link</button>
            {url && (
              <button type="button" className="btn-secondary" onClick={() => setEditing(false)}>
                Cancel
              </button>
            )}
          </div>
        </form>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-white">Group documents folder</h2>
            <p className="mt-1 text-sm text-brand-100">Agreements, receipts, statements and minutes, kept together in Google Drive.</p>
            {error && <p className="mt-2 rounded bg-flag-50 px-2 py-1 text-sm text-flag-700">{error.message}</p>}
          </div>
          <div className="flex flex-wrap gap-2">
            <a href={url} target="_blank" rel="noreferrer" className="btn-gold">
              Open Google Drive folder ↗
            </a>
            {canEdit && (
              <>
                <button className="btn-secondary" onClick={() => setEditing(true)}>
                  Change link
                </button>
                <button className="btn-secondary border-flag-500/40 text-flag-700 hover:border-flag-500 hover:bg-flag-50" onClick={remove}>
                  Remove link
                </button>
              </>
            )}
          </div>
        </div>
      )}
    </section>
  )
}

export function AddDocument({ onClose, onSaved, preset = {} }) {
  const [source, setSource] = useState('upload')
  const [error, setError] = useState(null)
  const [dupe, setDupe] = useState(false)
  const investments = useApi('/api/investments')
  const meetings = useApi('/api/meetings')

  async function onSubmit(e) {
    e.preventDefault()
    const fd = new FormData(e.currentTarget)
    Object.entries(preset).forEach(([k, v]) => fd.set(k, v))
    try {
      if (source === 'upload') {
        if (dupe) fd.set('confirm_duplicate', 'true')
        await api.upload('/api/documents', fd)
      } else {
        const body = Object.fromEntries([...fd.entries()].filter(([k, v]) => v !== '' && k !== 'file'))
        for (const k of ['investment_id', 'meeting_id', 'member_id']) if (body[k]) body[k] = Number(body[k])
        await api.post('/api/documents', body)
      }
      onSaved()
    } catch (err) {
      if (err.status === 409) setDupe(true)
      setError(err)
    }
  }

  return (
    <Modal title="Add document" onClose={onClose}>
      <ErrorBox error={error} />
      <form onSubmit={onSubmit}>
        <div className="mb-3 grid grid-cols-2 gap-2">
          {[
            ['upload', 'Upload a file'],
            ['link', 'Google Drive / web link'],
          ].map(([k, label]) => (
            <button
              type="button"
              key={k}
              onClick={() => setSource(k)}
              className={`rounded-lg border px-3 py-2 text-sm ${source === k ? 'border-brand-600 bg-brand-50 font-medium text-brand-700' : 'border-brand-100'}`}
            >
              {label}
            </button>
          ))}
        </div>
        {source === 'upload' ? (
          <Field label="File" hint="PDF, image, Word, Excel, CSV or text. Up to 5 MB; bigger files go on Google Drive.">
            <input name="file" type="file" className="input" accept=".pdf,.jpg,.jpeg,.png,.webp,.heic,.docx,.xlsx,.csv,.txt" required />
          </Field>
        ) : (
          <Field label="Link" hint="In Google Drive use Share → 'Restricted' or specific people, then Copy link.">
            <input name="url" type="url" className="input" placeholder="https://drive.google.com/…" required />
          </Field>
        )}
        <Field label="Title">
          <input name="title" className="input" minLength={2} required />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Category">
            <Select name="category" defaultValue={preset.category || 'other'} options={DOC_CATEGORIES} />
          </Field>
          <Field label="Document date">
            <input name="document_date" type="date" className="input" />
          </Field>
        </div>
        <Field label="Who can see it">
          <Select name="visibility" options={[['members', 'All members'], ['finance', 'Treasurer, Super Admin and me only']]} />
        </Field>
        {!preset.investment_id && !preset.meeting_id && (
          <div className="grid grid-cols-2 gap-3">
            <Field label="Investment (optional)">
              <Select name="investment_id" options={[['', '—'], ...(investments.data || []).map((i) => [i.id, i.name])]} />
            </Field>
            <Field label="Meeting (optional)">
              <Select name="meeting_id" options={[['', '—'], ...(meetings.data || []).map((m) => [m.id, m.title])]} />
            </Field>
          </div>
        )}
        <Field label="Description (optional)">
          <input name="description" className="input" />
        </Field>
        {dupe && <p className="mb-3 text-sm text-marigold-700">Press Save again to store a second copy anyway.</p>}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button className="btn-primary">Save</button>
        </div>
      </form>
    </Modal>
  )
}
