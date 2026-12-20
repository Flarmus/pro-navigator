import { afterEach, describe, expect, it, vi } from 'vitest'

import { api, ApiError } from '../api'

function mockFetch(status: number, body: unknown, statusText = '') {
  const fetchMock = vi.fn(async () =>
    new Response(body === undefined ? null : JSON.stringify(body), { status, statusText }),
  )
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('api', () => {
  it('добавляет префикс /api и Content-Type для тела', async () => {
    const fetchMock = mockFetch(200, { ok: true })
    await expect(api('/x', { method: 'POST', body: '{}' })).resolves.toEqual({ ok: true })
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
    expect(url).toBe('/api/x')
    expect(new Headers(init.headers).get('Content-Type')).toBe('application/json')
  })

  it('превращает detail из ответа в ApiError', async () => {
    mockFetch(409, { detail: 'Событие уже прошло' })
    const err = await api('/x').catch((e: unknown) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect((err as ApiError).status).toBe(409)
    expect((err as ApiError).message).toBe('Событие уже прошло')
  })

  it('возвращает undefined на 204', async () => {
    mockFetch(204, undefined)
    await expect(api('/x')).resolves.toBeUndefined()
  })
})
