import { useState, useEffect, useCallback } from 'react'
import StatusBar from './components/StatusBar'
import Header from './components/Header'
import Sidebar from './components/Sidebar'
import ChatArea from './components/ChatArea'
import BenchmarkModal from './components/BenchmarkModal'
import Toast from './components/Toast'

export default function App() {
  const [health, setHealth] = useState(null)
  const [documents, setDocuments] = useState([])
  const [collections, setCollections] = useState([])
  const [strategy, setStrategy] = useState('fixed')
  const [chunkSize, setChunkSize] = useState(500)
  const [multiStrategy, setMultiStrategy] = useState(false)
  const [showBenchmark, setShowBenchmark] = useState(false)
  const [toasts, setToasts] = useState([])
  const [activeSessionId, setActiveSessionId] = useState(null)
  const [selectedDocs, setSelectedDocs] = useState([])
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false)

  const toast = useCallback((msg, type = 'info') => {
    const id = Date.now()
    setToasts(prev => [...prev, { id, msg, type }])
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 4000)
  }, [])

  const fetchHealth = useCallback(async () => {
    try {
      const res = await fetch('/api/health')
      const data = await res.json()
      setHealth(data)
      setCollections(data.collections || [])
    } catch {
      setHealth(null)
    }
  }, [])

  const fetchDocuments = useCallback(async () => {
    try {
      const res = await fetch('/api/documents')
      const data = await res.json()
      setDocuments(data.documents || [])
      setCollections(data.collections || [])
    } catch { /* silent */ }
  }, [])

  useEffect(() => {
    fetchHealth()
    fetchDocuments()
    const interval = setInterval(fetchHealth, 15000)
    return () => clearInterval(interval)
  }, [fetchHealth, fetchDocuments])

  return (
    <div className="flex flex-col h-screen overflow-hidden">
      <StatusBar health={health} />
      <Header onBenchmark={() => setShowBenchmark(true)} onToggleSidebar={() => setMobileSidebarOpen(prev => !prev)} />
      <div className="flex flex-1 overflow-hidden relative">
        <Sidebar
          strategy={strategy}
          setStrategy={setStrategy}
          chunkSize={chunkSize}
          setChunkSize={setChunkSize}
          multiStrategy={multiStrategy}
          setMultiStrategy={setMultiStrategy}
          documents={documents}
          collections={collections}
          activeSessionId={activeSessionId}
          setActiveSessionId={setActiveSessionId}
          selectedDocs={selectedDocs}
          setSelectedDocs={setSelectedDocs}
          onUploadDone={() => { fetchDocuments(); fetchHealth() }}
          toast={toast}
          isOpen={mobileSidebarOpen}
          onClose={() => setMobileSidebarOpen(false)}
        />
        <ChatArea 
          strategy={strategy} 
          chunkSize={chunkSize} 
          activeSessionId={activeSessionId}
          setActiveSessionId={setActiveSessionId}
          selectedDocs={selectedDocs}
          documents={documents}
          toast={toast} 
        />
      </div>

      {showBenchmark && (
        <BenchmarkModal onClose={() => setShowBenchmark(false)} toast={toast} />
      )}

      <Toast toasts={toasts} />
    </div>
  )
}
