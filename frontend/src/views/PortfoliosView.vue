<script setup lang="ts">
import { IconPlus } from '@tabler/icons-vue'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { errorMessage } from '@/api/errors'
import { portfoliosApi } from '@/api/portfolios'
import type { Portfolio, Valuation } from '@/api/types'
import AppModal from '@/components/AppModal.vue'
import PageHeader from '@/components/PageHeader.vue'
import { useDemo } from '@/composables/useDemo'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate, fmtMoney, fmtPercent } from '@/utils/format'

const store = usePortfolioStore()
const ui = useUiStore()
const { t } = useI18n()
const { isDemo } = useDemo()
const valuations = ref<Record<string, Valuation>>({})
const open = ref(false)
const form = ref({
  name: '',
  kind: 'demo' as Portfolio['kind'],
  description: '',
  target_amount: '',
})
const error = ref<string | null>(null)
async function load() {
  await store.load(true)
  valuations.value = Object.fromEntries(
    await Promise.all(
      store.portfolios.map(async (p) => [p.id, await portfoliosApi.valuation(p.id)] as const),
    ),
  )
}
onMounted(load)
async function create() {
  error.value = null
  try {
    await portfoliosApi.create({
      name: form.value.name,
      kind: form.value.kind,
      description: form.value.description,
      target_amount: form.value.target_amount || null,
    })
    open.value = false
    form.value = { name: '', kind: 'demo', description: '', target_amount: '' }
    ui.toast(t('portfolios.toastCreated'))
    await load()
  } catch (e) {
    error.value = errorMessage(e)
  }
}
const total = computed(() =>
  Object.values(valuations.value).reduce((s, v) => s + Number(v.total_value), 0),
)
const kindCls: Record<Portfolio['kind'], string> = {
  demo: 'b-azure',
  model: 'b-teal',
  imported: 'b-purple',
}
const share = (p: Portfolio) =>
  total.value && valuations.value[p.id]
    ? (Number(valuations.value[p.id].total_value) / total.value) * 100
    : 0
</script>

<template>
  <PageHeader
    :pretitle="t('portfolios.pretitle', { value: fmtMoney(total) })"
    :title="t('portfolios.title')"
    :sub="t('portfolios.sub')"
  >
    <template #actions
      ><button
        type="button"
        class="btn btn-primary"
        :disabled="isDemo"
        :title="isDemo ? t('common.demoReadOnly') : ''"
        @click="open = true"
      >
        <IconPlus class="ic sm" :size="16" />{{ t('portfolios.create') }}
      </button></template
    >
  </PageHeader>
  <div class="grid g-3">
    <div v-for="p in store.portfolios" :key="p.id" class="card">
      <div class="card-h">
        <div class="card-title">{{ p.name }}</div>
        <span class="badge" :class="kindCls[p.kind]">{{ t(`portfolios.kinds.${p.kind}`) }}</span>
      </div>
      <div class="card-b">
        <div class="kpi-row">
          <span class="kpi-val">{{
            fmtMoney(valuations[p.id] ? Number(valuations[p.id].total_value) : null)
          }}</span
          ><span class="trend" :class="(valuations[p.id]?.pnl_pct ?? 0) >= 0 ? 'up' : 'down'">{{
            fmtPercent(valuations[p.id]?.pnl_pct, 1, true)
          }}</span>
        </div>
        <div class="kpi-note">
          {{ valuations[p.id]?.positions.length ?? 0 }} {{ t('portfolios.assets') }} ·
          {{ t('portfolios.profile') }}: {{ p.profile_label ?? t('portfolios.notFilled') }} ·
          {{ t('portfolios.created') }} {{ fmtDate(p.created_at) }}
        </div>
        <template v-if="p.target_amount">
          <div class="progress mt12">
            <i
              :style="{
                width: `${Math.min(100, valuations[p.id] ? (Number(valuations[p.id].total_value) / Number(p.target_amount)) * 100 : 0)}%`,
                background: 'var(--teal)',
              }"
            ></i>
          </div>
          <div class="xs mut mt4">
            {{
              fmtPercent(
                valuations[p.id]
                  ? (Number(valuations[p.id].total_value) / Number(p.target_amount)) * 100
                  : null,
                0,
              )
            }}
            {{ t('portfolios.ofGoal') }} · {{ t('portfolios.goal') }}:
            {{ fmtMoney(Number(p.target_amount))
            }}<span v-if="p.target_date">
              {{ t('portfolios.by') }} {{ fmtDate(p.target_date) }}</span
            >
          </div>
        </template>
        <template v-else>
          <div class="progress mt12">
            <i :style="{ width: `${share(p)}%`, background: 'var(--primary)' }"></i>
          </div>
          <div class="xs mut mt4">{{ fmtPercent(share(p), 0) }} · {{ p.description }}</div>
        </template>
      </div>
      <div class="card-f row-sb">
        <span v-if="p.id === store.selected?.id">{{ t('portfolios.currentlySelected') }}</span
        ><a v-else href="#" @click.prevent="store.select(p.id)">{{ t('common.select') }}</a>
        <RouterLink :to="{ name: 'portfolio' }" @click="store.select(p.id)">{{
          t('common.open')
        }}</RouterLink>
      </div>
    </div>
  </div>
  <AppModal :title="t('portfolios.modalTitle')" :open="open" @close="open = false">
    <form id="new-portfolio" @submit.prevent="create">
      <div class="field">
        <label for="pf-name">{{ t('portfolios.name') }}</label
        ><input id="pf-name" v-model="form.name" required maxlength="120" />
      </div>
      <div class="grid g-2">
        <div class="field">
          <label for="pf-kind">{{ t('portfolios.kind') }}</label
          ><select id="pf-kind" v-model="form.kind">
            <option value="demo">{{ t('portfolios.kindDemo') }}</option>
            <option value="model">{{ t('portfolios.kindModel') }}</option>
          </select>
        </div>
        <div class="field">
          <label for="pf-target">{{ t('portfolios.target') }}</label
          ><input id="pf-target" v-model="form.target_amount" type="number" min="0" step="100" />
        </div>
      </div>
      <div class="field">
        <label for="pf-desc">{{ t('portfolios.description') }}</label
        ><input id="pf-desc" v-model="form.description" maxlength="300" />
      </div>
      <div v-if="error" class="alert warn">
        <div class="sm">{{ error }}</div>
      </div>
    </form>
    <template #footer
      ><button type="button" class="btn" @click="open = false">{{ t('common.cancel') }}</button
      ><button type="submit" form="new-portfolio" class="btn btn-primary">
        {{ t('common.create') }}
      </button></template
    >
  </AppModal>
</template>
