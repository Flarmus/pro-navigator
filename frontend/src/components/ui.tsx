import { clsx } from 'clsx'

/** Знак «Навигатора»: стрелка-указатель, нарисованная одной голубой линией. */
export function Mark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" fill="none" className={clsx('size-6', className)} aria-hidden>
      <path
        d="M16 3.5c.9 4.6 2.6 8.4 5.4 11.2-2.8 2.6-4.5 6.6-5.4 13.8-.9-7.2-2.6-11.2-5.4-13.8C13.4 11.9 15.1 8.1 16 3.5Z"
        stroke="#3a8bef"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <circle cx="16" cy="14.6" r="1.6" fill="#3a8bef" />
    </svg>
  )
}

/** Словесный знак: антиква, как подпись. */
export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={clsx('flex items-center gap-1.5', className)}>
      <Mark className="size-6" />
      <span className="display text-[1.35rem] leading-none tracking-[-0.03em]">Навигатор</span>
    </span>
  )
}

const CONFETTI = [
  { left: '2%', bottom: 16, color: 'var(--color-confetti-orange)' },
  { left: '9%', bottom: 2, color: 'var(--color-confetti-cyan)' },
  { left: '24%', bottom: 18, color: 'var(--color-confetti-green)' },
  { left: '40%', bottom: 4, color: 'var(--color-confetti-pink)' },
  { left: '54%', bottom: 18, color: 'var(--color-confetti-yellow)' },
  { left: '71%', bottom: 30, color: 'var(--color-confetti-violet)' },
  { left: '89%', bottom: 4, color: 'var(--color-confetti-orange)' },
]

/** Россыпь цветных прямоугольников внизу секции — подпись стиля. */
export function Confetti({ className }: { className?: string }) {
  return (
    <div className={clsx('confetti', className)} aria-hidden>
      {CONFETTI.map((c) => (
        <i key={c.left} style={{ left: c.left, bottom: c.bottom, background: c.color }} />
      ))}
    </div>
  )
}
