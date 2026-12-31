import React from 'react'
import { describe, expect, it, vi } from 'vitest'
import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import Auth from './Auth'
import { makeUser, mockFetch, renderWithApp } from '../test/helpers'

const session = { user: makeUser(), counts: { notifications: 0, messages: 0 } }
function setup(routes: Record<string, (body: any) => { status?: number; body?: unknown }> = {}) {
  const f = mockFetch((url, init) => {
    const key = `${init.method || 'GET'} ${url.replace('/api', '')}`
    if (key === 'GET /health') return { body: { env: 'development' } }
    const h = routes[key]; if (!h) throw new Error('unexpected request ' + key)
    return h(init.body ? JSON.parse(String(init.body)) : undefined)
  })
  const onAuthed = vi.fn(); renderWithApp(<Auth onAuthed={onAuthed} />); return { f, onAuthed }
}

describe('Auth screen', () => {
  it('looks like the reference sign-in screen', async () => {
    setup()
    expect(screen.getByRole('heading', { name: 'Sign In' })).toBeInTheDocument()
    await screen.findByRole('button', { name: 'Mentor' })           // let the initial health check settle
    for (const el of [screen.getByPlaceholderText('Email Address'), screen.getByPlaceholderText('Password'), screen.getByLabelText('Remember me'), screen.getByText('Forgot Password?'), screen.getByRole('button', { name: 'Continue as Guest' }), screen.getByText('Create Account')]) expect(el).toBeInTheDocument()
  })
  it('signs in with email, password and the remember-me flag', async () => {
    const { f, onAuthed } = setup({ 'POST /auth/login': () => ({ body: session }) })
    await userEvent.type(screen.getByPlaceholderText('Email Address'), 'amina@example.com'); await userEvent.type(screen.getByPlaceholderText('Password'), 'Passw0rdOK')
    await userEvent.click(screen.getByLabelText('Remember me')); await userEvent.click(screen.getByRole('button', { name: 'Sign In' }))
    await waitFor(() => expect(onAuthed).toHaveBeenCalledWith(session))
    const login = f.mock.calls.find((c) => String(c[0]).endsWith('/auth/login'))!; expect(JSON.parse(String(login[1].body))).toEqual({ email: 'amina@example.com', password: 'Passw0rdOK', remember: false })
  })
  it('shows server errors', async () => {
    setup({ 'POST /auth/login': () => ({ status: 401, body: { detail: 'Email or password is incorrect' } }) })
    await userEvent.type(screen.getByPlaceholderText('Email Address'), 'a@b.co'); await userEvent.type(screen.getByPlaceholderText('Password'), 'x'); await userEvent.click(screen.getByRole('button', { name: 'Sign In' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is incorrect')
  })
  it('continues as a guest', async () => {
    const { onAuthed } = setup({ 'POST /auth/guest': () => ({ body: { user: makeUser({ role: 'guest', guest: true }), counts: { notifications: 0, messages: 0 } } }) })
    await userEvent.click(screen.getByRole('button', { name: 'Continue as Guest' })); await waitFor(() => expect(onAuthed).toHaveBeenCalled())
  })
  it('offers one-click demo accounts in development only', async () => {
    setup({ 'POST /auth/demo': (b) => ({ body: { ...session, user: makeUser({ role: b.role }) } }) })
    expect(await screen.findByRole('button', { name: 'Mentor' })).toBeInTheDocument()
  })
  it('adapts the sign-up form to the chosen role', async () => {
    setup()
    await userEvent.click(screen.getByText('Create Account', { selector: 'button' }))
    expect(screen.getByPlaceholderText('Full name')).toBeInTheDocument(); expect(screen.queryByPlaceholderText('Company')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Recruiter' })); expect(screen.getByPlaceholderText('Company')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Mentor' })); expect(screen.getByPlaceholderText(/Your title/)).toBeInTheDocument()
  })
  it('walks through registration and e-mail verification (dev code shown on screen)', async () => {
    const { onAuthed } = setup({ 'POST /auth/register': () => ({ body: { message: 'sent', preview_code: '123456' } }), 'POST /auth/verify': (b) => (b.code === '123456' ? { body: session } : { status: 400, body: { detail: 'bad code' } }) })
    await userEvent.click(screen.getByText('Create Account', { selector: 'button' }))
    await userEvent.type(screen.getByPlaceholderText('Full name'), 'New Person'); await userEvent.type(screen.getByPlaceholderText('Email Address'), 'new@example.com'); await userEvent.type(screen.getByPlaceholderText('Password'), 'Passw0rdOK')
    await userEvent.click(screen.getByRole('button', { name: 'Create Account' }))
    expect(await screen.findByText('123456')).toBeInTheDocument()                                       // development hint
    const verify = screen.getByRole('button', { name: 'Verify' }); expect(verify).toBeDisabled()
    await userEvent.type(screen.getByLabelText('Verification code'), '123456'); await userEvent.click(verify); await waitFor(() => expect(onAuthed).toHaveBeenCalled())
  })
  it('switches to verification when an unverified user signs in', async () => {
    setup({ 'POST /auth/login': () => ({ status: 403, body: { detail: { message: 'Verify first', needs_verification: true, preview_code: '654321' } } }) })
    await userEvent.type(screen.getByPlaceholderText('Email Address'), 'a@b.co'); await userEvent.type(screen.getByPlaceholderText('Password'), 'x'); await userEvent.click(screen.getByRole('button', { name: 'Sign In' }))
    expect(await screen.findByLabelText('Verification code')).toBeInTheDocument(); expect(screen.getByText('654321')).toBeInTheDocument()
  })
  it('supports the forgot-password flow', async () => {
    setup({ 'POST /auth/forgot-password': () => ({ body: { message: 'If an account exists…', preview_code: '111222' } }), 'POST /auth/reset-password': () => ({ body: { message: 'Your password has been updated.' } }) })
    await userEvent.click(screen.getByText('Forgot Password?')); await userEvent.type(screen.getByPlaceholderText('Email Address'), 'a@b.co'); await userEvent.click(screen.getByRole('button', { name: 'Send code' }))
    await userEvent.type(await screen.findByLabelText('Reset code'), '111222'); await userEvent.type(screen.getByPlaceholderText('New password'), 'Another1Pass'); await userEvent.click(screen.getByRole('button', { name: 'Reset password' }))
    expect(await screen.findByText('Your password has been updated.')).toBeInTheDocument()
  })
})
