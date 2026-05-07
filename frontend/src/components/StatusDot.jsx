const COLORS = {
  pending: 'bg-gray-500',
  running: 'bg-blue-400 animate-pulse',
  done:    'bg-emerald-400',
  failed:  'bg-red-400',
  missed:  'bg-yellow-400',
  posted:  'bg-emerald-400',
}

export default function StatusDot({ status }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={`w-1.5 h-1.5 rounded-full ${COLORS[status] ?? 'bg-gray-500'}`} />
      <span className="text-xs text-gray-400 capitalize">{status}</span>
    </span>
  )
}
