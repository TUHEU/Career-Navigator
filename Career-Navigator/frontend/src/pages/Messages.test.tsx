import React from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import Messages from './Messages'
import * as rtModule from '../realtime'
import * as apiModule from '../api'
import { makeUser, renderWithApp } from '../test/helpers'

vi.mock('../api', async (orig) => ({ ...(await orig<typeof import('../api')>()), get: vi.fn(), post: vi.fn(), patch: vi.fn(), del: vi.fn(), api: vi.fn() }))
const mentor = { id: 'm1', name: 'Dr. Mireille Nkomo', role: 'mentor', title: 'Architect', online: true, picture: '' }
const thread = { id: 't1', kind: 'mentor', other: mentor, last_message: { text: 'Great base.', at: '2026-12-20T10:00:00Z', mine: false }, last_at: '2026-12-20T10:00:00Z', unread: 2 }
const msg = (over: object) => ({ id: 'x', thread_id: 't1', sender_id: 'm1', kind: 'text', text: '', reactions: {}, created_at: '2026-12-20T10:00:00Z', ...over })
const messages = [msg({ id: 'a', text: 'Welcome Amina!' }), msg({ id: 'b', sender_id: 'u1', text: 'Thank you!', created_at: '2026-12-20T10:05:00Z' }),
  msg({ id: 'c', kind: 'audio', media: { url: '/api/media/v.webm', duration: 4, content_type: 'audio/webm', name: 'v', size: 10 }, created_at: '2026-12-20T10:06:00Z' }),
  msg({ id: 'd', kind: 'call', call: { video: true, status: 'missed' }, created_at: '2026-12-20T10:07:00Z' }),
  msg({ id: 'e', text: 'Nice', reactions: { '👍': ['u1'] }, created_at: '2026-12-20T10:08:00Z' })]

let rt: any
beforeEach(() => {
  location.hash = '#/messages/t1'
  rt = { status: 'open', isOnline: (id?: string) => id === 'm1', subscribe: vi.fn(() => () => {}), send: vi.fn(), typing: {}, setActiveThread: vi.fn(), startCall: vi.fn() }
  vi.spyOn(rtModule, 'useRealtime').mockReturnValue(rt)
  vi.mocked(apiModule.get).mockImplementation(async (p: string) => (p === '/threads' ? [thread] : { messages, other_last_read: '2026-12-20T10:06:00Z', thread, other_online: true }) as never)
  vi.mocked(apiModule.post).mockImplementation(async (p: string, body: any) => (p.endsWith('/read') ? { ok: true } : msg({ id: 'new', sender_id: 'u1', text: body?.text, created_at: new Date().toISOString() })) as never)
})
const open = () => renderWithApp(<Messages param="t1" />, { user: makeUser() })

