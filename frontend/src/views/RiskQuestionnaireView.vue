<script setup lang="ts">
import { IconArrowLeft, IconArrowRight, IconCheck, IconDeviceFloppy } from '@tabler/icons-vue'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'

import { authApi } from '@/api/auth'
import { errorMessage } from '@/api/errors'
import type {
  Answers,
  Outcomes,
  ProfilePreview,
  Questionnaire,
  QuestionnaireBlock,
  QuestionnaireItem,
} from '@/api/types'
import PageHeader from '@/components/PageHeader.vue'
import OutcomesChart from '@/components/profile/OutcomesChart.vue'
import QuestionCard from '@/components/profile/QuestionCard.vue'
import ReviewCard from '@/components/profile/ReviewCard.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtPercent } from '@/utils/format'

/**
 * Full-page questionnaire: intro → six blocks (with the experience-sampling step after
 * «attitude») → review («ось як я вас зрозуміла») → save. Answers autosave to a server
 * draft; `?block=` opens one block for editing, `?prefill=1` starts from the current answers,
 * `?fresh=1` starts empty and discards the draft.
 */
type Step = 'intro' | 'sample' | 'review' | string
const SAMPLE_AFTER = 'tolerance'
const RANGES: Record<string, [number, number]> = {
  r1: [-2, 6],
  r2: [-8, 12],
  r3: [-15, 20],
  r4: [-25, 30],
  r5: [-40, 45],
}
const SAMPLE_AMOUNT = 10_000

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const ui = useUiStore()
const store = usePortfolioStore()

const questionnaire = ref<Questionnaire | null>(null)
const answers = ref<Answers>({})
const step = ref<Step>('intro')
const preview = ref<ProfilePreview | null>(null)
const accepted = ref<string[]>([])
const outcomes = ref<Outcomes | null>(null)
const outcomesLoading = ref(false)
const error = ref<string | null>(null)
const saving = ref(false)
const draftState = ref<'idle' | 'saving' | 'saved'>('idle')
const loading = ref(true)

const blocks = computed(() => questionnaire.value?.blocks ?? [])
const steps = computed<Step[]>(() => {
  const out: Step[] = ['intro']
  for (const b of blocks.value) {
    out.push(b.key)
    if (b.key === SAMPLE_AFTER) out.push('sample')
  }
  out.push('review')
  return out
})
const stepIndex = computed(() => steps.value.indexOf(step.value))
const progress = computed(() =>
  steps.value.length > 1 ? (stepIndex.value / (steps.value.length - 1)) * 100 : 0,
)
const currentBlock = computed<QuestionnaireBlock | null>(
  () => blocks.value.find((b) => b.key === step.value) ?? null,
)
function visible(item: QuestionnaireItem): boolean {
  if (!item.show_if) return true
  return Object.entries(item.show_if).every(([key, allowed]) =>
    allowed.includes(String(answers.value[key] ?? '')),
  )
}
const visibleItems = computed(() => currentBlock.value?.items.filter(visible) ?? [])
function answered(item: QuestionnaireItem): boolean {
  const v = answers.value[item.key]
  return Array.isArray(v) ? v.length > 0 : v != null && v !== ''
}
const blockComplete = computed(() => visibleItems.value.every((i) => i.optional || answered(i)))
const canProceed = computed(() => {
  if (step.value === 'intro') return true
  if (step.value === 'sample') return !!answers.value.range_choice
  if (step.value === 'review') return false
  return blockComplete.value
})
const blockDone = (key: string) => {
  const block = blocks.value.find((b) => b.key === key)
  return !!block && block.items.filter(visible).every((i) => i.optional || answered(i))
}
const recommendedFor = (item: QuestionnaireItem): string | null => {
  if (!item.default_from || !preview.value) return null
  if (item.default_from === 'cap') return Number(preview.value.defaults.cap).toFixed(2)
  if (item.default_from === 'sector') return Number(preview.value.defaults.sector).toFixed(2)
  const cash = Number(preview.value.min_cash_weight)
  return cash === 0 ? '0' : cash.toFixed(2)
}
const selectedRange = computed(() => RANGES[String(answers.value.range_choice ?? '')] ?? null)
const blockingFlags = computed(() =>
  (preview.value?.flags ?? []).filter(
    (f) => f.severity === 'block' && !accepted.value.includes(f.code),
  ),
)

// ---- draft autosave -------------------------------------------------------------------
let timer: ReturnType<typeof setTimeout> | null = null
watch(
  answers,
  () => {
    if (step.value === 'intro' || loading.value) return
    draftState.value = 'saving'
    if (timer) clearTimeout(timer)
    timer = setTimeout(async () => {
      try {
        await authApi.putDraft(answers.value, String(step.value))
        draftState.value = 'saved'
      } catch {
        draftState.value = 'idle'
      }
    }, 800)
  },
  { deep: true },
)
onBeforeUnmount(() => timer && clearTimeout(timer))

