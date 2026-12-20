import { describe, expect, it } from 'vitest'

import { parseImport } from '../importDiagnostic'

describe('parseImport', () => {
  it('читает JSON и нормирует шкалы к 0..1', () => {
    const r = parseImport('{"riasec": [10, 5, 0, 0, 0, 0], "klimov": [2, 4, 4, 0, 1]}')
    expect(r.riasec).toEqual([1, 0.5, 0, 0, 0, 0])
    expect(r.klimov).toEqual([0.5, 1, 1, 0, 0.25])
  })

  it('оставляет значения как есть, если они уже в 0..1', () => {
    expect(parseImport('{"riasec": [0.2, 0.4, 1, 0, 0, 0]}').riasec).toEqual([0.2, 0.4, 1, 0, 0, 0])
  })

  it('игнорирует шкалы неверной длины', () => {
    const r = parseImport('{"riasec": [1, 2, 3], "klimov": [1, 2, 3, 4, 5, 6]}')
    expect(r.riasec).toBeUndefined()
    expect(r.klimov).toBeUndefined()
  })

  it('читает CSV с разными разделителями и регистром ключей', () => {
    const csv = 'r;4\ni,2\nA\t0\nS;0\nE;0\nC;0\nП;1\nТ;1\nЧ;1\nЗ;1\nХ;1'
    const r = parseImport(csv)
    expect(r.riasec).toEqual([1, 0.5, 0, 0, 0, 0])
    expect(r.klimov).toEqual([1, 1, 1, 1, 1])
  })

  it('не возвращает шкалу, если в CSV не хватает ключей', () => {
    const r = parseImport('R;1\nI;1')
    expect(r.riasec).toBeUndefined()
    expect(r.klimov).toBeUndefined()
  })

  it('бросает ошибку на битом JSON', () => {
    expect(() => parseImport('{не json')).toThrow()
  })
})