describe('Messages', () => {
  it('lists conversations with preview, unread badge and online status', async () => {
    renderWithApp(<Messages param="" />); expect(await screen.findByText('Great base.')).toBeInTheDocument(); expect(screen.getByText('2')).toBeInTheDocument(); expect(screen.getByLabelText('online')).toBeInTheDocument(); expect(screen.getByText('● Live')).toBeInTheDocument()
  })
  it('shows an empty state without conversations', async () => { vi.mocked(apiModule.get).mockResolvedValue([] as never); renderWithApp(<Messages param="" />); expect(await screen.findByText('No conversations yet')).toBeInTheDocument() })
  it('renders text, voice notes, call history and reactions', async () => {
    open(); expect(await screen.findByText('Welcome Amina!')).toBeInTheDocument()
    expect(screen.getByText('Thank you!')).toBeInTheDocument(); expect(document.querySelector('.bubble audio')).toHaveAttribute('src', '/api/media/v.webm')
    expect(screen.getByText(/Incoming video call · Missed/)).toBeInTheDocument(); expect(screen.getByRole('button', { name: '👍 1' })).toHaveClass('me')
  })
  it('shows read receipts only on your own messages', async () => {
    open(); await screen.findByText('Thank you!'); const mine = screen.getByText('Thank you!').closest('.bubble')!
    expect(within(mine as HTMLElement).getByLabelText('Read')).toBeInTheDocument(); expect(within(screen.getByText('Welcome Amina!').closest('.bubble') as HTMLElement).queryByLabelText('Read')).not.toBeInTheDocument()
  })
  it('marks the conversation as read and tells the provider which thread is open', async () => {
    open(); await screen.findByText('Welcome Amina!'); await waitFor(() => expect(apiModule.post).toHaveBeenCalledWith('/threads/t1/read')); expect(rt.setActiveThread).toHaveBeenCalledWith('t1')
  })
  it('sends a message on Enter and shows it', async () => {
    open(); await screen.findByText('Welcome Amina!')
    await userEvent.type(screen.getByLabelText('Message'), 'Hello mentor{Enter}')
    await waitFor(() => expect(apiModule.post).toHaveBeenCalledWith('/threads/t1/messages', { text: 'Hello mentor', reply_to: undefined })); expect(await screen.findByText('Hello mentor')).toBeInTheDocument()
  })
  it('signals typing (throttled) while the user types', async () => {
    open(); await screen.findByText('Welcome Amina!'); await userEvent.type(screen.getByLabelText('Message'), 'abc')
    expect(rt.send.mock.calls.filter((c: any[]) => c[0].type === 'typing')).toHaveLength(1)
  })
  it('shows the typing indicator of the other person', async () => { rt.typing = { t1: { name: 'Mireille', at: Date.now() } }; open(); expect(await screen.findAllByText('typing…')).not.toHaveLength(0) })
  it('starts voice and video calls from the header', async () => {
    open(); await screen.findByText('Welcome Amina!')
    await userEvent.click(screen.getByRole('button', { name: 'Voice call' })); expect(rt.startCall).toHaveBeenLastCalledWith('t1', expect.objectContaining({ id: 'm1', name: 'Dr. Mireille Nkomo' }), false)
    await userEvent.click(screen.getByRole('button', { name: 'Video call' })); expect(rt.startCall).toHaveBeenLastCalledWith('t1', expect.anything(), true)
  })
  it('can call back from the call history', async () => { open(); await userEvent.click(await screen.findByRole('button', { name: 'Call back' })); expect(rt.startCall).toHaveBeenCalledWith('t1', expect.anything(), true) })
  it('replies to a message and reacts through the message menu', async () => {
    open(); await screen.findByText('Welcome Amina!')
    const row = screen.getByText('Welcome Amina!').closest('.msg-row') as HTMLElement
    await userEvent.click(within(row).getByRole('button', { name: 'Message options' })); await userEvent.click(screen.getByRole('button', { name: /Reply/ }))
    expect(within(document.querySelector('.reply-bar') as HTMLElement).getByText(/Welcome Amina!/)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Message'), 'Replying{Enter}'); await waitFor(() => expect(apiModule.post).toHaveBeenCalledWith('/threads/t1/messages', { text: 'Replying', reply_to: 'a' }))
    await userEvent.click(within(row).getByRole('button', { name: 'Message options' })); await userEvent.click(screen.getByRole('button', { name: '🔥' }))
    expect(apiModule.post).toHaveBeenCalledWith('/threads/t1/messages/a/react', { emoji: '🔥' })
  })
  it('lets you delete only your own messages', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true); open(); await screen.findByText('Thank you!')
    await userEvent.click(within(screen.getByText('Welcome Amina!').closest('.msg-row') as HTMLElement).getByRole('button', { name: 'Message options' })); expect(screen.queryByRole('button', { name: /Delete/ })).not.toBeInTheDocument()
    await userEvent.keyboard('{Escape}'); document.body.click()
    await userEvent.click(within(screen.getByText('Thank you!').closest('.msg-row') as HTMLElement).getByRole('button', { name: 'Message options' })); await userEvent.click(screen.getByRole('button', { name: /Delete/ }))
    await waitFor(() => expect(apiModule.del).toHaveBeenCalledWith('/threads/t1/messages/b'))
  })
  it('offers voice-note recording instead of Send when the box is empty', async () => {
    open(); await screen.findByText('Welcome Amina!'); expect(screen.getByRole('button', { name: 'Record voice note' })).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Message'), 'x'); expect(screen.getByRole('button', { name: 'Send' })).toBeInTheDocument()
  })
})
