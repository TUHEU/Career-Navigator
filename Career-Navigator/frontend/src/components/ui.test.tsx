import React from 'react'
import { describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Button, Chips, Confirm, Empty, Input, LoadView, MatchBadge, Modal, Progress, Select, Stat, TagInput, Tags } from './ui'

describe('Button', () => {
  it('fires onClick and supports variants', async () => {
    const on = vi.fn(); render(<Button variant="ghost" onClick={on}>Go</Button>)
    await userEvent.click(screen.getByRole('button', { name: 'Go' })); expect(on).toHaveBeenCalledTimes(1); expect(screen.getByRole('button')).toHaveClass('btn-ghost')
  })
  it('is disabled and silent while loading', async () => {
    const on = vi.fn(); render(<Button loading onClick={on}>Save</Button>)
    const b = screen.getByRole('button'); expect(b).toBeDisabled(); await userEvent.click(b); expect(on).not.toHaveBeenCalled()
  })
})

describe('Input', () => {
  it('toggles password visibility', async () => {
    render(<Input password placeholder="pw" />)
    const field = screen.getByPlaceholderText('pw'); expect(field).toHaveAttribute('type', 'password')
    await userEvent.click(screen.getByRole('button', { name: /show or hide password/i })); expect(field).toHaveAttribute('type', 'text')
  })
  it('shows label and hint', () => { render(<Input label="Email" hint="We never share it" />); expect(screen.getByText('Email')).toBeInTheDocument(); expect(screen.getByText('We never share it')).toBeInTheDocument() })
})

describe('TagInput', () => {
  function Harness({ start = ['Python'] }: { start?: string[] }) { const [v, setV] = React.useState(start); return <TagInput value={v} onChange={setV} /> }
  it('adds tags with Enter, ignores duplicates, removes with the × button and Backspace', async () => {
    render(<Harness />)
    const input = screen.getByPlaceholderText('Type and press Enter')
    await userEvent.type(input, 'React{Enter}'); expect(screen.getByText('React')).toBeInTheDocument()
    await userEvent.type(input, 'python{Enter}'); expect(screen.getAllByText(/python/i)).toHaveLength(1)
    await userEvent.type(input, 'SQL,'); expect(screen.getByText('SQL')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Remove React' })); expect(screen.queryByText('React')).not.toBeInTheDocument()
    await userEvent.type(input, '{Backspace}'); expect(screen.queryByText('SQL')).not.toBeInTheDocument()
  })
})

describe('Tags', () => {
  it('marks verified skills, matched and missing ones', () => {
    render(<Tags items={['Python', 'SQL', 'Docker']} have={['SQL']} miss={['Docker']} verified={['python']} />)
    expect(screen.getByTitle('Verified by a skill quiz')).toHaveTextContent('Python'); expect(screen.getByText('SQL')).toHaveClass('have'); expect(screen.getByText('Docker')).toHaveClass('miss')
  })
  it('collapses extra tags behind a counter', () => { render(<Tags items={['a', 'b', 'c', 'd']} limit={2} />); expect(screen.getByText('+2')).toBeInTheDocument() })
})

describe('Modal & Confirm', () => {
  it('closes on Escape and on overlay click, not on content click', async () => {
    const onClose = vi.fn(); const { container } = render(<Modal title="Hello" onClose={onClose}><p>body</p></Modal>)
    await userEvent.click(screen.getByText('body')); expect(onClose).not.toHaveBeenCalled()
    await userEvent.keyboard('{Escape}'); expect(onClose).toHaveBeenCalledTimes(1)
    await userEvent.click(container.querySelector('.overlay')!); expect(onClose).toHaveBeenCalledTimes(2)
    expect(screen.getByRole('dialog')).toHaveAttribute('aria-label', 'Hello')
  })
  it('Confirm calls the right callback', async () => {
    const yes = vi.fn(), no = vi.fn(); render(<Confirm title="Delete?" text="Sure?" yes="Delete" danger onYes={yes} onNo={no} />)
    await userEvent.click(screen.getByRole('button', { name: 'Delete' })); expect(yes).toHaveBeenCalled(); await userEvent.click(screen.getByRole('button', { name: 'Cancel' })); expect(no).toHaveBeenCalled()
  })
})

describe('small display components', () => {
  it('Chips reports the chosen value', async () => {
    const on = vi.fn(); render(<Chips options={[['a', 'Alpha'], ['b', 'Beta']]} value="a" onChange={on} />)
    expect(screen.getByText('Alpha')).toHaveClass('on'); await userEvent.click(screen.getByText('Beta')); expect(on).toHaveBeenCalledWith('b')
  })
  it('Select renders string and object options', () => { render(<Select label="Role" options={['One', { value: 2, label: 'Two' }]} defaultValue="One" />); expect(within(screen.getByRole('combobox')).getAllByRole('option').map((o) => o.textContent)).toEqual(['One', 'Two']) })
  it.each([[80, 'hi'], [60, 'mid'], [20, 'lo']])('MatchBadge(%i) uses the %s tone', (score, tone) => { render(<MatchBadge score={score as number} />); expect(screen.getByText(`${score}% match`)).toHaveClass(tone as string) })
  it('Progress clamps its width', () => { const { container, rerender } = render(<Progress value={150} />); expect(container.querySelector('i')).toHaveStyle({ width: '100%' }); rerender(<Progress value={-5} />); expect(container.querySelector('i')).toHaveStyle({ width: '0%' }) })
  it('Stat shows label and value', () => { render(<Stat value="12" label="Open jobs" />); expect(screen.getByText('12')).toBeInTheDocument(); expect(screen.getByText('Open jobs')).toBeInTheDocument() })
  it('Empty shows title and help text', () => { render(<Empty title="Nothing" >Add something</Empty>); expect(screen.getByText('Nothing')).toBeInTheDocument(); expect(screen.getByText('Add something')).toBeInTheDocument() })
})

describe('LoadView', () => {
  const base = { reload: vi.fn(), loading: false, error: '', data: null as unknown }
  it('shows a skeleton while loading', () => { render(<LoadView state={{ ...base, loading: true }}>{() => <p>data</p>}</LoadView>); expect(screen.getByLabelText('Loading')).toBeInTheDocument() })
  it('shows the error and a retry button', async () => {
    const reload = vi.fn(); render(<LoadView state={{ ...base, error: 'Boom', reload }}>{() => <p>data</p>}</LoadView>)
    expect(screen.getByRole('alert')).toHaveTextContent('Boom'); await userEvent.click(screen.getByRole('button', { name: /try again/i })); expect(reload).toHaveBeenCalled()
  })
  it('shows the empty state for empty lists and children otherwise', () => {
    const { rerender } = render(<LoadView state={{ ...base, data: [] }} empty={<p>none</p>}>{() => <p>data</p>}</LoadView>); expect(screen.getByText('none')).toBeInTheDocument()
    rerender(<LoadView state={{ ...base, data: [1] }} empty={<p>none</p>}>{(d: number[]) => <p>count {d.length}</p>}</LoadView>); expect(screen.getByText('count 1')).toBeInTheDocument()
  })
})
