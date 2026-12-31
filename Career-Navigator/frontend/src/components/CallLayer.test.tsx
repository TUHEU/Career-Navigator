import React from 'react'
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import CallLayer from './CallLayer'
import * as rtModule from '../realtime'

const base = { call: null as any, localStream: null, remoteStream: null, muted: false, camOff: false, sharing: false, acceptCall: vi.fn(), declineCall: vi.fn(), hangup: vi.fn(), toggleMute: vi.fn(), toggleCam: vi.fn(), toggleShare: vi.fn() }
const use = (over: object) => { const rt = { ...base, acceptCall: vi.fn(), declineCall: vi.fn(), hangup: vi.fn(), toggleMute: vi.fn(), toggleCam: vi.fn(), toggleShare: vi.fn(), ...over }; vi.spyOn(rtModule, 'useRealtime').mockReturnValue(rt as never); return rt }
const peer = { id: 'm1', name: 'Dr. Mireille Nkomo', role: 'mentor' }

describe('CallLayer', () => {
  it('renders nothing when there is no call', () => { use({}); const { container } = render(<CallLayer />); expect(container).toBeEmptyDOMElement() })

  it('shows an incoming call with accept and decline', async () => {
    const rt = use({ call: { id: 'c1', threadId: 't', peer, video: true, direction: 'in', phase: 'ringing' } }); render(<CallLayer />)
    expect(screen.getByRole('alertdialog')).toHaveAccessibleName(/Incoming video call from Dr. Mireille Nkomo/); expect(screen.getByText('Incoming video call · mentor')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Accept' })); expect(rt.acceptCall).toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Decline' })); expect(rt.declineCall).toHaveBeenCalled()
  })

  it('labels voice calls differently', () => { use({ call: { id: 'c1', threadId: 't', peer, video: false, direction: 'in', phase: 'ringing' } }); render(<CallLayer />); expect(screen.getByText(/Incoming voice call/)).toBeInTheDocument() })

  it.each([['calling', 'Calling…'], ['ringing', 'Ringing…'], ['connecting', 'Connecting…']])('outgoing call in phase %s shows "%s" and can be cancelled', async (phase, label) => {
    const rt = use({ call: { threadId: 't', peer, video: false, direction: 'out', phase } }); render(<CallLayer />)
    expect(screen.getByText(label)).toBeInTheDocument(); await userEvent.click(screen.getByRole('button', { name: 'Hang up' })); expect(rt.hangup).toHaveBeenCalled()
  })

  it('offers mute, camera and screen-share controls during an active video call', async () => {
    const rt = use({ call: { id: 'c1', threadId: 't', peer, video: true, direction: 'out', phase: 'active', startedAt: Date.now() - 65_000 }, muted: true })
    const { container } = render(<CallLayer />)
    expect(screen.getByRole('button', { name: 'Unmute' })).toHaveAttribute('aria-pressed', 'true')
    await userEvent.click(screen.getByRole('button', { name: 'Unmute' })); await userEvent.click(screen.getByRole('button', { name: /Turn camera off/ })); await userEvent.click(screen.getByRole('button', { name: 'Share screen' }))
    expect(rt.toggleMute).toHaveBeenCalled(); expect(rt.toggleCam).toHaveBeenCalled(); expect(rt.toggleShare).toHaveBeenCalled(); expect(container.querySelector('video.call-remote')).toBeInTheDocument()
  })

  it('voice calls have no camera or screen-share buttons and show a running timer', async () => {
    use({ call: { id: 'c1', threadId: 't', peer, video: false, direction: 'out', phase: 'active', startedAt: Date.now() - 125_000 } }); render(<CallLayer />)
    expect(screen.queryByRole('button', { name: /camera/i })).not.toBeInTheDocument(); expect(screen.queryByRole('button', { name: 'Share screen' })).not.toBeInTheDocument(); expect(await screen.findByText(/^2:0\d$/)).toBeInTheDocument()
  })

  it('shows the outcome and hides the controls once the call ended', () => {
    use({ call: { id: 'c1', threadId: 't', peer, video: true, direction: 'in', phase: 'ended', note: 'Call declined' } }); render(<CallLayer />)
    expect(screen.getByText('Call declined')).toBeInTheDocument(); expect(screen.queryByRole('button', { name: 'Hang up' })).not.toBeInTheDocument()
  })
})
