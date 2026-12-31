import { describe, expect, it, vi } from 'vitest'
import { ago, api, download, initials, money, post } from './api'
import { mockFetch } from './test/helpers'

describe('formatters', () => {
  it('ago() uses friendly relative times', () => {
    const t = (ms: number) => new Date(Date.now() - ms).toISOString()
    expect(ago(t(5_000))).toBe('just now'); expect(ago(t(5 * 60_000))).toBe('5 min ago'); expect(ago(t(3 * 3_600_000))).toBe('3 h ago'); expect(ago(t(2 * 86_400_000))).toBe('2 d ago')
    expect(ago(null)).toBe(''); expect(ago(t(30 * 86_400_000))).toMatch(/\d{4}/)
  })
  it('money() formats XAF and hides zero', () => { expect(money(150000)).toMatch(/150.000 XAF/); expect(money(0)).toBe(''); expect(money(undefined)).toBe('') })
  it('initials() takes first and last word', () => { expect(initials('Amina Tchoumi')).toBe('AT'); expect(initials('Dr. Mireille Nkomo')).toBe('DN'); expect(initials('Madonna')).toBe('M'); expect(initials('')).toBe('?') })
})

describe('api()', () => {
  it('sends JSON with credentials and returns the parsed body', async () => {
    const f = mockFetch(() => ({ body: { ok: true } }))
    expect(await post('/jobs', { a: 1 })).toEqual({ ok: true })
    const [url, init] = f.mock.calls[0]
    expect(url).toBe('/api/jobs'); expect(init.method).toBe('POST'); expect(init.credentials).toBe('include'); expect(init.body).toBe('{"a":1}'); expect((init.headers as Record<string, string>)['Content-Type']).toBe('application/json')
  })
  it('does not set a JSON content type for FormData (the browser adds the boundary)', async () => {
    const f = mockFetch(() => ({ body: {} }))
    await api('/upload', { method: 'POST', form: new FormData() })
    expect((f.mock.calls[0][1].headers as Record<string, string>)['Content-Type']).toBeUndefined()
  })
  it.each([
    [{ detail: 'Nope' }, 'Nope'], [{ detail: { message: 'Verify first', needs_verification: true } }, 'Verify first'],
    [{ detail: [{ msg: 'too short' }, { msg: 'bad email' }] }, 'too short; bad email'], [{}, 'Something went wrong'],
  ])('turns error bodies into readable messages (%#)', async (body, message) => {
    mockFetch(() => ({ status: 400, body }))
    await expect(api('/x')).rejects.toMatchObject({ message, status: 400 })
  })
  it('exposes structured error details', async () => {
    mockFetch(() => ({ status: 403, body: { detail: { message: 'm', needs_verification: true, preview_code: '123456' } } }))
    await expect(api('/x')).rejects.toMatchObject({ detail: { preview_code: '123456' } })
  })
  it('explains network failures', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('Failed to fetch') }))
    await expect(api('/x')).rejects.toThrow(/Cannot reach the server/)
  })
  it('download() saves the blob using the server-provided file name', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, blob: async () => new Blob(['pdf']), headers: { get: () => 'attachment; filename="My-CV.pdf"' }, json: async () => ({}) })))
    const url = Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:x'), revokeObjectURL: vi.fn() })
    const clicked: string[] = []
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) { clicked.push(this.download) })
    await download('/resumes/export', { a: 1 })
    expect(clicked).toEqual(['My-CV.pdf']); expect(url.createObjectURL).toHaveBeenCalled()
  })
})
