<script setup lang="ts">
import { IconX } from '@tabler/icons-vue'
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'

import { marketApi } from '@/api/market'
import type { Instrument, QuestionnaireItem } from '@/api/types'

/**
 * One questionnaire item. Kinds: single (radio cards, keys 1–9), multi (checkbox cards),
 * scale (row of buttons), amount (number input), date, tickers (universe picker).
 * Labels for dynamic options (sectors, industries) are translated when a key exists.
 */
const props = defineProps<{
  item: QuestionnaireItem
  modelValue: string | string[] | undefined
  recommended?: string | null
  index?: number
}>()
const emit = defineEmits<{ 'update:modelValue': [value: string | string[]] }>()
const { t, te } = useI18n()

const listValue = computed(() => (Array.isArray(props.modelValue) ? props.modelValue : []))
const single = computed(() => (Array.isArray(props.modelValue) ? '' : (props.modelValue ?? '')))
function pick(value: string) {
  emit('update:modelValue', value)
}
function toggle(value: string) {
  const current = listValue.value
  if (value === 'none') {
    emit('update:modelValue', current.includes('none') ? [] : ['none'])
    return
  }
  const next = current.includes(value)
    ? current.filter((x) => x !== value)
    : [...current.filter((x) => x !== 'none'), value]
  emit('update:modelValue', next)
}
function optionLabel(value: string, label: string) {
  if (props.item.key === 'excluded_sectors') {
    const key = `sectors.${value}`
    return te(key) ? t(key) : label
  }
  if (props.item.key === 'excluded_industries') {
    const key = `industries.${value}`
    return te(key) ? t(key) : label
  }
  return label
}
function onKey(event: KeyboardEvent) {
  if (props.item.kind !== 'single' && props.item.kind !== 'scale') return
  const n = Number(event.key)
  if (!n || n > props.item.options.length) return
  const target = event.target as HTMLElement | null
  if (target && ['INPUT', 'TEXTAREA'].includes(target.tagName)) return
  pick(props.item.options[n - 1].value)
}

// --- tickers picker (universe loaded once per card) ---
const universe = ref<Instrument[]>([])
const query = ref('')
onMounted(async () => {
  if (props.item.kind !== 'tickers') return
  try {
    universe.value = (await marketApi.instruments({ scope: 'tracked', page_size: 500 })).results
  } catch {
    universe.value = []
  }
})
const matches = computed(() => {
  const q = query.value.trim().toLowerCase()
  if (!q) return []
  return universe.value
    .filter(
      (i) =>
        !listValue.value.includes(i.ticker) &&
        (i.ticker.toLowerCase().includes(q) || i.name.toLowerCase().includes(q)),
    )
    .slice(0, 6)
})
function addTicker(ticker: string) {
  emit('update:modelValue', [...listValue.value, ticker])
  query.value = ''
}
function removeTicker(ticker: string) {
  emit(
    'update:modelValue',
    listValue.value.filter((x) => x !== ticker),
  )
}
const nameOf = (ticker: string) => universe.value.find((i) => i.ticker === ticker)?.name ?? ''
</script>

<template>
  <fieldset class="qcard" @keydown="onKey">
    <legend class="qcard-q">
      <span v-if="index" class="qcard-n">{{ index }}</span
      >{{ item.question }}
      <span v-if="item.optional" class="xs mut"> · {{ t('riskProfile.wizard.optional') }}</span>
      <span v-if="item.quiz" class="badge b-gray" style="margin-left: 6px">{{
        t('riskProfile.wizard.quiz')
      }}</span>
    </legend>

    <div v-if="item.kind === 'single'" class="q-options">
      <label
        v-for="(o, i) in item.options"
        :key="o.value"
        class="q-opt"
        :class="{ on: single === o.value }"
      >
        <input
          type="radio"
          :name="item.key"
          :value="o.value"
          :checked="single === o.value"
          @change="pick(o.value)"
        />
        <span class="q-key">{{ i + 1 }}</span>
        <span class="q-text">{{ optionLabel(o.value, o.label) }}</span>
        <span v-if="recommended === o.value" class="badge b-azure">{{
          t('riskProfile.wizard.recommended')
        }}</span>
      </label>
    </div>

    <div v-else-if="item.kind === 'multi'" class="q-options">
      <label
        v-for="o in item.options"
        :key="o.value"
        class="q-opt"
        :class="{ on: listValue.includes(o.value) }"
      >
        <input
          type="checkbox"
          :value="o.value"
          :checked="listValue.includes(o.value)"
          @change="toggle(o.value)"
        />
        <span class="q-text">{{ optionLabel(o.value, o.label) }}</span>
        <span v-if="o.count != null" class="xs mut">{{
          t('riskProfile.wizard.companies', { n: o.count })
        }}</span>
      </label>
      <div v-if="!item.options.length" class="empty">{{ t('common.noData') }}</div>
    </div>

    <div v-else-if="item.kind === 'scale'" class="q-scale" role="radiogroup">
      <button
        v-for="o in item.options"
        :key="o.value"
        type="button"
        class="btn"
        :class="{ 'btn-primary': single === o.value }"
        role="radio"
        :aria-checked="single === o.value"
        :title="o.label"
        @click="pick(o.value)"
      >
        {{ o.value }}
      </button>
      <div class="q-scale-ends xs mut">
        <span>{{ item.options[0]?.label }}</span
        ><span>{{ item.options.at(-1)?.label }}</span>
      </div>
    </div>

    <div v-else-if="item.kind === 'amount'" class="q-amount">
      <span class="q-prefix">$</span>
      <input
        class="input"
        type="number"
        min="0"
        step="100"
        inputmode="decimal"
        :value="single"
        :placeholder="t('riskProfile.wizard.amountPlaceholder')"
        @input="pick(($event.target as HTMLInputElement).value)"
      />
    </div>

    <div v-else-if="item.kind === 'date'" class="q-amount">
      <input
        class="input"
        type="date"
        :value="single"
        :min="new Date().toISOString().slice(0, 10)"
        @input="pick(($event.target as HTMLInputElement).value)"
      />
    </div>

    <div v-else-if="item.kind === 'tickers'" class="q-tickers">
      <div class="chips" v-if="listValue.length">
        <span v-for="tk in listValue" :key="tk" class="chip">
          <b>{{ tk }}</b> <small class="mut">{{ nameOf(tk) }}</small>
          <button
            type="button"
            class="chip-x"
            :aria-label="t('common.remove')"
            @click="removeTicker(tk)"
          >
            <IconX :size="12" />
          </button>
        </span>
      </div>
      <input
        v-model="query"
        class="input"
        type="search"
        :placeholder="t('riskProfile.wizard.tickerPlaceholder')"
        :aria-label="item.question"
      />
      <div v-if="matches.length" class="q-matches">
        <button
          v-for="m in matches"
          :key="m.ticker"
          type="button"
          class="q-match"
          @click="addTicker(m.ticker)"
        >
          <b class="tick">{{ m.ticker }}</b> <span>{{ m.name }}</span
          ><small class="mut"> · {{ m.sector }}</small>
        </button>
      </div>
    </div>
  </fieldset>
</template>
