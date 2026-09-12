import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { createI18n } from 'vue-i18n'

import type { ComplianceRow, QuestionnaireItem } from '@/api/types'
import en from '@/i18n/en.json'
import uk from '@/i18n/uk.json'

import ComplianceTable from '../ComplianceTable.vue'
import FlagList from '../FlagList.vue'
import QuestionCard from '../QuestionCard.vue'
import RiskGauge from '../RiskGauge.vue'

vi.mock('@/api/market', () => ({ marketApi: { instruments: async () => ({ results: [] }) } }))

const i18n = createI18n({ legacy: false, locale: 'uk', messages: { en, uk } })
const global = { plugins: [i18n] }

const single: QuestionnaireItem = {
  key: 'self_word',
  block: 'tolerance',
  kind: 'single',
  question: 'Q?',
  options: [
    { value: 'a', label: 'A' },
    { value: 'b', label: 'B' },
  ],
}

describe('QuestionCard', () => {
  it('emits the picked option and supports number keys', async () => {
    const w = mount(QuestionCard, { props: { item: single, modelValue: '' }, global })
    await w.findAll('input[type=radio]')[1].trigger('change')
    expect(w.emitted('update:modelValue')?.[0]).toEqual(['b'])
    await w.find('fieldset').trigger('keydown', { key: '1' })
    expect(w.emitted('update:modelValue')?.[1]).toEqual(['a'])
  })

  it('multi with «none» clears the other choices and shows counts', async () => {
    const item: QuestionnaireItem = {
      ...single,
      key: 'excluded_sectors',
      kind: 'multi',
      options: [
        { value: 'Energy', label: 'Energy', count: 5 },
        { value: 'none', label: 'None' },
      ],
    }
    const w = mount(QuestionCard, { props: { item, modelValue: ['Energy'] }, global })
    expect(w.text()).toContain('Енергетика')
    expect(w.text()).toContain('5')
    await w.findAll('input[type=checkbox]')[1].trigger('change')
    expect(w.emitted('update:modelValue')?.[0]).toEqual([['none']])
  })

  it('marks the recommended option', () => {
    const w = mount(QuestionCard, {
      props: { item: single, modelValue: 'a', recommended: 'b' },
      global,
    })
    expect(w.text()).toContain('рекомендовано')
  })
})

describe('ComplianceTable', () => {
  it('renders one badge per status and percent limits', () => {
    const rows: ComplianceRow[] = [
      { code: 'position_cap', limit: 15, actual: 18.4, subject: 'NVDA', status: 'breached' },
      { code: 'sector_cap', limit: 35, actual: 31, subject: 'Technology', status: 'ok' },
      { code: 'realised_range', limit: '-15…+20', actual: null, subject: '', status: 'no_data' },
    ]
    const w = mount(ComplianceTable, { props: { rows }, global })
    const badges = w.findAll('.badge').map((b) => b.text())
    expect(badges).toEqual(['перевищено', 'ок', 'немає даних'])
    expect(w.text()).toContain('18.4%')
    expect(w.text()).toContain('Технології')
  })
})

describe('FlagList', () => {
  it('offers clarify/keep only when editable and emits', async () => {
    const flags = [
      { code: 'short_horizon_equities', severity: 'block' as const, jump_to: ['horizon'] },
    ]
    const readOnly = mount(FlagList, { props: { flags }, global })
    expect(readOnly.findAll('button')).toHaveLength(0)
    const w = mount(FlagList, { props: { flags, editable: true, accepted: [] }, global })
    const buttons = w.findAll('button')
    expect(buttons).toHaveLength(2)
    await buttons[0].trigger('click')
    await buttons[1].trigger('click')
    expect(w.emitted('jump')?.[0]).toEqual([['horizon']])
    expect(w.emitted('accept')?.[0]).toEqual(['short_horizon_equities'])
  })
})

describe('RiskGauge', () => {
  it('shows the score, the band and the two markers', () => {
    const w = mount(RiskGauge, {
      props: { score: 52, tolerance: 60, capacity: 80, band: 'balanced' },
      global,
    })
    expect(w.text()).toContain('52')
    expect(w.text()).toContain('зважений')
    expect(w.findAll('circle')).toHaveLength(3) // two markers + hub
  })
})
