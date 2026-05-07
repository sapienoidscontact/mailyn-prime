export default function NicheLockBadge({ locked }) {
  return (
    <span className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full
      ${locked
        ? 'bg-red-900/40 text-red-300 border border-red-700'
        : 'bg-emerald-900/40 text-emerald-300 border border-emerald-700'
      }`}
    >
      {locked ? '⚿ Locked' : '✓ Unlocked'}
    </span>
  )
}
