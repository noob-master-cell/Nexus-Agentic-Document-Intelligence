import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Upload, Trash2, Loader2, CheckCircle2, ChevronDown, ChevronRight, Plus, Pencil, Info, Settings, X } from 'lucide-react'
import Tip from './Tip'

/* ── Session list item ── */
function SessionItem({ session, isActive, onSelect, onDelete, onRename }) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(session.title || 'New Chat')
  const inputRef = useRef(null)

  const startEdit = (e) => {
    e.stopPropagation()
    setDraft(session.title || 'New Chat')
    setEditing(true)
    setTimeout(() => inputRef.current?.select(), 0)
  }

  const commitEdit = () => {
    setEditing(false)
    if (draft.trim() && draft.trim() !== session.title) {
      onRename(draft.trim())
    }
  }

  return (
    <div
      onClick={!editing ? onSelect : undefined}
      className={`group flex items-center gap-2.5 px-3 py-2.5 rounded-xl transition-all cursor-pointer
        ${isActive 
          ? 'bg-accent/5 border border-accent/15 text-txt font-medium shadow-sm' 
          : 'text-txt-2 hover:bg-surface-2 hover:text-txt border border-transparent'}`}
    >
      {/* Chat icon */}
      <div className={`w-7 h-7 rounded-lg flex items-center justify-center flex-shrink-0 transition-colors
        ${isActive ? 'bg-accent/10 text-accent' : 'bg-surface-3/50 text-txt-3 group-hover:bg-surface-3'}`}>
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
        </svg>
      </div>
      {editing ? (
        <input
          ref={inputRef}
          value={draft}
          onChange={e => setDraft(e.target.value)}
          onBlur={commitEdit}
          onKeyDown={e => {
            if (e.key === 'Enter') { e.preventDefault(); commitEdit() }
            if (e.key === 'Escape') { setEditing(false) }
          }}
          onClick={e => e.stopPropagation()}
          className="flex-1 min-w-0 bg-surface text-txt text-xs px-2 py-1 rounded-md outline-none border border-border focus:border-accent"
          autoFocus
        />
      ) : (
        <div className="min-w-0 flex-1">
          <span className="text-[0.75rem] truncate block leading-tight">{session.title || 'New Chat'}</span>
          <span className="text-[0.6rem] text-txt-3 block mt-0.5">
            {new Date(session.updated_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
          </span>
        </div>
      )}
      {!editing && (
        <div className="flex items-center gap-0.5 opacity-0 group-hover:opacity-100 transition-opacity">
          <button onClick={startEdit} className="p-1 rounded-md hover:bg-surface-3 cursor-pointer" title="Rename">
            <Pencil size={10} className="text-txt-3" />
          </button>
          <button onClick={onDelete} className="p-1 rounded-md hover:bg-err/10 hover:text-err cursor-pointer" title="Delete">
            <Trash2 size={10} className="text-txt-3" />
          </button>
        </div>
      )}
    </div>
  )
}

/* ── Main Sidebar ── */
export default function Sidebar({
  strategy, setStrategy, chunkSize, setChunkSize,
  multiStrategy, setMultiStrategy,
  documents, collections, activeSessionId, setActiveSessionId, selectedDocs, setSelectedDocs, onUploadDone, toast,
  isOpen, onClose
}) {
  const [dragging, setDragging] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(null)
  const [recentUpload, setRecentUpload] = useState(null)
  const [showDocs, setShowDocs] = useState(false)
  const [showSettings, setShowSettings] = useState(false)
  const [sessions, setSessions] = useState([])
  const [urlInput, setUrlInput] = useState('')
  const fileRef = useRef(null)

  const strategies = [
    { key: 'fixed', label: 'Fixed', desc: 'Equal-size chunks with overlap' },
    { key: 'semantic', label: 'Semantic', desc: 'Split by topic similarity' },
    { key: 'hierarchical', label: 'Hierarchical', desc: 'Parent/child chunks' },
    { key: 'code', label: 'Code', desc: 'Split by function/class boundary' },
  ]

  const fetchSessions = async () => {
    try {
      const res = await fetch('/api/chat/sessions')
      const data = await res.json()
      setSessions(data.sessions || [])
    } catch { /* silent */ }
  }

  useEffect(() => {
    fetchSessions()
    const interval = setInterval(fetchSessions, 15000)
    return () => clearInterval(interval)
  }, [])

  async function deleteSession(e, sessionId) {
    e.stopPropagation()
    try {
      await fetch(`/api/chat/sessions/${sessionId}`, { method: 'DELETE' })
      setSessions(prev => prev.filter(s => s.id !== sessionId))
      if (activeSessionId === sessionId) setActiveSessionId(null)
    } catch { toast?.('Failed to delete session', 'error') }
  }

  async function renameSession(sessionId, newTitle) {
    if (!newTitle.trim()) return
    try {
      const res = await fetch(`/api/chat/sessions/${sessionId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title: newTitle.trim() }),
      })
      if (res.ok) {
        setSessions(prev => prev.map(s => s.id === sessionId ? { ...s, title: newTitle.trim() } : s))
      }
    } catch { toast?.('Failed to rename session', 'error') }
  }

  async function handleFiles(files) {
    setUploading(true)
    const total = files.length

    for (let i = 0; i < files.length; i++) {
      const file = files[i]
      setUploadProgress({ filename: file.name, step: i + 1, total, phase: 'uploading' })

      const form = new FormData()
      form.append('file', file)
      try {
        const url = multiStrategy
          ? '/api/upload-multi-strategy'
          : `/api/upload?strategy=${strategy}&chunk_size=${chunkSize}&chunk_overlap=${Math.floor(chunkSize / 10)}`

        setUploadProgress(prev => ({ ...prev, phase: 'processing' }))
        const res = await fetch(url, { method: 'POST', body: form })

        if (multiStrategy) {
          const data = await res.json()
          if (res.ok && data.success) {
            setRecentUpload({
              filename: file.name,
              chunks: data.indexing_results?.reduce((s, r) => s + r.chunks, 0) || 0,
              chars: data.char_count || 0,
              strategy: 'all',
            })
            toast(`✅ "${file.name}" indexed`, 'success')
          } else {
            toast(`❌ ${data.detail || 'Upload failed'}`, 'error')
          }
        } else {
          if (!res.ok) {
            const err = await res.json().catch(() => ({ detail: 'Server error' }))
            throw new Error(err.detail || `HTTP ${res.status}`)
          }

          const reader = res.body.getReader()
          const decoder = new TextDecoder()
          let buffer = ''
          let eventType = ''

          while (true) {
            const { done, value } = await reader.read()
            if (done) break
            buffer += decoder.decode(value, { stream: true })
            const lines = buffer.split('\n')
            buffer = lines.pop() || ''

            for (const line of lines) {
              if (line.startsWith('event:')) {
                eventType = line.slice(6).trim()
              } else if (line.startsWith('data:')) {
                const dataStr = line.slice(5).trim()
                if (!dataStr) continue

                try {
                  const data = JSON.parse(dataStr)
                  if (eventType === 'progress') {
                    setUploadProgress(prev => ({
                      ...prev,
                      phase: data.phase,
                      message: data.message,
                      chunkCurrent: data.current,
                      chunkTotal: data.total
                    }))
                  } else if (eventType === 'done') {
                    const detail = data.document
                    setRecentUpload({
                      filename: file.name,
                      chunks: detail.chunk_count,
                      chars: detail.char_count,
                      strategy: detail.strategy,
                    })
                    toast(`✅ "${file.name}" indexed`, 'success')
                  } else if (eventType === 'error') {
                    throw new Error(data.error || 'Server processing error')
                  }
                } catch (e) {
                  if (e.message && e.message !== 'Server processing error' && !e.message.includes('JSON')) {
                    throw e
                  }
                }
              }
            }
          }
        }
      } catch (e) {
        toast(`❌ ${e.message}`, 'error')
      }
    }

    setUploading(false)
    setUploadProgress(null)
    onUploadDone()
    if (fileRef.current) fileRef.current.value = ''
  }

  async function handleUrlSubmit(e) {
    e.preventDefault()
    if (!urlInput.trim()) return

    setUploading(true)
    setUploadProgress({ filename: urlInput, step: 1, total: 1, phase: 'uploading' })

    try {
      const res = await fetch('/api/upload-url', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          url: urlInput.trim(),
          strategy: strategy,
          chunk_size: chunkSize,
          chunk_overlap: Math.floor(chunkSize / 10)
        })
      })

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Server error' }))
        throw new Error(err.detail || `HTTP ${res.status}`)
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop()

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const dataStr = line.replace('data: ', '').trim()
            if (!dataStr) continue
            try {
              const data = JSON.parse(dataStr)
              const eventType = lines[lines.indexOf(line) - 1]?.replace('event: ', '').trim()

              if (eventType === 'progress') {
                setUploadProgress(prev => ({
                  ...prev,
                  phase: data.phase,
                  message: data.message,
                  chunkCurrent: data.current,
                  chunkTotal: data.total
                }))
              } else if (eventType === 'done') {
                const detail = data.document
                setRecentUpload({
                  filename: detail.filename,
                  chunks: detail.chunk_count,
                  chars: detail.char_count,
                  strategy: detail.strategy,
                })
                toast(`✅ "${detail.filename}" indexed`, 'success')
                setUrlInput('')
              } else if (eventType === 'error') {
                throw new Error(data.error || 'Server processing error')
              }
            } catch (err) {
              if (err.message && err.message !== 'Server processing error' && !err.message.includes('JSON')) {
                throw err
              }
            }
          }
        }
      }
    } catch (e) {
      toast(`❌ ${e.message}`, 'error')
    }

    setUploading(false)
    setUploadProgress(null)
    onUploadDone()
  }

  async function handleDelete(filename) {
    try {
      await fetch(`/api/documents/${encodeURIComponent(filename)}`, { method: 'DELETE' })
      toast(`Deleted ${filename.replace(/^[a-f0-9]+_/, '')}`, 'info')
      setSelectedDocs(prev => prev.filter(f => f !== filename))
      onUploadDone()
    } catch (e) {
      toast(e.message, 'error')
    }
  }

  function onDrop(e) {
    e.preventDefault()
    setDragging(false)
    if (e.dataTransfer.files.length) handleFiles(e.dataTransfer.files)
  }

  const toggleDocSelection = (filename) => {
    setSelectedDocs(prev =>
      prev.includes(filename) ? prev.filter(f => f !== filename) : [...prev, filename]
    )
  }

  const toggleAllDocs = () => {
    if (selectedDocs.length === documents.length && documents.length > 0) {
      setSelectedDocs([])
    } else {
      setSelectedDocs(documents.map(d => d.filename))
    }
  }

  const fmt = (b) => b < 1024 ? b + ' B' : b < 1048576 ? (b / 1024).toFixed(1) + ' KB' : (b / 1048576).toFixed(1) + ' MB'

  return (
    <>
      {/* Mobile Backdrop */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/40 z-30 md:hidden backdrop-blur-sm"
          />
        )}
      </AnimatePresence>

      <aside className={`fixed inset-y-0 left-0 z-40 w-72 bg-surface-1 border-r border-border overflow-y-auto flex flex-col transition-transform duration-300 ease-in-out md:static md:translate-x-0 ${isOpen ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="flex items-center justify-between p-4 pb-0 md:hidden">
          <h2 className="text-sm font-semibold">Nexus</h2>
          <button onClick={onClose} className="p-1.5 bg-surface-2 rounded-lg text-txt-2 hover:text-txt cursor-pointer">
            <X size={16} />
          </button>
        </div>

      {/* ── New Chat ── */}
      <div className="p-3">
        <button
          onClick={() => setActiveSessionId(null)}
          className="w-full flex items-center justify-center gap-2 px-4 py-2.5 bg-accent text-white text-xs font-semibold rounded-xl hover:bg-accent-light transition-all hover:shadow-md active:scale-[0.98] cursor-pointer"
        >
          <Plus size={15} strokeWidth={2.5} />
          New Chat
        </button>
      </div>

      {/* ── Chat History ── */}
      <div className="flex-1 overflow-y-auto px-2 pb-3">
        {sessions.length > 0 && (
          <p className="text-[0.6rem] font-semibold text-txt-3 uppercase tracking-widest px-3 mb-2">Conversations</p>
        )}
        {sessions.length === 0 ? (
          <div className="text-center py-8 px-4">
            <div className="w-10 h-10 mx-auto mb-3 rounded-xl bg-surface-2 flex items-center justify-center">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" className="text-txt-3">
                <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" strokeLinecap="round" strokeLinejoin="round"/>
              </svg>
            </div>
            <p className="text-[0.7rem] text-txt-3">No conversations yet</p>
            <p className="text-[0.6rem] text-txt-3/60 mt-1">Start a new chat above</p>
          </div>
        ) : (
          <div className="space-y-1">
            {sessions.map((s) => (
              <SessionItem
                key={s.id}
                session={s}
                isActive={activeSessionId === s.id}
                onSelect={() => setActiveSessionId(s.id)}
                onDelete={(e) => deleteSession(e, s.id)}
                onRename={(title) => renameSession(s.id, title)}
              />
            ))}
          </div>
        )}
      </div>

      {/* ── Bottom panel: Upload + Documents ── */}
      <div className="border-t border-border bg-surface">

        {/* Upload area */}
        <div className="p-3">
          <div className="flex items-center gap-1.5 mb-2.5">
            <Upload size={11} className="text-txt-3" />
            <p className="text-[0.6rem] font-semibold text-txt-3 uppercase tracking-widest">Upload</p>
            <Tip text="Drag & drop files or paste a URL. Supported: PDF, TXT, MD, code files." />
          </div>

          <motion.div
            onDragOver={e => { e.preventDefault(); setDragging(true) }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            onClick={() => !uploading && fileRef.current?.click()}
            className={`relative border border-dashed rounded-lg p-4 text-center transition-all
              ${uploading ? 'pointer-events-none' : 'cursor-pointer'}
              ${dragging ? 'border-accent bg-accent/5' : 'border-border-hover hover:border-txt-3 hover:bg-surface-2/50'}`}
          >
            {uploading ? (
              <div className="py-1">
                <Loader2 size={18} className="mx-auto mb-1.5 text-txt-2 animate-spin" />
                <p className="text-[0.7rem] text-txt-2">{uploadProgress?.message || 'Processing…'}</p>
                <div className="mt-2 h-1 bg-surface-3 rounded-full overflow-hidden">
                  {uploadProgress?.chunkTotal ? (
                    <motion.div className="h-full bg-accent rounded-full"
                      initial={{ width: 0 }}
                      animate={{ width: `${(uploadProgress.chunkCurrent / uploadProgress.chunkTotal) * 100}%` }}
                    />
                  ) : (
                    <motion.div className="h-full bg-txt-3 rounded-full"
                      animate={{ width: ['0%', '60%', '90%'] }}
                      transition={{ duration: 3, repeat: Infinity }}
                    />
                  )}
                </div>
              </div>
            ) : (
              <>
                <Upload size={18} className="mx-auto mb-1.5 text-txt-3" />
                <p className="text-xs text-txt-2">
                  Drop files or <span className="text-accent underline">browse</span>
                </p>
                <p className="text-[0.6rem] text-txt-3 mt-0.5">PDF, Docs, Code • Max 50MB</p>
              </>
            )}
          </motion.div>
          <input ref={fileRef} type="file" multiple hidden
            onChange={e => { if (e.target.files.length) handleFiles(e.target.files) }}
          />

          {/* URL Input */}
          {!uploading && (
            <form onSubmit={handleUrlSubmit} className="mt-2 flex items-center bg-surface border border-border rounded-lg overflow-hidden focus-within:border-txt-3 transition-colors">
              <div className="pl-2.5 py-1.5 text-txt-3">
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"></path><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"></path></svg>
              </div>
              <input
                type="url"
                placeholder="Paste a URL..."
                value={urlInput}
                onChange={e => setUrlInput(e.target.value)}
                className="flex-1 bg-transparent border-none text-[0.7rem] py-1.5 px-2 text-txt placeholder:text-txt-3 focus:ring-0 focus:outline-none"
              />
              <button
                type="submit"
                disabled={!urlInput.trim()}
                className="px-2.5 py-1.5 text-txt-2 disabled:opacity-30 disabled:cursor-not-allowed hover:bg-surface-2 transition-colors cursor-pointer"
              >
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg>
              </button>
            </form>
          )}

          {/* Upload result */}
          <AnimatePresence>
            {recentUpload && !uploading && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: 'auto' }}
                exit={{ opacity: 0, height: 0 }}
                className="mt-2 px-3 py-2 bg-ok/5 border border-ok/20 rounded-lg"
              >
                <div className="flex items-center gap-1.5 text-[0.7rem] text-ok font-medium">
                  <CheckCircle2 size={12} />
                  Indexed · {recentUpload.chunks} chunks
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        {/* Documents list — collapsible */}
        {documents.length > 0 && (
          <div className="border-t border-border">
            <button onClick={() => setShowDocs(!showDocs)}
              className="w-full flex items-center justify-between px-3 py-2.5 text-[0.6rem] font-semibold text-txt-3 uppercase tracking-widest hover:text-txt-2 transition cursor-pointer"
            >
              <div className="flex items-center gap-1.5">
                <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-txt-3">
                  <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
                </svg>
                Documents
                <span className="bg-accent/10 text-accent text-[0.55rem] font-bold px-1.5 py-0.5 rounded-full">{documents.length}</span>
                <Tip text="Select which documents to query. Only selected docs will be searched." />
              </div>
              <ChevronDown size={12} className={`transition-transform duration-200 ${showDocs ? '' : '-rotate-90'}`} />
            </button>

            <AnimatePresence>
              {showDocs && (
                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                  <div className="px-4 pb-3 space-y-1">
                    <div className="flex justify-between items-center mb-1">
                      <span className="text-[0.6rem] text-txt-3">{selectedDocs.length} selected</span>
                      <button onClick={toggleAllDocs} className="text-[0.6rem] text-accent hover:underline cursor-pointer">
                        {selectedDocs.length === documents.length ? 'Deselect All' : 'Select All'}
                      </button>
                    </div>
                    {documents.map((d, i) => (
                      <div key={i} className="group flex items-center justify-between px-2.5 py-1.5 rounded-md hover:bg-surface-2 transition-colors">
                        <div className="flex items-center gap-2 min-w-0 flex-1 cursor-pointer" onClick={() => toggleDocSelection(d.filename)}>
                          <input
                            type="checkbox"
                            className="cursor-pointer accent-accent w-3.5 h-3.5"
                            checked={selectedDocs.includes(d.filename)}
                            onChange={() => toggleDocSelection(d.filename)}
                          />
                          <div className="min-w-0 flex-1">
                            <span className="text-[0.7rem] text-txt truncate block max-w-[140px]" title={d.filename}>
                              {d.filename.replace(/^[a-f0-9]+_/, '')}
                            </span>
                            <span className="text-[0.55rem] text-txt-3 font-mono">{fmt(d.size_bytes)}</span>
                          </div>
                        </div>
                        <button
                          onClick={() => handleDelete(d.filename)}
                          className="opacity-0 group-hover:opacity-100 p-1 hover:bg-err/10 rounded text-txt-3 hover:text-err transition-all cursor-pointer"
                          title="Remove document"
                        >
                          <Trash2 size={11} />
                        </button>
                      </div>
                    ))}
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        )}

        {/* Settings — hidden by default */}
        <div className="border-t border-border">
          <button onClick={() => setShowSettings(!showSettings)}
            className="w-full flex items-center justify-between px-3 py-2.5 text-[0.6rem] font-semibold text-txt-3 uppercase tracking-widest hover:text-txt-2 transition cursor-pointer"
          >
            <div className="flex items-center gap-1.5">
              <Settings size={11} />
              Settings
              <Tip text="Configure how documents are split into chunks before indexing." />
            </div>
            <ChevronDown size={12} className={`transition-transform duration-200 ${showSettings ? '' : '-rotate-90'}`} />
          </button>

          <AnimatePresence>
            {showSettings && (
              <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: 'auto', opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                <div className="px-4 pb-3 space-y-3">
                  {/* Strategy */}
                  <div>
                    <div className="flex items-center gap-1 mb-1.5">
                      <label className="text-[0.6rem] font-medium text-txt-3 uppercase tracking-wider">Strategy</label>
                      <Tip text="Fixed: equal chunks. Semantic: splits by topic. Hierarchical: parent/child. Code: by function." />
                    </div>
                    <div className="flex bg-surface border border-border rounded-md p-0.5 gap-0.5">
                      {strategies.map(s => (
                        <button key={s.key} onClick={() => setStrategy(s.key)}
                          title={s.desc}
                          className={`flex-1 py-1 text-[0.6rem] font-medium rounded transition-all cursor-pointer
                            ${strategy === s.key
                              ? 'bg-accent text-white shadow-sm'
                              : 'text-txt-3 hover:text-txt-2 hover:bg-surface-2'}`}
                        >
                          {s.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Chunk Size */}
                  <AnimatePresence>
                    {strategy === 'fixed' && (
                      <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }}>
                        <div className="flex items-center gap-1 mb-1">
                          <label className="text-[0.6rem] font-medium text-txt-3 uppercase tracking-wider">Chunk Size</label>
                          <Tip text="Number of characters per chunk. Larger = more context, smaller = more precise." />
                          <span className="ml-auto text-[0.6rem] text-txt font-mono">{chunkSize}</span>
                        </div>
                        <input type="range" min="100" max="2000" step="100" value={chunkSize}
                          onChange={e => setChunkSize(+e.target.value)}
                          className="w-full accent-accent h-1 bg-surface-3 rounded appearance-none cursor-pointer"
                        />
                      </motion.div>
                    )}
                  </AnimatePresence>

                  {/* Multi-strategy */}
                  <label className="flex items-center gap-2 text-[0.7rem] text-txt-2 cursor-pointer">
                    <input type="checkbox" checked={multiStrategy} onChange={e => setMultiStrategy(e.target.checked)}
                      className="rounded accent-accent w-3.5 h-3.5 cursor-pointer"
                    />
                    Index all strategies
                    <Tip text="Indexes your document with every strategy for benchmarking comparison." />
                  </label>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
      </aside>
    </>
  )
}
