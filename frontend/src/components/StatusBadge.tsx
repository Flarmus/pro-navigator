import { clsx } from 'clsx'

import type { HypothesisStatus } from '../lib/types'
import { HYPOTHESIS_STATUS_LABEL } from '../lib/types'

const TONE: Record<HypothesisStatus, string> = {
  testing: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200',
  confirmed: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200',
  doubtful: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200',
  rejected: 'bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-200',
}

export default function StatusBadge({ status, className }: { status: HypothesisStatus; className?: string }) {
  return (
    <span className={clsx('inline-flex rounded-full px-2 py-0.5 text-xs font-medium', TONE[status], className)}>
      {HYPOTHESIS_STATUS_LABEL[status]}
    </span>
  )
}
