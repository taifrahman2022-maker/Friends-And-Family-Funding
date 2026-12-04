import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import BulkUpload from '../components/BulkUpload'
import Lightbox from '../components/Lightbox'
import { ErrorBox, Field, Loading, Modal, PageHeader, Select } from '../components/ui'
import { api, apiUrl, download } from '../services/api'
import { useAuth } from '../services/auth'
import { useApi } from '../services/useApi'
import { dateLabel, DOC_CATEGORIES, fileSize } from '../utils/format'
import { t } from '../i18n/index'

const ext = (d) => (d.filename || d.url || '').split('.').pop().toLowerCase().slice(0, 4)

export default function Documents() {
  const { isFinance, isAdmin } = useAuth()
  const [folder, setFolder] = useState('') // '' = everything at the top level
  const folders = useApi('/api/documents/folders')
  const qs = folder ? `?folder=${encodeURIComponent(folder)}&exact=1` : '?unfiled=1'
  const docs = useApi(`/api/documents${qs}`)
  const [links, setLinks] = useState({})
  const [viewer, setViewer] = useState(null)
  const [selecting, setSelecting] = useState(false)
  const [selected, setSelected] = useState(new Set())
  const [modal, setModal] = useState(null) // upload | link | newFolder | deleteAll
  const [error, setError] = useState(null)
  const [notice, setNotice] = useState(null)

  const refresh = () => {
    docs.reload()
    folders.reload()
  }

  // signed addresses so pictures can show in <img> tags and the gallery
  useEffect(() => {
    const ids = (docs.data || []).filter((d) => d.source === 'upload').map((d) => d.id)
    if (!ids.length) return setLinks({})
    api.post('/api/documents/view-links', { ids }).then(setLinks).catch(() => setLinks({}))
  }, [docs.data])

  useEffect(() => {
    setSelected(new Set())
    setSelecting(false)
  }, [folder])

  const all = folders.data?.folders || []
  const children = all.filter((f) => (folder ? f.folder.startsWith(folder + '/') && f.depth === folder.split('/').length : f.depth === 0))
  const items = docs.data || []
  const images = useMemo(
    () =>
      items
        .filter((d) => d.is_image && links[d.id])
        .map((d) => ({ id: d.id, title: d.title, folder: d.folder, filename: d.filename, full: apiUrl(links[d.id].full), thumb: apiUrl(links[d.id].thumb) })),
    [items, links],
  )
  const crumbs = folder ? folder.split('/').map((p, i, arr) => [arr.slice(0, i + 1).join('/'), p]) : []
  const current = all.find((f) => f.folder === folder)

  async function act(fn, message) {
    setError(null)
    try {
      const r = await fn()
      setNotice(typeof message === 'function' ? message(r) : message)
      refresh()
    } catch (err) {
      setError(err)
    }
  }

  function openFile(d) {
    if (d.source === 'link') return window.open(d.url, '_blank', 'noopener')
    if (d.is_image) {
      const i = images.findIndex((x) => x.id === d.id)
      if (i >= 0) return setViewer(i)
    }
    if (links[d.id] && ['pdf', 'txt', 'gif'].includes(ext(d))) return window.open(apiUrl(links[d.id].full), '_blank', 'noopener')
    download(`/api/documents/${d.id}/download`, d.filename).catch(setError)
  }

  function toggle(id) {
    const next = new Set(selected)
    next.has(id) ? next.delete(id) : next.add(id)
    setSelected(next)
  }

  return (
    <>
      <PageHeader
        title="Documents"
        subtitle="One folder per member, plus any folders you need. Tap a photo to open the gallery."
        actions={
          <>
            {isFinance && (
              <button className="btn-secondary" onClick={() => setModal('newFolder')}>
                {t("New folder")}
              </button>
            )}
            <button className="btn-secondary" onClick={() => setModal('link')}>
              {t("Add link")}
            </button>
            <button className="btn-primary" onClick={() => setModal('upload')}>
              {t("Upload")}{' '} {folder ? `to ${folder.split('/').pop()}` : t("files or folder")}
            </button>
          </>
        }
      />
      <DriveFolder canEdit={isAdmin} />
      <ErrorBox error={error} />
      {notice && (
        <p className="mb-4 rounded-lg bg-brand-50 px-3 py-2 text-[15px] text-brand-800 ring-1 ring-inset ring-brand-100">
          {notice}{' '}
          <button className="ml-2 text-sm underline" onClick={() => setNotice(null)}>
            {t("OK")}
          </button>
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
        {/* folder list */}
        <aside className="lg:sticky lg:top-6 lg:self-start">
          <div className="flex gap-1.5 overflow-x-auto pb-2 lg:flex-col lg:overflow-visible">
            <FolderButton active={!folder} onClick={() => setFolder('')} label="All folders" count={null} />
            {all.map((f) => (
              <FolderButton
                key={f.folder}
                active={folder === f.folder}
                onClick={() => setFolder(f.folder)}
                label={f.folder.split('/').pop()}
                depth={f.depth}
                count={f.total}
                member={Boolean(f.member_id)}
              />
            ))}
          </div>
          {isFinance && (
            <button
              className="mt-2 hidden w-full rounded-lg border-2 border-dashed border-brand-200 px-3 py-2 text-left text-sm text-brand-700 hover:border-brand-400 lg:block"
              onClick={() =>
                act(
                  () => api.post('/api/documents/folders/members'),
                  (r) => (r.created.length ? `Created ${r.created.length} member folder${r.created.length === 1 ? '' : 's'}.` : 'Every member already has a folder.'),
                )
              }
            >
              {t("+ Create a folder for each member")}
            </button>
          )}
          {folders.data && (
            <p className="mt-3 hidden text-[13px] text-ink-faint lg:block">
              {t("Uploads use")}{' '} {fileSize(folders.data.storage_used_bytes) || t("0 KB")}{t(". Up to")}{' '} {folders.data.max_upload_mb} {t("MB per file.")}
            </p>
          )}
        </aside>

        {/* folder contents */}
        <section className="min-w-0">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <nav className="flex flex-wrap items-center gap-1 text-[15px]" aria-label="Folder path">
              <button className={folder ? 'text-brand-600 hover:underline' : 'font-semibold'} onClick={() => setFolder('')}>
                {t("All folders")}
              </button>
              {crumbs.map(([path, name]) => (
                <span key={path} className="flex items-center gap-1">
                  <span className="text-ink-faint">/</span>
                  <button className={path === folder ? 'font-semibold' : 'text-brand-600 hover:underline'} onClick={() => setFolder(path)}>
                    {name}
                  </button>
                </span>
              ))}
            </nav>
            <div className="flex flex-wrap gap-2">
              {isAdmin && items.length > 0 && (
                <button className="btn-secondary px-2.5 py-1 text-sm" onClick={() => setSelecting(!selecting)}>
                  {selecting ? t("Cancel") : t("Select")}
                </button>
              )}
              {isAdmin && selecting && selected.size > 0 && (
                <button
                  className="btn-danger px-2.5 py-1 text-sm"
                  onClick={() =>
                    window.confirm(`Delete ${selected.size} file${selected.size === 1 ? '' : 's'} permanently? This cannot be undone.`) &&
                    act(() => api.post('/api/documents/delete', { ids: [...selected] }), (r) => `Deleted ${r.deleted} file${r.deleted === 1 ? '' : 's'}.${r.kept ? ` ${r.kept} payment receipt(s) were kept.` : ''}`)
                  }
                >
                  {t("Delete")}{' '} {selected.size}
                </button>
              )}
              {isAdmin && folder && current && (
                <button
                  className="btn-secondary border-flag-500/40 px-2.5 py-1 text-sm text-flag-700 hover:bg-flag-50"
                  onClick={() =>
                    window.confirm(`Delete the folder "${folder}" and all ${current.total} file(s) in it? This cannot be undone.`) &&
                    act(
                      () => api.delete(`/api/documents/folders?name=${encodeURIComponent(folder)}`),
                      (r) => {
                        setFolder(folder.split('/').slice(0, -1).join('/'))
                        return `Folder deleted with ${r.deleted} file${r.deleted === 1 ? '' : 's'}.${r.kept ? ` ${r.kept} payment receipt(s) were kept.` : ''}`
                      },
                    )
                  }
                >
                  {t("Delete folder")}
                </button>
              )}
            </div>
          </div>

          {children.length > 0 && (
            <ul className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
              {children.map((f) => (
                <li key={f.folder}>
                  <button onClick={() => setFolder(f.folder)} className="card flex w-full items-center gap-3 text-left hover:border-brand-300">
                    <FolderIcon member={Boolean(f.member_id)} />
                    <span className="min-w-0">
                      <span className="block truncate font-semibold text-brand-800">{f.folder.split('/').pop()}</span>
                      <span className="text-[13px] text-ink-faint">
                        {f.total} {t("file")}{f.total === 1 ? '' : 's'}
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}

          {docs.loading && !docs.data ? (
            <Loading />
          ) : items.length === 0 ? (
            children.length === 0 && (
              <div className="rounded-xl border-2 border-dashed border-brand-200 bg-white/60 p-8 text-center">
                <p className="text-[17px] font-semibold text-brand-800">{folder ? t("This folder is empty") : t("No documents yet")}</p>
                <p className="mt-1 text-[15px] text-ink-soft">
                  {isFinance && !folder ? t("Start by creating a folder for each member, then upload into them.") : t("Upload photos, PDFs or a whole Google Drive folder.")}
                </p>
                <div className="mt-4 flex flex-wrap justify-center gap-2">
                  {isFinance && !folder && (
                    <button className="btn-secondary" onClick={() => act(() => api.post('/api/documents/folders/members'), (r) => `Created ${r.created.length} member folders.`)}>
                      {t("Create member folders")}
                    </button>
                  )}
                  <button className="btn-primary" onClick={() => setModal('upload')}>
                    {t("Upload here")}
                  </button>
                </div>
              </div>
            )
          ) : (
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
              {items.map((d) => (
                <li key={d.id} className="relative">
                  {selecting && (
                    <input
                      type="checkbox"
                      className="absolute left-2 top-2 z-10 h-5 w-5 accent-flag-500"
                      checked={selected.has(d.id)}
                      onChange={() => toggle(d.id)}
                      aria-label={`Select ${d.title}`}
                    />
                  )}
                  <button
                    onClick={() => (selecting ? toggle(d.id) : openFile(d))}
                    className={`group block w-full overflow-hidden rounded-xl border bg-white text-left shadow-card transition-colors ${selected.has(d.id) ? 'border-flag-500 ring-2 ring-flag-500/30' : 'border-brand-100 hover:border-brand-300'}`}
                  >
                    <div className="flex aspect-[4/3] items-center justify-center overflow-hidden bg-brand-50">
                      {d.is_image && links[d.id] ? (
                        <img src={apiUrl(links[d.id].thumb)} alt="" loading="lazy" className="h-full w-full object-cover transition-transform group-hover:scale-[1.03]" />
                      ) : (
                        <span className="rounded-lg bg-white px-3 py-2 text-lg font-bold uppercase text-brand-700 ring-1 ring-brand-100">
                          {d.source === 'link' ? t("Link") : ext(d)}
                        </span>
                      )}
                    </div>
                    <div className="px-3 py-2">
                      <div className="truncate text-[15px] font-medium text-ink" title={d.title}>
                        {d.title}
                      </div>
                      <div className="text-[13px] text-ink-faint">
                        {d.source === 'link' ? t("Opens in a new tab") : fileSize(d.size_bytes)}
                        {d.visibility === 'finance' && t(", treasurer and admins only")}
                      </div>
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}

          {isAdmin && (
            <div className="mt-10">
              <div className="stitch mb-4" />
              <button className="text-sm text-flag-700 underline-offset-2 hover:underline" onClick={() => setModal('deleteAll')}>
                {t("Delete all documents…")}
              </button>
            </div>
          )}
        </section>
      </div>

      {viewer !== null && images.length > 0 && <Lightbox items={images} index={viewer} onIndex={setViewer} onClose={() => setViewer(null)} />}
      {modal === 'upload' && <BulkUpload baseFolder={folder} maxMb={folders.data?.max_upload_mb || 50} onClose={() => setModal(null)} onDone={refresh} />}
      {modal === 'link' && (
        <AddDocument
          linkOnly
          preset={folder ? { folder } : {}}
          onClose={() => setModal(null)}
          onSaved={() => {
            setModal(null)
            refresh()
          }}
        />
      )}
      {modal === 'newFolder' && (
        <NewFolder
          parent={folder}
          onClose={() => setModal(null)}
          onSaved={(name) => {
            setModal(null)
            refresh()
            setFolder(name)
          }}
        />
      )}
      {modal === 'deleteAll' && (
        <DeleteAll
          onClose={() => setModal(null)}
          onDone={(r) => {
            setModal(null)
            setFolder('')
            setNotice(`Deleted ${r.deleted} file${r.deleted === 1 ? '' : 's'}.${r.kept ? ` ${r.kept} payment receipt(s) attached to payments were kept.` : ''}`)
            refresh()
          }}
        />
      )}
    </>
  )
}

function FolderIcon({ member }) {
  return (
    <svg width="34" height="28" viewBox="0 0 34 28" aria-hidden="true" className="shrink-0">
      <path d="M2 5a3 3 0 0 1 3-3h8l3 3h13a3 3 0 0 1 3 3v15a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3z" fill={member ? '#145E42' : '#A9D0BB'} />
      <path d="M5 11h24" stroke={member ? '#E3A13A' : '#FFFFFF'} strokeWidth="1.6" strokeDasharray="3 2.4" />
    </svg>
  )
}

function FolderButton({ active, onClick, label, count, depth = 0, member }) {
  return (
    <button
      onClick={onClick}
      style={{ paddingLeft: `${0.75 + depth * 0.9}rem` }}
      className={`flex shrink-0 items-center justify-between gap-2 rounded-lg py-2 pr-3 text-left text-[15px] lg:w-full ${
        active ? 'bg-brand-700 font-semibold text-white' : 'bg-white text-ink ring-1 ring-brand-100 hover:ring-brand-300 lg:bg-transparent lg:ring-0 lg:hover:bg-white'
      }`}
    >
      <span className="flex min-w-0 items-center gap-2">
        {member && <span className={`h-2 w-2 shrink-0 rounded-full ${active ? 'bg-marigold-400' : 'bg-brand-600'}`} aria-label="member folder" />}
        <span className="truncate">{t(label)}</span>
      </span>
      {count !== null && <span className={`text-[13px] ${active ? 'text-brand-100' : 'text-ink-faint'}`}>{count}</span>}
    </button>
  )
}

function NewFolder({ parent, onClose, onSaved }) {
  const [error, setError] = useState(null)
  async function save(e) {
    e.preventDefault()
    const name = new FormData(e.currentTarget).get('name').trim()
    const full = [parent, name].filter(Boolean).join('/')
    try {
      await api.post('/api/documents/folders', { name: full })
      onSaved(full)
    } catch (err) {
      setError(err)
    }
  }
  return (
    <Modal title={parent ? `New folder inside ${parent}` : 'New folder'} onClose={onClose}>
      <ErrorBox error={error} />
      <form onSubmit={save}>
        <Field label="Folder name">
          <input name="name" className="input" placeholder="e.g. Bank statements" maxLength={120} autoFocus required />
        </Field>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t("Cancel")}
          </button>
          <button className="btn-primary">{t("Create folder")}</button>
        </div>
      </form>
    </Modal>
  )
}

function DeleteAll({ onClose, onDone }) {
  const [text, setText] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  async function go() {
    setBusy(true)
    try {
      onDone(await api.post('/api/documents/delete', { all: true, confirm: text }))
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }
  return (
    <Modal title="Delete all documents" onClose={onClose}>
      <ErrorBox error={error} />
      <p className="mb-3 text-[15px] text-ink-soft">
        {t("This permanently removes every uploaded file and link, and all folders. It cannot be undone. Photos attached to payments are kept so the payment records still have their proof. Your Google Drive is not touched.")}
      </p>
      <Field label="Type DELETE to confirm">
        <input className="input font-mono" value={text} onChange={(e) => setText(e.target.value)} autoComplete="off" />
      </Field>
      <div className="flex justify-end gap-2">
        <button className="btn-secondary" onClick={onClose}>
          {t("Cancel")}
        </button>
        <button className="btn-danger" disabled={text !== 'DELETE' || busy} onClick={go}>
          {busy ? t("Deleting…") : t("Delete everything")}
        </button>
      </div>
    </Modal>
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
          <h2 className="text-lg font-bold text-white">{t("Group documents folder")}</h2>
          <p className="mb-3 mt-1 text-sm text-brand-100">
            {t("Paste the link to the Google Drive folder that holds the group's documents. In Drive: right-click the folder, Share, then Copy link.")}
          </p>
          {error && <p className="mb-2 rounded bg-flag-50 px-2 py-1 text-sm text-flag-700">{error.message}</p>}
          <div className="flex flex-col gap-2 sm:flex-row">
            <input name="url" type="url" defaultValue={url || ''} placeholder="https://drive.google.com/drive/folders/…" className="input flex-1" required={!url} />
            <button className="btn-gold">{t("Save link")}</button>
            {url && (
              <button type="button" className="btn-secondary" onClick={() => setEditing(false)}>
                {t("Cancel")}
              </button>
            )}
          </div>
        </form>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-white">{t("Group documents folder")}</h2>
            <p className="mt-1 text-sm text-brand-100">{t("Agreements, receipts, statements and minutes, kept together in Google Drive.")}</p>
            {error && <p className="mt-2 rounded bg-flag-50 px-2 py-1 text-sm text-flag-700">{error.message}</p>}
          </div>
          <div className="flex flex-wrap gap-2">
            <a href={url} target="_blank" rel="noreferrer" className="btn-gold">
              {t("Open Google Drive folder ↗")}
            </a>
            {canEdit && (
              <>
                <button className="btn-secondary" onClick={() => setEditing(true)}>
                  {t("Change link")}
                </button>
                <button className="btn-secondary border-flag-500/40 text-flag-700 hover:border-flag-500 hover:bg-flag-50" onClick={remove}>
                  {t("Remove link")}
                </button>
              </>
            )}
          </div>
        </div>
      )}
    </section>
  )
}

export function AddDocument({ onClose, onSaved, preset = {}, linkOnly = false }) {
  const [source, setSource] = useState(linkOnly ? 'link' : 'upload')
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
    <Modal title={linkOnly ? `Add a link${preset.folder ? ` to ${preset.folder}` : ''}` : 'Add document'} onClose={onClose}>
      <ErrorBox error={error} />
      <form onSubmit={onSubmit}>
        {!linkOnly && (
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
              {t(label)}
            </button>
          ))}
        </div>
        )}
        {source === 'upload' ? (
          <Field label="File" hint="PDF, photo, Word, Excel, PowerPoint, CSV or text. Up to 50 MB; bigger files stay in Google Drive.">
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
        {dupe && <p className="mb-3 text-sm text-marigold-700">{t("Press Save again to store a second copy anyway.")}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>
            {t("Cancel")}
          </button>
          <button className="btn-primary">{t("Save")}</button>
        </div>
      </form>
    </Modal>
  )
}
