import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { X, Play, Info, Trophy, Zap, Target, Clock, ArrowRight, RotateCcw } from 'lucide-react'
import Tip from './Tip'

/* ── Horizontal bar ── */
const BAR_COLORS = [
  'bg-zinc-800',
  'bg-zinc-600',
  'bg-zinc-500',
  'bg-zinc-400',
]

function MetricBar({ label, value, maxValue, format, rank }) {
  const pct = maxValue > 0 ? (value / maxValue) * 100 : 0
  return (
    <div className="flex items-center gap-3">
      <span className="min-w-[100px] text-right text-xs font-medium text-txt-2 truncate">{label}</span>
      <div className="flex-1 h-7 bg-surface-2 rounded-md overflow-hidden relative">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${Math.max(pct, 2)}%` }}
          transition={{ duration: 0.6, ease: [0.25, 0.8, 0.25, 1], delay: rank * 0.1 }}
          className={`h-full rounded-md ${BAR_COLORS[rank % BAR_COLORS.length]}`}
        />
        <span className="absolute right-2 top-1/2 -translate-y-1/2 text-[0.65rem] font-semibold font-mono text-txt-2">
          {format(value)}
        </span>
      </div>
      {rank === 0 && <Trophy size={14} className="text-warn flex-shrink-0" />}
    </div>
  )
}

/* ── Insight card ── */
function InsightCard({ icon: Icon, title, value, detail, color = 'text-txt' }) {
  return (
    <div className="bg-surface-1 border border-border rounded-xl p-4 flex-1 min-w-[140px]">
      <div className="flex items-center gap-2 mb-2">
        <div className={`w-7 h-7 rounded-lg bg-surface-2 flex items-center justify-center ${color}`}>
          <Icon size={14} />
        </div>
        <span className="text-[0.65rem] font-medium text-txt-3 uppercase tracking-wider">{title}</span>
      </div>
      <p className="text-lg font-bold text-txt font-mono">{value}</p>
      <p className="text-[0.65rem] text-txt-3 mt-0.5">{detail}</p>
    </div>
  )
}

/* ── Chart section with heading ── */
function ChartSection({ title, tip, results, getValue, format, lowerIsBetter }) {
  const values = results.map(r => getValue(r))
  const max = Math.max(...values, 0.001)
  
  // Sort by value descending (or ascending for latency)
  const sorted = [...results].map((r, i) => ({ ...r, _origIdx: i }))
  sorted.sort((a, b) => lowerIsBetter
    ? getValue(a) - getValue(b)
    : getValue(b) - getValue(a)
  )

  return (
    <div className="mb-6">
      <div className="flex items-center gap-1 mb-3">
        <h3 className="text-xs font-semibold text-txt uppercase tracking-wider">{title}</h3>
        {tip && <Tip text={tip} />}
      </div>
      <div className="space-y-2">
        {sorted.map((r, rank) => (
          <MetricBar
            key={r.label}
            label={r.label}
            value={getValue(r)}
            maxValue={max}
            format={format}
            rank={rank}
          />
        ))}
      </div>
    </div>
  )
}

/* ── Main component ── */
export default function BenchmarkModal({ onClose, toast }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)

  async function run() {
    setLoading(true)
    try {
      const res = await fetch('/api/benchmark')
      const json = await res.json()
      if (json.error) {
        toast(json.error, 'error')
        setData(null)
      } else {
        setData(json)
      }
    } catch (e) {
      toast(e.message, 'error')
    }
    setLoading(false)
  }

  const results = data?.strategy_results || []

  // Derive insights
  let bestStrategy = null
  let fastestStrategy = null
  let avgSim = 0
  let avgLatency = 0

  if (results.length > 0) {
    const sims = results.map(r => ({ label: r.label, val: r.aggregate_metrics?.avg_similarity || 0 }))
    const lats = results.map(r => ({ label: r.label, val: r.aggregate_metrics?.avg_latency_ms || 0 }))
    bestStrategy = sims.reduce((a, b) => a.val > b.val ? a : b)
    fastestStrategy = lats.reduce((a, b) => a.val < b.val ? a : b)
    avgSim = sims.reduce((s, x) => s + x.val, 0) / sims.length
    avgLatency = lats.reduce((s, x) => s + x.val, 0) / lats.length
  }

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 bg-black/20 backdrop-blur-sm flex items-center justify-center z-50 p-4"
      onClick={e => { if (e.target === e.currentTarget) onClose() }}
    >
      <motion.div
        initial={{ scale: 0.97, opacity: 0, y: 8 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
        className="w-full max-w-[780px] max-h-[85vh] bg-surface border border-border rounded-2xl flex flex-col overflow-hidden shadow-xl"
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <div>
            <h2 className="text-base font-semibold text-txt flex items-center gap-2">
              Retrieval Benchmark
              <Tip text="Tests each chunking strategy against sample queries to measure retrieval quality, coverage, and speed" />
            </h2>
            <p className="text-[0.7rem] text-txt-3 mt-0.5">Compare strategy performance across your documents</p>
          </div>
          <button onClick={onClose}
            className="w-8 h-8 rounded-lg border border-border flex items-center justify-center hover:bg-surface-2 text-txt-3 hover:text-txt transition cursor-pointer"
          >
            <X size={15} />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6">

          {/* Empty state */}
          {!data && !loading && (
            <div className="text-center py-14">
              <div className="w-12 h-12 mx-auto mb-4 rounded-xl bg-surface-2 flex items-center justify-center">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="text-txt-3">
                  <line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>
                </svg>
              </div>
              <h3 className="text-sm font-semibold text-txt mb-1">Test your indexing strategies</h3>
              <p className="text-xs text-txt-3 max-w-xs mx-auto mb-6 leading-relaxed">
                Runs sample queries against each chunking strategy to find which gives the most accurate retrieval. Enable "Index all strategies" in sidebar settings first.
              </p>
              <button onClick={run}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-accent text-white font-medium text-sm hover:bg-accent-light transition cursor-pointer"
              >
                <Play size={15} /> Run Benchmark
              </button>
            </div>
          )}

          {/* Loading */}
          {loading && (
            <div className="text-center py-14">
              <div className="w-9 h-9 mx-auto border-2 border-surface-3 border-t-accent rounded-full animate-spin mb-4" />
              <p className="text-sm font-medium text-txt">Running benchmark…</p>
              <p className="text-xs text-txt-3 mt-1">Testing each strategy with sample queries</p>
            </div>
          )}

          {/* Results */}
          {data && results.length > 0 && (
            <>
              {/* Insight cards */}
              <div className="flex flex-wrap gap-3 mb-8">
                <InsightCard
                  icon={Trophy}
                  title="Best Strategy"
                  value={bestStrategy.label}
                  detail={`${(bestStrategy.val * 100).toFixed(1)}% avg similarity`}
                  color="text-warn"
                />
                <InsightCard
                  icon={Zap}
                  title="Fastest"
                  value={`${fastestStrategy.val.toFixed(0)}ms`}
                  detail={fastestStrategy.label}
                  color="text-ok"
                />
                <InsightCard
                  icon={Target}
                  title="Avg Accuracy"
                  value={`${(avgSim * 100).toFixed(1)}%`}
                  detail="Across all strategies"
                />
                <InsightCard
                  icon={Clock}
                  title="Avg Latency"
                  value={`${avgLatency.toFixed(0)}ms`}
                  detail="Per query average"
                />
              </div>

              {/* Recommendation */}
              <div className="mb-8 p-4 bg-surface-1 border border-border rounded-xl">
                <div className="flex items-start gap-3">
                  <div className="w-8 h-8 rounded-lg bg-ok/10 flex items-center justify-center flex-shrink-0 mt-0.5">
                    <ArrowRight size={14} className="text-ok" />
                  </div>
                  <div>
                    <p className="text-sm font-medium text-txt mb-0.5">Recommendation</p>
                    <p className="text-xs text-txt-2 leading-relaxed">
                      Based on these results, <strong>{bestStrategy.label}</strong> gives the highest retrieval accuracy 
                      at <strong>{(bestStrategy.val * 100).toFixed(1)}%</strong> similarity.
                      {fastestStrategy.label !== bestStrategy.label && (
                        <> If speed is more important, consider <strong>{fastestStrategy.label}</strong> ({fastestStrategy.val.toFixed(0)}ms).</>
                      )}
                    </p>
                  </div>
                </div>
              </div>

              {/* Charts */}
              <ChartSection
                title="Similarity Score"
                tip="How closely retrieved chunks match the query. Higher is better."
                results={results}
                getValue={r => r.aggregate_metrics?.avg_similarity || 0}
                format={v => (v * 100).toFixed(1) + '%'}
              />
              <ChartSection
                title="Chunk Coverage"
                tip="What percentage of relevant content was retrieved. Higher is better."
                results={results}
                getValue={r => r.aggregate_metrics?.avg_coverage || 0}
                format={v => (v * 100).toFixed(1) + '%'}
              />
              <ChartSection
                title="Query Latency"
                tip="Time to retrieve results. Lower is better."
                results={results}
                getValue={r => r.aggregate_metrics?.avg_latency_ms || 0}
                format={v => v.toFixed(0) + 'ms'}
                lowerIsBetter
              />

              {/* Detailed table */}
              <div className="mt-2 mb-4">
                <div className="flex items-center gap-1 mb-3">
                  <h3 className="text-xs font-semibold text-txt uppercase tracking-wider">Detailed Results</h3>
                  <Tip text="Full breakdown of queries run, similarity, coverage, and latency per strategy" />
                </div>
                <div className="overflow-x-auto border border-border rounded-xl">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="bg-surface-1">
                        {['Strategy', 'Queries', 'Similarity', 'Coverage', 'Latency'].map(h => (
                          <th key={h} className="text-left px-4 py-2.5 text-txt-3 font-semibold uppercase tracking-wider text-[0.6rem] first:rounded-tl-xl last:rounded-tr-xl">{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {results.map((r, i) => {
                        const m = r.aggregate_metrics || {}
                        const sim = m.avg_similarity || 0
                        const isTop = bestStrategy && r.label === bestStrategy.label
                        return (
                          <tr key={i} className={`border-t border-border transition-colors hover:bg-surface-1 ${isTop ? 'bg-ok/5' : ''}`}>
                            <td className="px-4 py-2.5 text-txt font-medium">
                              <div className="flex items-center gap-1.5">
                                {r.label}
                                {isTop && <span className="text-[0.55rem] font-bold text-ok bg-ok/10 px-1.5 py-0.5 rounded-full">BEST</span>}
                              </div>
                            </td>
                            <td className="px-4 py-2.5 font-mono text-txt-2">{r.queries_run}/{r.queries_total}</td>
                            <td className={`px-4 py-2.5 font-mono font-medium ${sim > 0.5 ? 'text-ok' : sim > 0.3 ? 'text-warn' : 'text-err'}`}>
                              {(sim * 100).toFixed(1)}%
                            </td>
                            <td className="px-4 py-2.5 font-mono text-txt-2">{((m.avg_coverage || 0) * 100).toFixed(1)}%</td>
                            <td className="px-4 py-2.5 font-mono text-txt-2">{(m.avg_latency_ms || 0).toFixed(0)}ms</td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Re-run */}
              <div className="flex items-center justify-between pt-2">
                <p className="text-[0.65rem] text-txt-3">
                  Tested {results.reduce((s, r) => s + r.queries_run, 0)} queries across {results.length} strategies
                </p>
                <button onClick={run} disabled={loading}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-border text-xs font-medium text-txt-2 hover:text-txt hover:bg-surface-2 transition cursor-pointer disabled:opacity-50"
                >
                  <RotateCcw size={12} /> Re-run
                </button>
              </div>
            </>
          )}

          {/* No results state */}
          {data && results.length === 0 && (
            <div className="text-center py-14">
              <p className="text-sm text-txt-2 mb-2">No benchmark data available</p>
              <p className="text-xs text-txt-3">Make sure you've uploaded documents with "Index all strategies" enabled.</p>
            </div>
          )}
        </div>
      </motion.div>
    </motion.div>
  )
}
