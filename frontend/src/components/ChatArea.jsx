import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Send, Trash2, ChevronDown, ChevronRight, FileText, Loader2, Copy, Check, CornerDownRight, AlertTriangle, Upload, Plus, Globe, Download, ShieldCheck, ShieldAlert, ShieldX } from 'lucide-react'

const SUGGESTED_QUESTIONS = [
  "What is this document about?",
  "Summarize the key points",
  "What are the main challenges discussed?",
  "What methods or approaches are proposed?",
  "What were the experimental results?",
]

function SimpleMarkdown({ text }) {
  if (!text) return null
  const lines = text.split('\n')
  const elements = []
  let inList = false

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    // Bold
    let processed = line.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    // Inline code
    processed = processed.replace(/`(.*?)`/g, '<code class="bg-surface-2 px-1 py-0.5 rounded text-accent text-[0.8em] font-mono">$1</code>')
    // Citations
    processed = processed.replace(/\[(\d+)\]/g, '<sup class="inline-flex items-center justify-center w-3.5 h-3.5 ml-0.5 rounded-full bg-surface-3 text-accent text-[0.6rem] font-bold cursor-help transition-colors" title="Source $1"><span>$1</span></sup>')

    if (line.startsWith('- ') || line.startsWith('• ')) {
      elements.push(
        <li key={i} className="ml-4 list-disc text-sm" dangerouslySetInnerHTML={{ __html: processed.slice(2) }} />
      )
    } else if (/^\d+\.\s/.test(line)) {
      elements.push(
        <li key={i} className="ml-4 list-decimal text-sm" dangerouslySetInnerHTML={{ __html: processed.replace(/^\d+\.\s/, '') }} />
      )
    } else if (line.trim() === '') {
      elements.push(<br key={i} />)
    } else {
      elements.push(
        <p key={i} className="text-sm" dangerouslySetInnerHTML={{ __html: processed }} />
      )
    }
  }
  return <div className="space-y-1">{elements}</div>
}

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false)
  const handleCopy = () => {
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }
  return (
    <button onClick={handleCopy} className="opacity-0 group-hover:opacity-100 absolute bottom-2 right-2 p-1.5 rounded-md bg-surface-2 hover:bg-surface-3 text-txt-3 hover:text-txt transition-all cursor-pointer border border-border shadow-sm" title="Copy response">
      {copied ? <Check size={12} className="text-ok" /> : <Copy size={12} />}
    </button>
  )
}

