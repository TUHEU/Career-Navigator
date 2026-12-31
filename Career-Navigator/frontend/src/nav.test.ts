import { describe, expect, it } from 'vitest'
import { NAV, TABS, navFor } from './nav'
import type { Role } from './types'

const ROLES: Role[] = ['job seeker', 'recruiter', 'mentor', 'administrator', 'guest']
describe('navigation', () => {
  it('has unique ids and only valid roles', () => {
    const ids = NAV.map((n) => n[0]); expect(new Set(ids).size).toBe(ids.length)
    for (const n of NAV) for (const r of n[3]) expect(ROLES).toContain(r)
  })
  it.each(ROLES)('%s always has a dashboard and an assistant', (role) => { const ids = navFor(role).map((n) => n[0]); expect(ids).toContain('dashboard'); expect(ids).toContain('assistant') })
  it('keeps recruiter, admin and seeker areas separate', () => {
    expect(navFor('job seeker').map((n) => n[0])).toEqual(expect.arrayContaining(['jobs', 'applications', 'resume', 'studio', 'portfolio', 'mentors', 'messages']))
    expect(navFor('job seeker').map((n) => n[0])).not.toContain('postings'); expect(navFor('job seeker').map((n) => n[0])).not.toContain('users')
    expect(navFor('recruiter').map((n) => n[0])).toEqual(expect.arrayContaining(['postings', 'applicants', 'talent', 'ranking', 'placements']))
    expect(navFor('administrator').map((n) => n[0])).toEqual(expect.arrayContaining(['users', 'moderation', 'ai', 'audit', 'announce']))
    expect(navFor('mentor').map((n) => n[0])).toEqual(expect.arrayContaining(['requests', 'mentees']))
  })
  it('limits guests to read-only discovery tools', () => {
    const g = navFor('guest').map((n) => n[0])
    for (const forbidden of ['applications', 'saved', 'messages', 'resume', 'portfolio', 'trips', 'users']) expect(g).not.toContain(forbidden)
    expect(g).toEqual(expect.arrayContaining(['jobs', 'mentors', 'courses', 'travel', 'health', 'queues']))
  })
  it.each(ROLES)('bottom tabs for %s only point to pages that role may open', (role) => { const allowed = navFor(role).map((n) => n[0]); for (const id of TABS[role]) expect(allowed).toContain(id) })
})
