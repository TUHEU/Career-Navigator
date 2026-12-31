import React from 'react'
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { act, render, screen } from '@testing-library/react'
import { AppCtx } from './ctx'
import { RealtimeProvider, useRealtime } from './realtime'
import { makeCtx, makeUser } from './test/helpers'

vi.mock('./sound', () => ({ startRing: vi.fn(() => vi.fn()), pop: vi.fn(), hangupTone: vi.fn() }))
vi.mock('./api', async (orig) => ({ ...(await orig<typeof import('./api')>()), get: vi.fn(async () => ({ iceServers: [] })) }))

class FakeSocket {
  static instances: FakeSocket[] = []; static OPEN = 1
  readyState = 0; sent: any[] = []; onopen: any; onclose: any; onmessage: any; url: string
  constructor(url: string) { this.url = url; FakeSocket.instances.push(this) }
  send(data: string) { this.sent.push(JSON.parse(data)) }
  close() { this.readyState = 3; this.onclose?.() }
  open() { this.readyState = 1; this.onopen?.() }
  emit(ev: object) { this.onmessage?.({ data: JSON.stringify(ev) }) }
}
const sock = () => FakeSocket.instances.at(-1)!

function Probe({ onEvent }: { onEvent?: (e: any) => void }) {
  const rt = useRealtime()
  React.useEffect(() => rt.subscribe((e) => onEvent?.(e)), [rt.subscribe]) // eslint-disable-line
  return <div><span data-testid="status">{rt.status}</span><span data-testid="online">{rt.isOnline('mentor-1') ? 'yes' : 'no'}</span><span data-testid="call">{rt.call ? `${rt.call.phase}:${rt.call.peer.name}` : 'none'}</span><span data-testid="typing">{rt.typing.t1?.name ?? ''}</span>
    <button onClick={rt.declineCall}>decline</button><button onClick={() => rt.send({ type: 'ping' })}>ping</button></div>
}
const mount = (ctx = makeCtx(), onEvent?: (e: any) => void) => render(<AppCtx.Provider value={ctx}><RealtimeProvider><Probe onEvent={onEvent} /></RealtimeProvider></AppCtx.Provider>)

describe('RealtimeProvider', () => {
  beforeEach(() => { FakeSocket.instances = []; vi.stubGlobal('WebSocket', FakeSocket) })

  it('connects to /api/ws for members and reports its status', () => {
    mount(); expect(sock().url).toMatch(/^ws:\/\/.+\/api\/ws$/); expect(screen.getByTestId('status')).toHaveTextContent('connecting')
    act(() => sock().open()); expect(screen.getByTestId('status')).toHaveTextContent('open')
  })
  it('never opens a socket for guests', () => { mount(makeCtx({ user: makeUser({ role: 'guest' }) })); expect(FakeSocket.instances).toHaveLength(0) })
  it('tracks presence from hello and presence events', () => {
    mount(); act(() => sock().open())
    act(() => sock().emit({ type: 'hello', online: ['mentor-1'] })); expect(screen.getByTestId('online')).toHaveTextContent('yes')
    act(() => sock().emit({ type: 'presence', user_id: 'mentor-1', online: false })); expect(screen.getByTestId('online')).toHaveTextContent('no')
  })
  it('forwards events to subscribers and shows typing for a conversation', () => {
    const seen: any[] = []; mount(makeCtx(), (e) => seen.push(e.type)); act(() => sock().open())
    act(() => sock().emit({ type: 'typing', thread_id: 't1', name: 'Mireille' })); expect(screen.getByTestId('typing')).toHaveTextContent('Mireille'); expect(seen).toContain('typing')
  })
  it('refreshes counters and toasts for messages from others but not for your own', () => {
    const ctx = makeCtx(); mount(ctx); act(() => sock().open())
    act(() => sock().emit({ type: 'message', message: { thread_id: 't1', sender_id: 'u1', kind: 'text' } })); expect(ctx.toast).not.toHaveBeenCalled()
    act(() => sock().emit({ type: 'message', message: { thread_id: 't1', sender_id: 'someone', kind: 'text' } })); expect(ctx.refreshCounts).toHaveBeenCalled(); expect(ctx.toast).toHaveBeenCalled()
  })
  it('rings on an incoming call and declining notifies the server', () => {
    mount(); act(() => sock().open())
    act(() => sock().emit({ type: 'call_incoming', call_id: 'c1', thread_id: 't1', video: true, from: { id: 'm', name: 'Mireille', role: 'mentor' } }))
    expect(screen.getByTestId('call')).toHaveTextContent('ringing:Mireille')
    act(() => screen.getByText('decline').click())
    expect(sock().sent).toContainEqual({ type: 'call_decline', call_id: 'c1' }); expect(screen.getByTestId('call')).toHaveTextContent('none')
  })
  it('shows the outcome briefly when the other side ends the call', () => {
    vi.useFakeTimers(); mount(); act(() => sock().open())
    act(() => sock().emit({ type: 'call_incoming', call_id: 'c1', thread_id: 't1', video: false, from: { id: 'm', name: 'Mireille' } }))
    act(() => sock().emit({ type: 'call_ended', call_id: 'c1', status: 'cancelled' })); expect(screen.getByTestId('call')).toHaveTextContent('ended:Mireille')
    act(() => { vi.advanceTimersByTime(2000) }); expect(screen.getByTestId('call')).toHaveTextContent('none'); vi.useRealTimers()
  })
  it('reconnects with back-off after the connection drops', () => {
    vi.useFakeTimers(); mount(); act(() => sock().open()); expect(FakeSocket.instances).toHaveLength(1)
    act(() => sock().close()); expect(screen.getByTestId('status')).toHaveTextContent('closed')
    act(() => { vi.advanceTimersByTime(1100) }); expect(FakeSocket.instances).toHaveLength(2)
    act(() => sock().close()); act(() => { vi.advanceTimersByTime(2100) }); expect(FakeSocket.instances).toHaveLength(3); vi.useRealTimers()
  })
  it('only sends when the socket is open', () => {
    mount(); act(() => screen.getByText('ping').click()); expect(sock().sent).toHaveLength(0)
    act(() => sock().open()); act(() => screen.getByText('ping').click()); expect(sock().sent).toEqual([{ type: 'ping' }])
  })
  it('closes the socket when the provider unmounts', () => { const { unmount } = mount(); act(() => sock().open()); unmount(); expect(sock().readyState).toBe(3) })
})
