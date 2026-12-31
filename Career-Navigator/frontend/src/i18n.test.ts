import { describe, expect, it } from 'vitest'
import { FR, makeT } from './i18n'

describe('i18n', () => {
  it('translates known labels to French and falls back to English', () => {
    const t = makeT('French')
    expect(t('Sign In')).toBe('Se connecter'); expect(t('Dashboard')).toBe('Tableau de bord'); expect(t('A sentence that is not in the dictionary')).toBe('A sentence that is not in the dictionary')
  })
  it('keeps English untouched', () => { expect(makeT('English')('Sign In')).toBe('Sign In') })
  it('has no empty translations', () => { for (const [k, v] of Object.entries(FR)) { expect(k.trim()).not.toBe(''); expect(v.trim()).not.toBe('') } })
})