// ---- navigation -------------------------------------------------------------------------
async function refreshPreview() {
  try {
    preview.value = await authApi.previewProfile(answers.value)
  } catch (e) {
    error.value = errorMessage(e)
  }
}
async function loadOutcomes() {
  if (!preview.value) return
  outcomesLoading.value = true
  try {
    outcomes.value = await authApi.profileOutcomes({
      cap: Number(preview.value.defaults.cap),
      sector_cap: Number(preview.value.defaults.sector),
    })
  } catch {
    outcomes.value = null
  } finally {
    outcomesLoading.value = false
  }
}
function prefillDefaults() {
  if (!preview.value) return
  const p = preview.value
  if (!answers.value.max_position) answers.value.max_position = Number(p.defaults.cap).toFixed(2)
  if (!answers.value.max_sector) answers.value.max_sector = Number(p.defaults.sector).toFixed(2)
  if (!answers.value.min_cash) {
    const cash = Number(p.min_cash_weight)
    answers.value.min_cash = cash === 0 ? '0' : cash.toFixed(2)
  }
}
async function go(target: Step) {
  error.value = null
  step.value = target
  window.scrollTo({ top: 0, behavior: 'smooth' })
  if (target === 'sample') {
    await refreshPreview()
    await loadOutcomes()
  } else if (target === 'constraints') {
    await refreshPreview()
    prefillDefaults()
  } else if (target === 'review') {
    await refreshPreview()
  }
}
async function next() {
  const i = stepIndex.value
  if (i < steps.value.length - 1) await go(steps.value[i + 1])
}
async function back() {
  const i = stepIndex.value
  if (i > 0) await go(steps.value[i - 1])
}
function jumpTo(keys: string[]) {
  const key = keys[0]
  const block = blocks.value.find((b) => b.items.some((i) => i.key === key))
  if (block) go(block.key)
}
function accept(code: string) {
  if (!accepted.value.includes(code)) accepted.value.push(code)
}
async function submit() {
  saving.value = true
  error.value = null
  try {
    await authApi.submitProfile(answers.value, accepted.value)
    store.invalidate()
    ui.toast(t('riskProfile.toastSaved'))
    router.push({ name: 'risk-profile' })
  } catch (e) {
    error.value = errorMessage(e)
    await refreshPreview()
  } finally {
    saving.value = false
  }
}
async function saveAndExit() {
  try {
    await authApi.putDraft(answers.value, String(step.value))
  } catch {
    /* the draft is a convenience */
  }
  router.push({ name: 'risk-profile' })
}

onMounted(async () => {
  try {
    questionnaire.value = await authApi.questionnaire()
    const wantedBlock = typeof route.query.block === 'string' ? route.query.block : ''
    // «Пройти заново» starts empty and drops any draft; «Змінити обмеження» prefills.
    const fresh = route.query.fresh === '1'
    if (fresh) await authApi.deleteDraft().catch(() => undefined)
    const draft = fresh ? null : await authApi.getDraft()
    if (route.query.prefill === '1') {
      try {
        const current = await authApi.profile()
        if (current.questionnaire_version === '2.0') answers.value = { ...current.answers }
      } catch {
        /* no profile yet */
      }
    } else if (draft) {
      answers.value = { ...draft.answers }
    }
    loading.value = false
    if (wantedBlock && blocks.value.some((b) => b.key === wantedBlock)) await go(wantedBlock)
    else if (draft && !route.query.prefill && draft.block && steps.value.includes(draft.block)) {
      await go(draft.block)
    }
  } catch (e) {
    error.value = errorMessage(e)
    loading.value = false
  }
})
</script>

