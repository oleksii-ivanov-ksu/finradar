<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { errorMessage } from '@/api/errors'
import { portfoliosApi } from '@/api/portfolios'
import type { Portfolio, Valuation } from '@/api/types'
import AppModal from '@/components/AppModal.vue'
import PageHeader from '@/components/PageHeader.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate, fmtMoney, fmtPercent } from '@/utils/format'

const store = usePortfolioStore()
const ui = useUiStore()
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
  const entries = await Promise.all(
    store.portfolios.map(async (p) => [p.id, await portfoliosApi.valuation(p.id)] as const),
  )
  valuations.value = Object.fromEntries(entries)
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
    ui.toast('Портфель створено.')
    await load()
  } catch (e) {
    error.value = errorMessage(e)
  }
}
const total = () => Object.values(valuations.value).reduce((s, v) => s + Number(v.total_value), 0)
const kindLabel: Record<Portfolio['kind'], string> = {
  demo: 'демо',
  model: 'цільовий',
  imported: 'імпортований',
}
</script>

<template>
  <PageHeader :pretitle="`Сукупні активи: ${fmtMoney(total())}`" title="Мої портфелі">
    <template #actions
      ><button type="button" class="btn btn-primary" @click="open = true">
        Створити портфель
      </button></template
    >
  </PageHeader>
  <p class="text-secondary">
    Кожен портфель має власний профіль ризику та мандат. Обраний портфель визначає дані на сторінках
    «Портфель», «Операції» й «Календар».
  </p>
  <div class="row row-cards">
    <div v-for="p in store.portfolios" :key="p.id" class="col-md-6 col-lg-4">
      <div class="card h-100" :class="{ 'border-primary': p.id === store.selected?.id }">
        <div class="card-body">
          <div class="d-flex justify-content-between align-items-start">
            <h3 class="card-title mb-1">{{ p.name }}</h3>
            <span class="badge bg-secondary-lt text-secondary">{{ kindLabel[p.kind] }}</span>
          </div>
          <div class="h2 num mb-0">
            {{ fmtMoney(valuations[p.id] ? Number(valuations[p.id].total_value) : null) }}
          </div>
          <div
            class="small"
            :class="(valuations[p.id]?.pnl_pct ?? 0) >= 0 ? 'text-green' : 'text-red'"
          >
            {{ fmtPercent(valuations[p.id]?.pnl_pct, 1, true) }}
          </div>
          <div class="text-secondary small mt-2">
            {{ valuations[p.id]?.positions.length ?? 0 }} активів · профіль:
            {{ p.profile_label ?? 'не заповнено' }} · створено {{ fmtDate(p.created_at) }}
          </div>
          <p v-if="p.description" class="text-secondary small mb-0 mt-1">{{ p.description }}</p>
          <div v-if="p.target_amount" class="mt-2">
            <div class="d-flex justify-content-between small">
              <span
                >Мета: {{ fmtMoney(Number(p.target_amount))
                }}<span v-if="p.target_date"> до {{ fmtDate(p.target_date) }}</span></span
              ><span class="num">{{
                fmtPercent(
                  valuations[p.id]
                    ? (Number(valuations[p.id].total_value) / Number(p.target_amount)) * 100
                    : null,
                  0,
                )
              }}</span>
            </div>
            <div class="progress progress-sm">
              <div
                class="progress-bar"
                :style="{
                  width: `${Math.min(100, valuations[p.id] ? (Number(valuations[p.id].total_value) / Number(p.target_amount)) * 100 : 0)}%`,
                }"
              />
            </div>
          </div>
        </div>
        <div class="card-footer d-flex justify-content-between align-items-center">
          <span v-if="p.id === store.selected?.id" class="text-primary small">Обраний зараз</span>
          <button v-else type="button" class="btn btn-sm" @click="store.select(p.id)">
            Обрати
          </button>
          <RouterLink
            :to="{ name: 'portfolio' }"
            class="btn btn-sm btn-link"
            @click="store.select(p.id)"
            >Відкрити →</RouterLink
          >
        </div>
      </div>
    </div>
  </div>

  <AppModal title="Новий портфель" :open="open" @close="open = false">
    <form id="new-portfolio" @submit.prevent="create">
      <div class="mb-3">
        <label class="form-label" for="pf-name">Назва</label
        ><input id="pf-name" v-model="form.name" class="form-control" required maxlength="120" />
      </div>
      <div class="mb-3">
        <label class="form-label" for="pf-kind">Тип</label
        ><select id="pf-kind" v-model="form.kind" class="form-select">
          <option value="demo">Демо (віртуальний капітал)</option>
          <option value="model">Цільовий (з метою)</option>
        </select>
      </div>
      <div class="mb-3">
        <label class="form-label" for="pf-target">Мета, $ (необов’язково)</label
        ><input
          id="pf-target"
          v-model="form.target_amount"
          type="number"
          min="0"
          step="100"
          class="form-control"
        />
      </div>
      <div class="mb-3">
        <label class="form-label" for="pf-desc">Опис</label
        ><input id="pf-desc" v-model="form.description" class="form-control" maxlength="300" />
      </div>
      <div v-if="error" class="alert alert-danger" role="alert">{{ error }}</div>
    </form>
    <template #footer>
      <button type="button" class="btn" @click="open = false">Скасувати</button>
      <button type="submit" form="new-portfolio" class="btn btn-primary">Створити</button>
    </template>
  </AppModal>
</template>
