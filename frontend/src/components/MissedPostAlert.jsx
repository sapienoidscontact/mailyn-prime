export default function MissedPostAlert({ count, onDismiss }) {
  if (!count) return null
  return (
    <div className="flex items-center justify-between bg-yellow-900/30 border border-yellow-700
                    rounded-xl px-4 py-3 text-sm">
      <span className="text-yellow-300">
        ⚠ {count} missed post{count !== 1 ? 's' : ''} detected — scheduler will reschedule automatically.
      </span>
      {onDismiss && (
        <button onClick={onDismiss} className="text-yellow-500 hover:text-yellow-300 ml-4 text-xs">
          Dismiss
        </button>
      )}
    </div>
  )
}
