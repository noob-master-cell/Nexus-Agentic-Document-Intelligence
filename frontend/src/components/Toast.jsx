import { AnimatePresence, motion } from 'framer-motion'

export default function Toast({ toasts }) {
  return (
    <div className="fixed bottom-4 right-4 flex flex-col gap-2 z-[200]">
      <AnimatePresence>
        {toasts.map(t => (
          <motion.div
            key={t.id}
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 20 }}
            className={`px-4 py-3 rounded-xl text-sm bg-surface-1 border shadow-xl shadow-black/30 max-w-sm
              ${t.type === 'success' ? 'border-l-2 border-l-ok border-border' :
                t.type === 'error' ? 'border-l-2 border-l-err border-border' :
                'border-l-2 border-l-accent border-border'}`}
          >
            {t.msg}
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  )
}
