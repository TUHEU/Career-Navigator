import React from 'react'
import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { Paper } from './Resume'
import type { TemplateSpec } from './Resume'
import type { ResumeData } from '../types'

const DATA: ResumeData = { name: 'Amina Tchoumi', email: 'a@b.co', phone: '+237 600', location: 'Yaoundé', headline: 'Full-stack developer', summary: 'Builder of useful products.', skills: ['Python', 'React'],
  experience: [{ title: 'Intern', company: 'Camtech', start: '2025', end: '2025', current: false, bullets: ['Built a dashboard.', 'Fixed 20 bugs.'] }],
  education: [{ school: 'ICT University', degree: 'Bachelor', field: 'CS', start: '2023', end: '2026', details: '' }], projects: [{ title: 'GlobeTrotter', description: 'Travel app' }],
  languages: [{ name: 'French', level: 'Native' }], certifications: ['Meta Front-End'], links: { github: 'https://github.com/x' } }
const spec = (layout: TemplateSpec['layout'], over: Partial<TemplateSpec> = {}): TemplateSpec => ({ id: layout, name: layout, layout, accent: '#0891b2', font: 'sans', best_for: '', photo: true, ...over })

describe.each(['single', 'centered', 'banner', 'sidebar', 'sidebar-light', 'timeline'] as const)('Paper layout "%s"', (layout) => {
  it('renders every section of the CV', () => {
    render(<Paper d={DATA} spec={spec(layout)} />)
    for (const text of ['Amina Tchoumi', 'Builder of useful products.', 'Built a dashboard.', 'Fixed 20 bugs.', 'ICT University', 'GlobeTrotter', 'Meta Front-End', 'Python', 'French']) expect(screen.getAllByText(new RegExp(text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))).length).toBeGreaterThan(0)
  })
})

describe('Paper styling', () => {
  it('applies the accent colour and font', () => {
    const { container } = render(<Paper d={DATA} spec={spec('single')} style={{ accent: '#e11d48', font: 'serif' }} />)
    const paper = container.querySelector('.paper') as HTMLElement
    expect(paper.style.getPropertyValue('--acc')).toBe('#e11d48'); expect(paper.style.fontFamily).toMatch(/Georgia/)
  })
  it('shows the photo only when one is provided', () => {
    const { container, rerender } = render(<Paper d={DATA} spec={spec('banner')} />); expect(container.querySelector('img.cv-photo')).toBeNull()
    rerender(<Paper d={DATA} spec={spec('banner')} photo="data:image/png;base64,AAAA" />); expect(container.querySelector('img.cv-photo')).toHaveAttribute('src', 'data:image/png;base64,AAAA')
  })
  it('lays out the timeline template with dates in their own column', () => { const { container } = render(<Paper d={DATA} spec={spec('timeline')} />); expect(container.querySelector('.cv-tl-when')).toHaveTextContent('2025 – 2025') })
  it('survives an almost empty CV', () => { render(<Paper d={{ ...DATA, summary: '', skills: [], experience: [], education: [], projects: [], languages: [], certifications: [], links: {} }} spec={spec('sidebar')} />); expect(screen.getAllByText('Amina Tchoumi').length).toBeGreaterThan(0) })
})
