import { describe, expect, it } from 'vitest'

import { formatDateTime } from '../format'

describe('formatDateTime', () => {
  it('пишет дату по-русски с временем', () => {
    const s = formatDateTime('2026-03-05T14:30:00')
    expect(s).toMatch(/5 мар/)
    expect(s).toMatch(/14:30/)
  })
})
