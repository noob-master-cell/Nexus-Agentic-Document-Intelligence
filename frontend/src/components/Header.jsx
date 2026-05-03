import { Menu } from 'lucide-react'
import Tip from './Tip'

export default function Header({ onBenchmark, onToggleSidebar }) {
  return (
    <header className="flex items-center justify-between px-4 md:px-6 py-3 border-b border-border bg-surface sticky top-0 z-20">
      <div className="flex items-center gap-2.5">
        <button 
          onClick={onToggleSidebar}
          className="md:hidden p-1.5 -ml-1.5 text-txt-2 hover:text-txt hover:bg-surface-2 rounded-lg transition-colors cursor-pointer"
        >
          <Menu size={18} />
        </button>
        <div className="w-7 h-7 rounded-lg bg-accent flex items-center justify-center">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
            <path d="M12 2L2 7l10 5 10-5-10-5z" />
            <path d="M2 17l10 5 10-5" />
            <path d="M2 12l10 5 10-5" />
          </svg>
        </div>
        <h1 className="text-[0.95rem] font-semibold tracking-tight text-txt hidden sm:block">Nexus</h1>
      </div>
      
      <div className="flex items-center gap-1">
        <button
          onClick={onBenchmark}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-txt-2 hover:text-txt hover:bg-surface-2 border border-transparent hover:border-border transition-all cursor-pointer"
        >
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>
          Benchmark
        </button>
        <Tip text="Compare chunking strategies to find the best retrieval accuracy for your documents" />
      </div>
    </header>
  )
}
