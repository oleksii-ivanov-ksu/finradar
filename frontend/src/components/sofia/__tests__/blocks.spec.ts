import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { createI18n } from 'vue-i18n'

import type { Block, PendingActionBlock } from '@/api/assistant'
import en from '@/i18n/en.json'
import uk from '@/i18n/uk.json'

import BlockPendingAction from '../BlockPendingAction.vue'
import MessageBlocks from '../MessageBlocks.vue'

const i18n = createI18n({ legacy: false, locale: 'en', messages: { en, uk } })
const RouterLink = { props: ['to'], template: '<a><slot /></a>' }
const global = { plugins: [i18n], stubs: { RouterLink, ApexChart: true, apexchart: true } }

function pending(over: Partial<PendingActionBlock['data']> = {}): PendingActionBlock {
  return {
    type: 'pending_action',
    id: 'b1',
    data: {
      action_id: 'a1',
      tool: 'propose_compute_proposal',
      args_hash: 'h1',
      title_key: 'sofia.actions.compute.title',
      risk: 'low',
      status: 'pending',
      expires_at: '2026-09-12T10:30:00Z',
      params: [
        { key: 'tilt', value_code: 'cautious', display: 'enum', was_code: 'moderate' },
        { key: 'drop', value: ['CAT'], display: 'tickers' },
      ],
      preview: { universe_size: 12, estimated_seconds: 20 },
      blockers: [],
      high_risk_ack: false,
      ...over,
    },
  }
}

describe('BlockPendingAction', () => {
  it('renders params and emits confirm with the args hash', async () => {
    const w = mount(BlockPendingAction, { props: { block: pending() }, global })
    expect(w.text()).toContain('cautious')
    expect(w.text()).toContain('was moderate')
    expect(w.text()).toContain('CAT')
    await w.find('button.btn-primary').trigger('click')
    expect(w.emitted('confirm')?.[0]).toEqual(['a1', 'h1', false])
  })

  it('gates a high-risk action behind the acknowledgement checkbox', async () => {
    const w = mount(BlockPendingAction, { props: { block: pending({ risk: 'high' }) }, global })
    const confirm = w.find('button.btn-primary')
    expect(confirm.attributes('disabled')).toBeDefined()
    await w.find('input[type="checkbox"]').setValue(true)
    expect(confirm.attributes('disabled')).toBeUndefined()
  })

  it('shows the state machine: running, executed, cancelled', () => {
    for (const [status, text] of [
      ['running', en.sofia.actions.running],
      ['executed', en.sofia.actions.done],
      ['cancelled', en.sofia.actions.status.cancelled],
    ] as const) {
      const w = mount(BlockPendingAction, { props: { block: pending({ status }) }, global })
      expect(w.text()).toContain(text)
      expect(w.find('button.btn-primary').exists()).toBe(false)
    }
  })

  it('disables the card when blockers are present', () => {
    const w = mount(BlockPendingAction, {
      props: { block: pending({ blockers: [{ code: 'proposal_stale', params: {} }] }) },
      global,
    })
    expect(w.find('button.btn-primary').exists()).toBe(false)
    expect(w.text()).toContain(en.sofia.notices.proposal_stale)
  })
})

describe('MessageBlocks', () => {
  it('renders known blocks, skips unknown ones and forwards quick replies', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const blocks = [
      { type: 'text', id: 'b1', data: { markdown: 'Hello **there**' } },
      { type: 'mystery', id: 'b2', data: {} },
      { type: 'notice', id: 'b3', data: { level: 'warn', code: 'budget_exceeded', params: {} } },
      {
        type: 'quick_replies',
        id: 'b4',
        data: { items: [{ label: 'ADBE', send: 'Explain ADBE' }] },
      },
    ] as unknown as Block[]
    const w = mount(MessageBlocks, { props: { blocks }, global })
    expect(w.html()).toContain('<b>there</b>')
    expect(w.text()).toContain(en.sofia.notices.budget_exceeded)
    expect(warn).toHaveBeenCalledWith('[sofia] unknown block type', 'mystery')
    await w.find('.chips button').trigger('click')
    expect(w.emitted('send')?.[0]).toEqual(['Explain ADBE'])
    warn.mockRestore()
  })
})