function ChunkViewer({ chunks }) {
  const [expanded, setExpanded] = useState(false)
  if (!chunks || chunks.length === 0) return null

  return (
    <div className="mt-2">
      <button
        onClick={() => setExpanded(!expanded)}
        className="flex items-center gap-1.5 text-[0.7rem] text-txt-3 hover:text-txt-2 transition cursor-pointer group"
      >
        {expanded ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        <FileText size={11} />
        <span>View {chunks.length} retrieved chunks</span>
      </button>
      <AnimatePresence>
        {expanded && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="mt-2 space-y-2"
          >
            {chunks.map((c, i) => (
              <div key={i} className="px-3 py-2 bg-surface-2/50 border border-border rounded-lg">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-[0.6rem] font-mono text-txt-3">Chunk #{i + 1}</span>
                  {c.similarity != null && (
                    <span className={`text-[0.6rem] font-mono font-semibold ${c.similarity > 0.6 ? 'text-ok' : c.similarity > 0.4 ? 'text-warn' : 'text-err'}`}>
                      {(c.similarity * 100).toFixed(1)}% match
                    </span>
                  )}
                </div>
                <p className="text-[0.7rem] text-txt-2 leading-relaxed line-clamp-4">{c.text}</p>
              </div>
            ))}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

// Compute answer confidence from source similarities
function computeConfidence(sources) {
  if (!sources || sources.length === 0) return null
  const sims = sources.filter(s => s.similarity != null && isFinite(s.similarity)).map(s => s.similarity)
  if (sims.length === 0) return null
  const avg = sims.reduce((a, b) => a + b, 0) / sims.length
  return isFinite(avg) ? avg : null
}

function ConfidenceBadge({ confidence }) {
  if (confidence === null || confidence === undefined || !isFinite(confidence)) return null
  const pct = Math.round(confidence * 100)
  if (!isFinite(pct)) return null
  
  // mxbai-embed-large clusters distances tightly. 50%+ is highly relevant.
  const label = pct >= 50 ? 'High' : pct >= 30 ? 'Medium' : 'Low'
  const color = pct >= 50 ? 'text-ok' : pct >= 30 ? 'text-warn' : 'text-err'
  const dotColor = pct >= 50 ? 'bg-ok' : pct >= 30 ? 'bg-warn' : 'bg-err'

  return (
    <span className={`inline-flex items-center gap-1 text-[0.6rem] font-mono ${color}`} title={`Average source similarity: ${pct}%`}>
      <span className={`w-1.5 h-1.5 rounded-full ${dotColor}`} />
      {label} confidence ({pct}%)
    </span>
  )
}

function EvaluationBadge({ evaluation }) {
  if (!evaluation) return null
  const { faithfulness, relevancy } = evaluation

  const getFaithIcon = (verdict) => {
    if (verdict === 'faithful') return <ShieldCheck size={11} />
    if (verdict === 'partial') return <ShieldAlert size={11} />
    return <ShieldX size={11} />
  }
  const getFaithColor = (verdict) => {
    if (verdict === 'faithful') return 'text-ok bg-ok/8 border-ok/20'
    if (verdict === 'partial') return 'text-warn bg-warn/8 border-warn/20'
    return 'text-err bg-err/8 border-err/20'
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 4 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex flex-wrap items-center gap-2 mt-3"
    >
      {faithfulness && (
        <span
          className={`inline-flex items-center gap-1.5 px-2 py-1 rounded-lg border text-[0.6rem] font-medium ${getFaithColor(faithfulness.verdict)}`}
          title={`${faithfulness.supported_claims}/${faithfulness.total_claims} claims supported by sources${faithfulness.unsupported?.length ? '\nUnsupported: ' + faithfulness.unsupported.join(', ') : ''}`}
        >
          {getFaithIcon(faithfulness.verdict)}
          Faithfulness: {Math.round(faithfulness.score * 100)}%
        </span>
      )}
      {relevancy && (
        <span
          className={`inline-flex items-center gap-1.5 px-2 py-1 rounded-lg border text-[0.6rem] font-medium ${
            relevancy.score >= 0.7 ? 'text-ok bg-ok/8 border-ok/20' 
            : relevancy.score >= 0.4 ? 'text-warn bg-warn/8 border-warn/20' 
            : 'text-err bg-err/8 border-err/20'
          }`}
          title={relevancy.reason || ''}
        >
          Relevancy: {Math.round(relevancy.score * 100)}%
        </span>
      )}
    </motion.div>
  )
}

export default function ChatArea({ strategy, chunkSize, activeSessionId, setActiveSessionId, selectedDocs, documents, toast }) {
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [isQuerying, setIsQuerying] = useState(false)
  const [tokensPerSec, setTokensPerSec] = useState(null)
  const [showScrollBtn, setShowScrollBtn] = useState(false)
  const [previewSource, setPreviewSource] = useState(null) // { source, similarity, text }
  const scrollRef = useRef(null)
  const inputRef = useRef(null)
  const streamStartRef = useRef(null)
  const tokenCountRef = useRef(0)

  // Auto-scroll to bottom when new messages arrive — unless user has scrolled up
  useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    const isNearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 120
    if (isNearBottom) {
      el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
      setShowScrollBtn(false)
    } else {
      setShowScrollBtn(true)
    }
  }, [messages])

  // Scroll listener to show/hide the jump-to-bottom button
  useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    const onScroll = () => {
      const isNearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 120
      setShowScrollBtn(!isNearBottom)
    }
    el.addEventListener('scroll', onScroll, { passive: true })
    return () => el.removeEventListener('scroll', onScroll)
  }, [])

  const scrollToBottom = () => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
    setShowScrollBtn(false)
  }

  useEffect(() => {
    if (!activeSessionId) {
      setMessages([])
      return
    }
    const fetchSession = async () => {
      try {
        const res = await fetch(`/api/chat/sessions/${activeSessionId}`)
        if (res.ok) {
          const data = await res.json()
          setMessages(data.messages.map(m => ({
            role: m.role,
            text: m.content,
            // Assuming sources/chunkInfo aren't persisted yet, they'll be null for old messages
            sources: null,
            chunkInfo: null
          })))
        }
      } catch (e) {
        console.error(e)
      }
    }
    fetchSession()
  }, [activeSessionId])

  const strategyLabel = strategy === 'fixed' ? `Fixed (${chunkSize})` : strategy.charAt(0).toUpperCase() + strategy.slice(1)

  async function handleSend(questionOverride) {
    const q = (questionOverride || input).trim()
    if (!q || isQuerying) return
    setIsQuerying(true)
    setInput('')
    setTokensPerSec(null)
    streamStartRef.current = null
    tokenCountRef.current = 0

    const history = messages
      .filter(m => !m.isError && m.text)
      .map(m => ({ role: m.role, text: m.text }))

    const userMsg = { role: 'user', text: q }
    const assistantMsg = { role: 'assistant', text: '', sources: null, chunkInfo: null, retrievedChunks: null, streaming: true, status: 'Thinking…', rewrittenQuery: null, confidence: null }
    setMessages(prev => [...prev, userMsg, assistantMsg])

    try {
      const reqBody = { 
        question: q, 
        strategy, 
        chunk_size: chunkSize, 
        top_k: 5, 
        history, 
        session_id: activeSessionId,
        document_filters: selectedDocs?.length > 0 ? selectedDocs : undefined
      }


      const res = await fetch('/api/query', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(reqBody),
      })

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Server error' }))
        throw new Error(err.detail || `HTTP ${res.status}`)
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      let full = ''
      let eventType = ''
      let sources = null
      let chunkInfo = null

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
            try {
              const data = JSON.parse(line.slice(5).trim())
              if (eventType === 'token') {
                // Track token generation speed
                if (!streamStartRef.current) streamStartRef.current = performance.now()
                tokenCountRef.current += 1
                const elapsed = (performance.now() - streamStartRef.current) / 1000
                if (elapsed > 0.5) setTokensPerSec(Math.round(tokenCountRef.current / elapsed))

                full += data.token
                setMessages(prev => {
                  const copy = [...prev]
                  copy[copy.length - 1] = { ...copy[copy.length - 1], text: full, status: null }
                  return copy
                })
              } else if (eventType === 'status') {
                setMessages(prev => {
                  const copy = [...prev]
                  copy[copy.length - 1] = { ...copy[copy.length - 1], status: data.message }
                  return copy
                })
              } else if (eventType === 'chunks') {
                chunkInfo = data
                setMessages(prev => {
                  const copy = [...prev]
                  copy[copy.length - 1] = { ...copy[copy.length - 1], chunkInfo: data }
                  return copy
                })
              } else if (eventType === 'rewrite') {
                setMessages(prev => {
                  const copy = [...prev]
                  copy[copy.length - 1] = { ...copy[copy.length - 1], rewrittenQuery: data.rewritten_query }
                  return copy
                })
              } else if (eventType === 'sources') {
                sources = data.sources
              } else if (eventType === 'done') {
                if (data.session_id && !activeSessionId && setActiveSessionId) {
                  setActiveSessionId(data.session_id)
                }
              } else if (eventType === 'evaluation') {
                // Faithfulness + relevancy metrics (arrives after done)
                setMessages(prev => {
                  const copy = [...prev]
                  copy[copy.length - 1] = { ...copy[copy.length - 1], evaluation: data }
                  return copy
                })
              } else if (eventType === 'error') {
                full += `\n⚠️ ${data.error}`
                setMessages(prev => {
                  const copy = [...prev]
                  copy[copy.length - 1] = { ...copy[copy.length - 1], text: full }
                  return copy
                })
              }
            } catch { /* skip */ }
          }
        }
      }

      // Finalize the message — mark streaming done immediately
      setMessages(prev => {
        const copy = [...prev]
        const confidence = computeConfidence(sources)
        copy[copy.length - 1] = { ...copy[copy.length - 1], streaming: false, sources, confidence }
        return copy
      })
    } catch (err) {
      setMessages(prev => {
        const copy = [...prev]
        copy[copy.length - 1] = {
          ...copy[copy.length - 1],
          text: `Unable to get a response. ${err.message}.\n\nMake sure Ollama is running and the models are pulled.`,
          streaming: false,
          isError: true,
        }
        return copy
      })
    }

    // Keep final tok/s visible for 3 seconds then clear
    setTimeout(() => setTokensPerSec(null), 3000)
    setIsQuerying(false)
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  function clearChat() {
    setMessages([])
    if (setActiveSessionId) {
      setActiveSessionId(null)
    }
  }

  const showWelcome = messages.length === 0

  return (
    <main className="flex-1 flex flex-col overflow-hidden bg-surface">
      {/* Welcome */}
      {showWelcome && (
        <div className="flex-1 flex flex-col items-center justify-center text-center px-8 gap-6">
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            className="max-w-sm"
          >
            <div className="w-10 h-10 mx-auto mb-6 rounded-xl bg-accent flex items-center justify-center">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 2L2 7l10 5 10-5-10-5z" />
                <path d="M2 17l10 5 10-5" />
                <path d="M2 12l10 5 10-5" />
              </svg>
            </div>
            <h2 className="text-xl font-semibold tracking-tight text-txt">Ask your documents anything</h2>
            <p className="text-txt-3 mt-2 leading-relaxed text-sm">
              Upload documents in the sidebar, then start a conversation. Everything runs locally on your machine.
            </p>
          </motion.div>

          {/* Suggested Questions */}
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="flex flex-wrap gap-2 justify-center max-w-lg"
          >
            {SUGGESTED_QUESTIONS.map((q, i) => (
              <button key={i}
                onClick={() => handleSend(q)}
                className="px-3 py-1.5 text-xs text-txt-3 bg-surface-2 border border-border rounded-full
                  hover:border-border-hover hover:text-txt transition-all cursor-pointer"
              >
                {q}
              </button>
            ))}
          </motion.div>
        </div>
      )}

      {/* Messages */}
      {!showWelcome && (
        <>
          {/* Chat toolbar */}
          <div className="flex items-center justify-between px-6 py-1.5 border-b border-border bg-surface-1">
            {/* Token speed */}
            <AnimatePresence>
              {isQuerying && tokensPerSec && (
                <motion.span
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="text-[0.6rem] font-mono text-txt-3"
                >
                  {tokensPerSec} tok/s
                </motion.span>
              )}
            </AnimatePresence>
            <div className="flex items-center gap-1 ml-auto">
              {activeSessionId && (
                <button
                  onClick={() => {
                    const a = document.createElement('a')
                    a.href = `/api/chat/sessions/${activeSessionId}/export`
                    a.download = 'chat.md'
                    a.click()
                  }}
                  className="flex items-center gap-1.5 text-xs text-txt-3 hover:text-txt transition cursor-pointer px-2 py-1 rounded hover:bg-surface-2"
                  title="Export as Markdown"
                >
                  <Download size={11} /> Export
                </button>
              )}
              <button onClick={clearChat}
                className="flex items-center gap-1.5 text-xs text-txt-3 hover:text-err transition cursor-pointer px-2 py-1 rounded hover:bg-err/5"
              >
                <Trash2 size={11} /> New chat
              </button>
            </div>
          </div>

          {/* Scroll area + jump-to-bottom button */}
          <div className="flex-1 relative overflow-hidden">
          <div ref={scrollRef} className="h-full overflow-y-auto w-full pb-12">
            <AnimatePresence>
              {messages.map((msg, i) => (
                <motion.div key={i}
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className={`w-full py-5 ${msg.role === 'user' ? 'bg-surface' : 'bg-surface-1'}`}
                >
                  <div className="max-w-2xl mx-auto px-6 w-full">
                    {/* Role label + confidence */}
                    <div className="flex items-center gap-3 mb-2">
                      {msg.role === 'assistant' && (
                        <div className="w-5 h-5 rounded-md bg-accent flex items-center justify-center flex-shrink-0">
                          <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M12 2L2 7l10 5 10-5-10-5z" />
                            <path d="M2 17l10 5 10-5" />
                            <path d="M2 12l10 5 10-5" />
                          </svg>
                        </div>
                      )}
                      <p className="text-[0.7rem] font-semibold tracking-wider text-txt-3">
                        {msg.role === 'user' ? 'You' : 'Nexus'}
                      </p>
                      {msg.role === 'assistant' && !msg.streaming && msg.confidence !== null && msg.confidence !== undefined && (
                        <ConfidenceBadge confidence={msg.confidence} />
                      )}
                    </div>

                    {/* Rewritten query indicator (shown under user message) */}
                    {msg.role === 'user' && (() => {
                      const nextMsg = messages[i + 1]
                      return nextMsg?.rewrittenQuery ? (
                        <div className="flex items-center gap-1.5 mb-2 text-[0.65rem] text-txt-3">
                          <CornerDownRight size={10} />
                          <span className="italic">Searching as: "{nextMsg.rewrittenQuery}"</span>
                        </div>
                      ) : null
                    })()}

                    {/* Chunk info badge */}
                    {msg.chunkInfo && (
                      <div className="text-[0.65rem] font-mono text-txt-3 inline-flex items-center gap-1.5 mb-2">
                        {msg.chunkInfo.count} chunks · {msg.chunkInfo.strategy}
                      </div>
                    )}

                  {/* Message content */}
                  <div className={`relative group leading-relaxed w-full
                    ${msg.isError ? 'text-err mt-2' : 'text-txt mt-2'}`}
                  >
                    {msg.role === 'user' ? (
                      <p className="text-sm font-medium">{msg.text}</p>
                    ) : msg.streaming && !msg.text ? (
                      <div className="flex items-center gap-2.5 text-sm text-txt-3">
                        <Loader2 size={14} className="animate-spin" />
                        <span className="animate-pulse">{msg.status || 'Thinking…'}</span>
                      </div>
                    ) : (
                      <div className="pb-4">
                        <SimpleMarkdown text={msg.text} />
                        {msg.streaming && <span className="typing-cursor" />}
                        {msg.role === 'assistant' && !msg.streaming && !msg.isError && (
                          <CopyButton text={msg.text} />
                        )}
                      </div>
                    )}
                  </div>

                  {/* Sources */}
                  {msg.sources && msg.sources.length > 0 && (
                    <div className="mt-3 pt-3 border-t border-border">
                      <p className="text-[0.65rem] font-semibold text-txt-3 uppercase tracking-wider mb-1.5">Sources</p>
                      <div className="flex flex-wrap gap-1.5">
                        {msg.sources.map((s, j) => {
                          const sim = s.similarity
                          const dotColor = sim == null ? 'bg-txt-3' : sim > 0.5 ? 'bg-ok' : sim > 0.3 ? 'bg-warn' : 'bg-err'
                          return (
                            <span 
                              key={j} 
                              onClick={() => s.text ? setPreviewSource(s) : null}
                              className={`inline-flex items-center gap-1.5 px-2 py-0.5 bg-surface-2 border border-border rounded-md text-[0.65rem] font-mono text-txt-2 ${s.text ? 'cursor-pointer hover:border-border-hover hover:text-txt transition' : ''}`}
                              title={s.text ? "Click to view exact text chunk" : ""}
                            >
                              <span className={`w-1.5 h-1.5 rounded-full ${dotColor} flex-shrink-0`} />
                              {s.source.replace(/^[a-f0-9]+_/, '')}
                              {sim != null && <span className="text-txt-3">{(sim * 100).toFixed(0)}%</span>}
                            </span>
                          )
                        })}
                    </div>
                    </div>
                  )}

                  {/* Evaluation metrics (faithfulness + relevancy) */}
                  {msg.role === 'assistant' && !msg.streaming && msg.evaluation && (
                    <EvaluationBadge evaluation={msg.evaluation} />
                  )}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>

            {/* Suggested follow-ups after a conversation */}
            {!isQuerying && messages.length > 0 && messages.length <= 4 && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.5 }}
                className="flex flex-wrap gap-1.5 mt-2"
              >
                {["Tell me more details", "What else does the document say?", "Summarize in bullet points"].map((q, i) => (
                  <button key={i}
                    onClick={() => handleSend(q)}
                    className="px-2.5 py-1 text-[0.7rem] text-txt-3 bg-surface-2 border border-border rounded-full
                      hover:border-border-hover hover:text-txt transition-all cursor-pointer"
                  >
                    {q}
                  </button>
                ))}
              </motion.div>
            )}
          </div>

            {/* Jump-to-bottom button */}
            <AnimatePresence>
              {showScrollBtn && (
                <motion.button
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: 8 }}
                  onClick={scrollToBottom}
                  className="absolute bottom-4 left-1/2 -translate-x-1/2 flex items-center gap-1.5
                    px-3 py-1.5 bg-surface-3 border border-border rounded-full text-[0.7rem]
                    text-txt-2 hover:text-txt hover:border-border-hover shadow-lg transition-all cursor-pointer z-10"
                >
                  ↓ Jump to latest
                </motion.button>
              )}
            </AnimatePresence>
          </div>
        </>
      )}

      {/* Input */}
      <div className="px-6 py-4 bg-surface z-10 w-full max-w-4xl mx-auto">
        <div className={`relative bg-surface-1 border border-border rounded-2xl transition-all
          ${isQuerying ? 'opacity-80' : 'focus-within:border-txt-3 focus-within:shadow-sm'}`}>
          <textarea
            ref={inputRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isQuerying}
            placeholder={isQuerying ? "Generating response…" : "Message Nexus..."}
            rows={1}
            className="w-full bg-transparent px-4 py-4 pr-12 pb-10 text-[0.9rem] text-txt placeholder-txt-3 resize-none outline-none max-h-32 disabled:opacity-50"
            style={{ height: 'auto', minHeight: '64px' }}
            onInput={e => { e.target.style.height = 'auto'; e.target.style.height = Math.min(e.target.scrollHeight, 112) + 'px' }}
          />

          {/* Bottom Toolbar inside input */}
          <div className="absolute left-4 bottom-2.5 flex items-center gap-2">
            <button className="p-1.5 text-txt-3 hover:text-txt hover:bg-surface-2 rounded-full transition-colors cursor-pointer" title="Attach file">
              <Plus size={16} />
            </button>
            <button className="p-1.5 text-txt-3 hover:text-txt hover:bg-surface-2 rounded-full transition-colors cursor-pointer" title="Search web">
              <Globe size={16} />
            </button>


          </div>

          <button
            onClick={() => handleSend()}
            disabled={!input.trim() || isQuerying || !documents?.length}
            className="absolute right-3 bottom-3 w-7 h-7 rounded-lg bg-accent text-white flex items-center justify-center
              hover:bg-accent-light transition-all
              disabled:opacity-20 disabled:cursor-not-allowed cursor-pointer"
          >
            {isQuerying ? <Loader2 size={13} className="animate-spin" /> : <Send size={13} />}
          </button>
        </div>

        {/* No-documents warning */}
        {!documents?.length ? (
          <div className="flex items-center justify-center gap-2 mt-2 text-[0.65rem] text-warn">
            <Upload size={11} />
            Upload a document in the sidebar to start asking questions
          </div>
        ) : (
          <p className="text-center mt-2 text-[0.6rem] text-txt-3/50">
            Local processing · {strategyLabel}{selectedDocs?.length > 0 ? ` · ${selectedDocs.length} doc${selectedDocs.length > 1 ? 's' : ''} selected` : ''}
          </p>
        )}
      </div>

      {/* Source Preview Modal */}
      <AnimatePresence>
        {previewSource && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setPreviewSource(null)}
            className="absolute inset-0 z-50 flex items-center justify-center p-6 bg-surface/80 backdrop-blur-sm"
          >
            <motion.div
              initial={{ scale: 0.95, y: 10 }}
              animate={{ scale: 1, y: 0 }}
              exit={{ scale: 0.95, y: 10 }}
              onClick={e => e.stopPropagation()}
              className="bg-surface border border-border shadow-2xl rounded-xl w-full max-w-3xl max-h-[80vh] flex flex-col overflow-hidden"
            >
              <div className="flex items-center justify-between px-4 py-3 border-b border-border bg-surface-2">
                <div className="flex items-center gap-3">
                  <h3 className="text-sm font-semibold text-txt">{previewSource.source.replace(/^[a-f0-9]+_/, '')}</h3>
                  {previewSource.similarity != null && (
                    <span className="text-xs font-mono text-txt-3 bg-surface-3 px-1.5 py-0.5 rounded">
                      {(previewSource.similarity * 100).toFixed(0)}% Match
                    </span>
                  )}
                </div>
                <button onClick={() => setPreviewSource(null)} className="p-1 hover:bg-surface-3 rounded transition text-txt-3 hover:text-txt">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M18 6L6 18M6 6l12 12"/></svg>
                </button>
              </div>
              <div className="p-5 overflow-y-auto whitespace-pre-wrap font-mono text-[0.75rem] leading-relaxed text-txt-2">
                {previewSource.text}
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </main>
  )
}
