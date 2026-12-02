import type { DiagnosticInput } from './types'

/** Разбирает файл внешней методики: JSON {riasec, klimov, ...} или CSV «шкала;значение». */
export function parseImport(text: string): Pick<DiagnosticInput, 'riasec' | 'klimov'> {
  const norm = (xs: number[]) => {
    const max = Math.max(...xs)
    return max > 1 ? xs.map((x) => x / max) : xs
  }
  const trimmed = text.trim()
  if (trimmed.startsWith('{')) {
    const obj = JSON.parse(trimmed) as { riasec?: number[]; klimov?: number[] }
    return {
      riasec: obj.riasec?.length === 6 ? norm(obj.riasec) : undefined,
      klimov: obj.klimov?.length === 5 ? norm(obj.klimov) : undefined,
    }
  }
  const values: Record<string, number> = {}
  for (const line of trimmed.split(/\r?\n/)) {
    const [key, value] = line.split(/[;,\t]/).map((s) => s.trim())
    if (key && value && !Number.isNaN(Number(value))) values[key.toUpperCase()] = Number(value)
  }
  const pick = (keys: string[]) => (keys.every((k) => k in values) ? norm(keys.map((k) => values[k])) : undefined)
  return { riasec: pick(['R', 'I', 'A', 'S', 'E', 'C']), klimov: pick(['П', 'Т', 'Ч', 'З', 'Х']) }
}
