<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { authApi } from '@/api/auth'
import { errorMessage } from '@/api/errors'
import type { ProfileVersion, Question } from '@/api/types'
import AppModal from '@/components/AppModal.vue'
import PageHeader from '@/components/PageHeader.vue'
import { useAuthStore } from '@/stores/auth'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { marketApi } from '@/api/market'
import type { MacroResponse, TreasuryResponse } from '@/api/types'
import InfoTip from '@/components/InfoTip.vue'
import { fmtDate, fmtPercent } from '@/utils/format'

const ui = useUiStore()
const store = usePortfolioStore()
const auth = useAuthStore()
const { t, locale } = useI18n()
const profile = ref<ProfileVersion | null>(null)
const versions = ref<ProfileVersion[]>([])
const questions = ref<Question[]>([])
const open = ref(false)
const step = ref(0)
const answers = ref<Record<string, string | string[]>>({})
const preview = ref<Awaited<ReturnType<typeof authApi.previewProfile>> | null>(null)
const error = ref<string | null>(null)
async function load() {
  try {
    profile.value = await authApi.profile()
  } catch {
    profile.value = null
  }
  versions.value = await authApi.profileVersions()
  try {
    ;[premium.value, rates.value] = await Promise.all([
      marketApi.macro(['federalFunds'], 30),
      marketApi.treasury(30),
    ])
  } catch {
    /* market context is optional here */
  }
}
const premium = ref<MacroResponse | null>(null)
const rates = ref<TreasuryResponse | null>(null)
onMounted(load)
watch(locale, load)
async function start() {
  questions.value = await authApi.questionnaire()
  answers.value = Object.fromEntries(questions.value.map((q) => [q.key, q.multiple ? [] : '']))
  step.value = 0
  preview.value = null
  error.value = null
  open.value = true
}
const current = computed(() => questions.value[step.value])
const answered = computed(
  () => current.value && (current.value.multiple || answers.value[current.value.key]),
)
function toggleMulti(value: string) {
  const arr = answers.value[current.value.key] as string[]
  answers.value[current.value.key] = arr.includes(value)
    ? arr.filter((x) => x !== value)
    : [...arr, value]
}
async function next() {
  if (step.value < questions.value.length - 1) {
    step.value++
    return
  }
  try {
    preview.value = await authApi.previewProfile(answers.value)
    step.value++
  } catch (e) {
    error.value = errorMessage(e)
  }
}
async function confirm() {
  try {
    profile.value = await authApi.submitProfile(answers.value)
    open.value = false
    ui.toast(t('riskProfile.toastSaved'))
    store.invalidate()
    await load()
  } catch (e) {
    error.value = errorMessage(e)
  }
}
async function setConsent(event: Event) {
  const value = (event.target as HTMLInputElement).checked
  auth.user = await authApi.updateMe({ research_consent: value })
  ui.toast(t(value ? 'riskProfile.consentOn' : 'riskProfile.consentOff'), 'info')
}
</script>