<template>
  <PageHeader :pretitle="t('riskProfile.pretitle')" :title="t('riskProfile.wizard.title')">
    <template #actions>
      <span v-if="draftState === 'saved'" class="xs mut">{{
        t('riskProfile.wizard.draftSaved')
      }}</span>
      <button type="button" class="btn" @click="saveAndExit">
        <IconDeviceFloppy class="ic sm" :size="16" />{{ t('riskProfile.wizard.saveExit') }}
      </button>
    </template>
  </PageHeader>

  <div class="wizard-steps" role="tablist">
    <button
      v-for="(b, i) in blocks"
      :key="b.key"
      type="button"
      role="tab"
      class="wizard-step"
      :class="{ on: step === b.key, done: blockDone(b.key) }"
      :aria-selected="step === b.key"
      :disabled="loading"
      @click="go(b.key)"
    >
      <span class="wizard-n">{{ i + 1 }}</span
      >{{ b.title }}
    </button>
    <button
      type="button"
      role="tab"
      class="wizard-step"
      :class="{ on: step === 'review' }"
      :disabled="loading"
      @click="go('review')"
    >
      <span class="wizard-n"><IconCheck :size="12" /></span>{{ t('riskProfile.wizard.review') }}
    </button>
  </div>
  <div class="progress" style="margin: 8px 0 16px">
    <i :style="{ width: `${progress}%`, background: 'var(--primary)' }"></i>
  </div>

  <div v-if="loading" class="card">
    <div class="card-b mut sm" aria-busy="true">{{ t('common.loading') }}</div>
  </div>

  <template v-else>
    <!-- intro -->
    <div v-if="step === 'intro'" class="card wizard-body">
      <div class="card-b">
        <h3 class="card-title">{{ t('riskProfile.wizard.introTitle') }}</h3>
        <p class="sm mt8">{{ t('riskProfile.wizard.introText') }}</p>
        <ul class="sm wizard-list">
          <li v-for="b in blocks" :key="b.key">
            {{ b.title }} — {{ t(`riskProfile.blocks.${b.key}`) }}
          </li>
        </ul>
        <p class="xs mut">{{ t('riskProfile.wizard.introNote') }}</p>
      </div>
    </div>

    <!-- one block -->
    <div v-else-if="currentBlock" class="card wizard-body">
      <div class="card-h">
        <div class="card-title">{{ currentBlock.title }}</div>
        <span class="xs mut">{{ t(`riskProfile.blocks.${currentBlock.key}`) }}</span>
      </div>
      <div class="card-b">
        <QuestionCard
          v-for="(item, i) in visibleItems"
          :key="item.key"
          v-model="answers[item.key]"
          :item="item"
          :index="i + 1"
          :recommended="recommendedFor(item)"
        />
        <div v-if="currentBlock.key === 'constraints' && preview" class="alert info mt8">
          <div class="sm">
            {{
              t('riskProfile.wizard.defaultsNote', {
                band: t(`riskProfile.bands.${preview.band}`),
                cap: fmtPercent(Number(preview.defaults.cap) * 100, 0),
                sector: fmtPercent(Number(preview.defaults.sector) * 100, 0),
              })
            }}
          </div>
        </div>
      </div>
    </div>

    <!-- experience sampling -->
    <div v-else-if="step === 'sample'" class="card wizard-body">
      <div class="card-h">
        <div class="card-title">{{ t('riskProfile.wizard.sampleTitle') }}</div>
        <span v-if="preview" class="badge b-azure">{{
          t(`riskProfile.bands.${preview.band}`)
        }}</span>
      </div>
      <div class="card-b">
        <p class="sm">{{ t('riskProfile.wizard.sampleText') }}</p>
        <div class="q-options q-ranges">
          <label
            v-for="(r, key) in RANGES"
            :key="key"
            class="q-opt"
            :class="{ on: answers.range_choice === key }"
          >
            <input
              type="radio"
              name="range_choice"
              :value="key"
              :checked="answers.range_choice === key"
              @change="answers.range_choice = key"
            />
            <span class="q-text"
              >{{ fmtPercent(r[0], 0, true) }} … {{ fmtPercent(r[1], 0, true) }}
              <small class="mut">
                (−${{ ((-r[0] / 100) * SAMPLE_AMOUNT).toLocaleString() }} … +${{
                  ((r[1] / 100) * SAMPLE_AMOUNT).toLocaleString()
                }})</small
              ></span
            >
          </label>
        </div>
        <OutcomesChart
          :outcomes="outcomes"
          :loading="outcomesLoading"
          :amount="SAMPLE_AMOUNT"
          :amount-source="t('riskProfile.outcomes.sampleAmount')"
          :range="selectedRange"
        />
      </div>
    </div>

    <!-- review -->
    <div v-else-if="step === 'review'">
      <div v-if="!preview" class="card">
        <div class="card-b mut sm">{{ t('common.loading') }}</div>
      </div>
      <template v-else>
        <div v-if="preview.missing.length" class="alert warn" style="margin-bottom: 12px">
          <div class="sm">
            <b>{{ t('riskProfile.wizard.missingTitle') }}</b>
            <ul class="wizard-list">
              <li v-for="m in preview.missing" :key="m">{{ m }}</li>
            </ul>
          </div>
        </div>
        <ReviewCard
          :preview="preview"
          :answers="answers"
          :accepted="accepted"
          @jump="jumpTo"
          @accept="accept"
        />
      </template>
    </div>

    <div v-if="error" class="alert warn mt8">
      <div class="sm">{{ error }}</div>
    </div>

    <div class="wizard-nav">
      <button type="button" class="btn" :disabled="stepIndex === 0" @click="back">
        <IconArrowLeft class="ic sm" :size="16" />{{ t('common.back') }}
      </button>
      <button
        v-if="step !== 'review'"
        type="button"
        class="btn btn-primary"
        :disabled="!canProceed"
        @click="next"
      >
        {{ step === 'intro' ? t('riskProfile.wizard.start') : t('common.next')
        }}<IconArrowRight class="ic sm" :size="16" />
      </button>
      <button
        v-else
        type="button"
        class="btn btn-primary"
        :disabled="saving || !preview || preview.missing.length > 0 || blockingFlags.length > 0"
        @click="submit"
      >
        <IconCheck class="ic sm" :size="16" />{{ t('riskProfile.wizard.save') }}
      </button>
    </div>
  </template>
</template>
