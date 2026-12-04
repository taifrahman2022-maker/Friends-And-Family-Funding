import { useState } from 'react'
import { api } from '../services/api'
import { DOC_CATEGORIES, fileSize } from '../utils/format'
import { ErrorBox, Field, Modal, Select } from './ui'
import { t } from '../i18n/index'

const ALLOWED = ['pdf', 'jpg', 'jpeg', 'png', 'webp', 'heic', 'gif', 'docx', 'xlsx', 'pptx', 'doc', 'xls', 'csv', 'txt']
const MIME = {
  pdf: 'application/pdf', jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', webp: 'image/webp', heic: 'image/heic',
  docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', csv: 'text/csv', txt: 'text/plain',
  gif: 'image/gif', doc: 'application/msword', xls: 'application/vnd.ms-excel',
  pptx: 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
}
const ext = (name) => (name.includes('.') ? name.split('.').pop().toLowerCase() : '')
const titleOf = (name) => name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').trim()
// Google Drive zips name the top folder like "Funding docs-20261203T104512Z-001"; drop that suffix.
const cleanFolder = (path) =>
  path
    .split('/')
    .filter(Boolean)
    .map((p, i) => (i === 0 ? p.replace(/-\d{8}T\d{6}Z-\d{3}$/, '') : p))
    .join('/')

function classify(items, maxMb) {
  const MAX = maxMb * 1024 * 1024
  return items.map((it) => {
    const e = ext(it.name)
    let problem = null
    if (it.name.startsWith('.') || it.name === 'desktop.ini') problem = 'system file'
    else if (!ALLOWED.includes(e)) problem = `.${e || '?'} files aren't accepted`
    else if (it.size > MAX) problem = `${fileSize(it.size)}: over ${maxMb} MB, keep it in Drive`
    return { ...it, problem, state: problem ? 'skipped' : 'ready' }
  })
}