<template>
  <PageHeader
    :pretitle="t('riskProfile.pretitle')"
    :title="t('riskProfile.title')"
    :sub="t('riskProfile.sub')"
  >
    <template #actions
      ><button type="button" class="btn" @click="start">
        {{ profile ? t('riskProfile.redo') : t('riskProfile.fill') }}
      </button></template
    >
  </PageHeader>
  <div v-if="!profile" class="card">
    <div class="card-h">
      <div class="card-title">{{ t('riskProfile.notFilledTitle') }}</div>
    </div>
    <div class="card-b sm mut">{{ t('riskProfile.notFilledText') }}</div>
  </div>
  <div v-else class="grid g-2">
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('riskProfile.yourProfile', { label: profile.label }) }}</div>
        <span class="badge b-azure">{{ profile.score }} / 100</span>
      </div>
      <div class="card-b">
        <div class="row-sb sm">
          <span class="mut">{{ t('riskProfile.goal') }}</span
          ><b>{{ t(`riskProfile.goals.${profile.goal}`) }}</b>
        </div>
        <div class="row-sb sm mt8">
          <span class="mut">{{ t('riskProfile.horizon') }}</span
          ><b>≈ {{ profile.horizon_years }} {{ t('riskProfile.years') }}</b>
        </div>
        <div class="row-sb sm mt8">
          <span class="mut">{{ t('riskProfile.drawdown') }}</span
          ><b>{{ t(`riskProfile.drawdowns.${profile.drawdown_reaction}`) }}</b>
        </div>
        <div class="row-sb sm mt8">
          <span class="mut">{{ t('riskProfile.excluded') }}</span
          ><b>{{ profile.excluded_sectors.join(', ') || t('riskProfile.none') }}</b>
        </div>
        <div class="row-sb sm mt8">
          <span class="mut">{{ t('riskProfile.cap') }}</span
          ><b>{{ Math.round(Number(profile.max_position_weight) * 100) }}%</b>
        </div>
      </div>
      <div class="card-f">
        {{
          t('riskProfile.version', {
            v: profile.version,
            date: fmtDate(profile.created_at),
            n: Math.max(0, versions.length - 1),
          })
        }}
      </div>
    </div>
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('riskProfile.howAffects') }}</div>
      </div>
      <div class="card-b" style="padding: 0">
        <table class="tbl">
          <thead>
            <tr>
              <th>{{ t('riskProfile.field') }}</th>
              <th>{{ t('riskProfile.value') }}</th>
              <th>{{ t('riskProfile.param') }}</th>
            </tr>
          </thead>
          <tr v-for="row in profile.explanation" :key="row.field">
            <td>{{ row.field }}</td>
            <td>{{ row.value }}</td>
            <td class="mut">{{ row.effect }}</td>
          </tr>
        </table>
      </div>
      <div class="card-f">{{ t('riskProfile.howFooter') }}</div>
    </div>
  </div>
  <div class="card mt16">
    <div class="card-h">
      <div class="card-title">
        {{ t('riskProfile.marketInputs') }}<InfoTip :text="t('riskProfile.tips.marketInputs')" />
      </div>
      <span class="xs mut">{{ t('riskProfile.marketInputsSub') }}</span>
    </div>
    <div class="card-b grid g-3" style="gap: 16px">
      <div>
        <div class="subheader">{{ t('riskProfile.riskFreeIn') }}</div>
        <div class="kpi-row">
          <span class="kpi-val">{{
            rates?.risk_free ? fmtPercent(rates.risk_free.rate_pct, 2) : '—'
          }}</span>
        </div>
        <div class="kpi-note">
          {{
            t('riskProfile.riskFreeNote', {
              date: rates?.risk_free ? fmtDate(rates.risk_free.date) : '—',
            })
          }}
        </div>
      </div>
      <div>
        <div class="subheader">{{ t('riskProfile.premiumIn') }}</div>
        <div class="kpi-row">
          <span class="kpi-val">{{
            premium?.risk_premium?.total_equity_risk_premium != null
              ? fmtPercent(premium.risk_premium.total_equity_risk_premium, 2)
              : '—'
          }}</span>
        </div>
        <div class="kpi-note">{{ t('riskProfile.premiumNote') }}</div>
      </div>
      <div>
        <div class="subheader">{{ t('riskProfile.priorIn') }}</div>
        <div class="sm mt4">{{ t('riskProfile.priorText') }}</div>
      </div>
    </div>
  </div>
  <div class="card mt16">
    <div class="card-b row" style="flex-wrap: wrap; gap: 12px">
      <label class="row sm" style="gap: 8px"
        ><input
          type="checkbox"
          :checked="auth.user?.research_consent ?? false"
          @change="setConsent"
        />{{ t('riskProfile.consent') }}</label
      >
      <span class="xs mut">{{ t('riskProfile.consentNote') }}</span>
    </div>
  </div>

  <AppModal
    :title="
      preview
        ? t('riskProfile.understood')
        : t('riskProfile.question', { i: step + 1, n: questions.length })
    "
    :open="open"
    @close="open = false"
  >
    <div v-if="!preview && current">
      <div class="progress" style="margin-bottom: 12px">
        <i
          :style="{
            width: `${((step + 1) / questions.length) * 100}%`,
            background: 'var(--primary)',
          }"
        ></i>
      </div>
      <div class="card-title" style="margin-bottom: 10px">{{ current.question }}</div>
      <div style="display: flex; flex-direction: column; gap: 6px">
        <label
          v-for="o in current.options"
          :key="o.value"
          class="row sm"
          style="
            gap: 8px;
            padding: 8px 10px;
            border: 1px solid var(--border);
            border-radius: 6px;
            cursor: pointer;
          "
        >
          <input
            v-if="current.multiple"
            type="checkbox"
            :checked="(answers[current.key] as string[]).includes(o.value)"
            @change="toggleMulti(o.value)"
          />
          <input
            v-else
            v-model="answers[current.key]"
            type="radio"
            :name="current.key"
            :value="o.value"
          />
          <span>{{ o.label }}</span>
        </label>
      </div>
    </div>
    <div v-else-if="preview">
      <div class="sm">
        {{ t('riskProfile.profileIs') }} <b>{{ preview.label }}</b> ({{ preview.score }} / 100).
        {{ t('riskProfile.checkText') }}
      </div>
      <table class="tbl mt8">
        <tr v-for="row in preview.explanation" :key="row.field">
          <td>{{ row.field }}</td>
          <td>{{ row.value }}</td>
          <td class="mut">{{ row.effect }}</td>
        </tr>
      </table>
    </div>
    <div v-if="error" class="alert warn mt8">
      <div class="sm">{{ error }}</div>
    </div>
    <template #footer>
      <button
        v-if="step > 0"
        type="button"
        class="btn"
        @click="preview ? ((preview = null), step--) : step--"
      >
        {{ t('common.back') }}
      </button>
      <button
        v-if="!preview"
        type="button"
        class="btn btn-primary"
        :disabled="!answered"
        @click="next"
      >
        {{ step === questions.length - 1 ? t('riskProfile.showResult') : t('common.next') }}
      </button>
      <button v-else type="button" class="btn btn-primary" @click="confirm">
        {{ t('common.confirm') }}
      </button>
    </template>
  </AppModal>
</template>
