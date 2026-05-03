import { motion } from 'framer-motion'
import { Wifi, WifiOff, Server } from 'lucide-react'

export default function StatusBar({ health }) {
  const connected = health?.ollama_connected
  const status = health === null ? 'offline' : connected ? 'connected' : 'disconnected'

  const config = {
    connected: { dot: 'bg-ok', label: 'Connected', color: 'text-ok' },
    disconnected: { dot: 'bg-err', label: 'Ollama not running — start it to begin', color: 'text-err' },
    offline: { dot: 'bg-warn', label: 'Connecting…', color: 'text-warn' },
  }[status]

  return (
    <div className="flex items-center justify-between px-6 py-1 bg-surface-1 border-b border-border text-[0.65rem]">
      <div className="flex items-center gap-2 text-txt-3">
        <motion.span
          className={`w-1.5 h-1.5 rounded-full ${config.dot}`}
          animate={{ opacity: [1, 0.4, 1] }}
          transition={{ duration: 2, repeat: Infinity }}
        />
        <span>{config.label}</span>
      </div>
      <div className="flex items-center gap-3">
        {connected && health.models_available?.length > 0 && (
          <span className="text-txt-3 font-mono">
            {health.models_available.map(m => m.split(':')[0]).join(', ')}
          </span>
        )}
      </div>
    </div>
  )
}