// Upload a whole Google Drive folder: its downloaded .zip, a folder from the computer, or many files.
// Files land in `baseFolder` (the folder you're in). A Drive zip usually wraps everything in one top
// folder; skipping it makes the member sub-folders become folders of their own.
export default function BulkUpload({ onClose, onDone, baseFolder = '', maxMb = 50 }) {
  const [items, setItems] = useState([])
  const [skipTop, setSkipTop] = useState(true)
  const [reading, setReading] = useState(false)
  const [running, setRunning] = useState(false)
  const [finished, setFinished] = useState(false)
  const [category, setCategory] = useState('other')
  const [visibility, setVisibility] = useState('members')
  const [error, setError] = useState(null)

  async function fromZip(file) {
    setReading(true)
    setError(null)
    try {
      const { default: JSZip } = await import('jszip')
      const zip = await JSZip.loadAsync(file)
      const out = []
      zip.forEach((path, entry) => {
        if (entry.dir) return
        const parts = path.split('/')
        const name = parts.pop()
        out.push({ name, folder: cleanFolder(parts.join('/')), size: entry._data?.uncompressedSize ?? 0, entry })
      })
      setItems(classify(out, maxMb))
    } catch {
      setError(new Error("That zip file couldn't be opened. Download the folder from Google Drive again and retry."))
    } finally {
      setReading(false)
    }
  }

  function fromFiles(fileList) {
    const out = [...fileList].map((f) => {
      const rel = f.webkitRelativePath || f.name
      const parts = rel.split('/')
      parts.pop()
      return { name: f.name, folder: cleanFolder(parts.join('/')), size: f.size, file: f }
    })
    setItems(classify(out, maxMb))
  }

  async function uploadOne(it) {
    let file = it.file
    if (!file && it.entry) {
      const blob = await it.entry.async('blob')
      file = new File([blob], it.name, { type: MIME[ext(it.name)] || 'application/octet-stream' })
    }
    const fd = new FormData()
    fd.set('file', file, it.name)
    fd.set('title', titleOf(it.name) || it.name)
    fd.set('category', category)
    fd.set('visibility', visibility)
    const target = targetFolder(it.folder)
    if (target) fd.set('folder', target)
    try {
      await api.upload('/api/documents', fd)
      return { state: 'done' }
    } catch (err) {
      return err.status === 409 ? { state: 'duplicate', problem: 'already uploaded' } : { state: 'failed', problem: err.message }
    }
  }

  async function start() {
    setRunning(true)
    const queue = items.map((it, i) => [it, i]).filter(([it]) => it.state === 'ready')
    // three at a time: quick, without overloading a phone connection
    const worker = async () => {
      while (queue.length) {
        const [it, i] = queue.shift()
        setItems((cur) => cur.map((x, j) => (j === i ? { ...x, state: 'uploading' } : x)))
        const res = await uploadOne(it)
        setItems((cur) => cur.map((x, j) => (j === i ? { ...x, ...res } : x)))
      }
    }
    await Promise.all([worker(), worker(), worker()])
    setRunning(false)
    setFinished(true)
    onDone?.()
  }

  const tops = [...new Set(items.filter((x) => x.state !== 'skipped').map((x) => (x.folder || '').split('/')[0]))]
  const singleTop = tops.length === 1 && tops[0] ? tops[0] : null
  function targetFolder(folder) {
    let rel = folder || ''
    if (skipTop && singleTop) rel = rel.split('/').slice(1).join('/')
    return [baseFolder, rel].filter(Boolean).join('/')
  }

  const count = (s) => items.filter((x) => x.state === s).length
  const ready = count('ready')
  const total = items.filter((x) => x.state !== 'skipped').length
  const doneCount = count('done') + count('duplicate') + count('failed')
  const folders = [...new Set(items.filter((x) => x.state !== 'skipped').map((x) => x.folder || 'No folder'))]

  return (
    <Modal title={baseFolder ? `Upload to ${baseFolder}` : 'Upload files or a folder'} onClose={running ? () => {} : onClose}>
      <ErrorBox error={error} />
      {items.length === 0 ? (
        <>
          <p className="mb-4 text-[15px] text-ink-soft">
            {t("In Google Drive, right-click your folder and choose")}{' '} <b>{t("Download")}</b>{t(". Google gives you a")}{' '} <b>{t(".zip")}</b> {t("file. Choose it below. Folder names are kept")}
            {baseFolder ? <>{t(", inside")}{' '} <b>{baseFolder}</b></> : ''}{t(". Up to")}{' '} {maxMb} {t("MB per file.")}
          </p>
          <div className="grid gap-2">
            <label className="btn-primary cursor-pointer py-3 text-base">
              {reading ? t("Reading zip…") : t("Choose the .zip from Google Drive")}
              <input type="file" accept=".zip,application/zip" className="hidden" disabled={reading} onChange={(e) => e.target.files[0] && fromZip(e.target.files[0])} />
            </label>
            <label className="btn-secondary cursor-pointer py-3">
              {t("Choose a folder on this computer")}
              <input type="file" className="hidden" webkitdirectory="" directory="" multiple onChange={(e) => fromFiles(e.target.files)} />
            </label>
            <label className="btn-secondary cursor-pointer py-3">
              {t("Choose several files")}
              <input type="file" className="hidden" multiple onChange={(e) => fromFiles(e.target.files)} />
            </label>
          </div>
        </>
      ) : (
        <>
          <p className="mb-3 text-[15px] text-ink-soft">
            {t("Found")}{' '} <b>{items.length}</b> {t("files in")}{' '} {folders.length} {t("folder")}{folders.length === 1 ? '' : 's'}. <b>{total}</b> {t("can be uploaded")}
            {count('skipped') > 0 && `, ${count('skipped')} will be skipped`}.
          </p>
          {!running && !finished && singleTop && (
            <label className="mb-3 flex items-start gap-2 rounded-lg bg-brand-50 p-3 text-sm text-ink">
              <input type="checkbox" className="mt-1" checked={skipTop} onChange={(e) => setSkipTop(e.target.checked)} />
              <span>
                {t("Skip the outer folder")}{' '} <b>{singleTop}</b>{t(", so the folders inside it (for example one per member) become their own folders")}
                {baseFolder ? ` inside ${baseFolder}` : ''}.
              </span>
            </label>
          )}
          {!running && !finished && (
            <div className="grid grid-cols-2 gap-3">
              <Field label="Category for all">
                <Select value={category} onChange={(e) => setCategory(e.target.value)} options={DOC_CATEGORIES} />
              </Field>
              <Field label="Who can see them">
                <Select value={visibility} onChange={(e) => setVisibility(e.target.value)} options={[['members', 'All members'], ['finance', 'Treasurer and Admins only']]} />
              </Field>
            </div>
          )}
          {(running || finished) && (
            <div className="mb-3">
              <div className="h-3 overflow-hidden rounded-full bg-brand-50 ring-1 ring-inset ring-brand-100">
                <div className="h-full bg-brand-600 transition-[width]" style={{ width: `${total ? (doneCount / total) * 100 : 0}%` }} />
              </div>
              <p className="mt-1 text-sm text-ink-soft">
                {doneCount} {t("of")}{' '} {total} {t("done:")}{' '} {count('done')} {t("uploaded")}{count('duplicate') ? `, ${count('duplicate')} already there` : ''}
                {count('failed') ? `, ${count('failed')} failed` : ''}
              </p>
            </div>
          )}
          <ul className="mb-4 max-h-64 divide-y divide-brand-50 overflow-y-auto rounded-lg border border-brand-100 text-sm">
            {items.map((it, i) => (
              <li key={i} className="flex items-center justify-between gap-3 px-3 py-1.5">
                <span className="min-w-0 truncate">
                  {targetFolder(it.folder) && <span className="text-ink-faint">{targetFolder(it.folder)}/</span>}
                  {it.name}
                </span>
                <span
                  className={`shrink-0 text-xs ${
                    it.state === 'done' ? 'text-brand-600' : it.state === 'failed' ? 'text-flag-700' : it.state === 'skipped' || it.state === 'duplicate' ? 'text-ink-faint' : 'text-marigold-700'
                  }`}
                >
                  {it.state === 'ready' ? fileSize(it.size) : it.state === 'uploading' ? t("uploading…") : it.state === 'done' ? t("uploaded") : it.problem}
                </span>
              </li>
            ))}
          </ul>
          <div className="flex justify-end gap-2">
            {finished ? (
              <button className="btn-primary" onClick={onClose}>
                {t("Done")}
              </button>
            ) : (
              <>
                <button className="btn-secondary" disabled={running} onClick={() => setItems([])}>
                  {t("Choose again")}
                </button>
                <button className="btn-primary" disabled={running || ready === 0} onClick={start}>
                  {running ? t("Uploading…") : `Upload ${ready} file${ready === 1 ? '' : 's'}`}
                </button>
              </>
            )}
          </div>
        </>
      )}
    </Modal>
  )
}
