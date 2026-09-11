<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { authApi } from '@/api/auth'
import { errorMessage } from '@/api/errors'
import type { ProfileVersion, Question } from '@/api/types'
import AppModal from '@/components/AppModal.vue'
import PageHeader from '@/components/PageHeader.vue'
import { useAuthStore } from '@/stores/auth'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate } from '@/utils/format'

const ui = useUiStore()
const store = usePortfolioStore()
const auth = useAuthStore()
async function setConsent(event: Event) {
  const value = (event.target as HTMLInputElement).checked
  auth.user = await authApi.updateMe({ research_consent: value })
  ui.toast(
    value ? 'Дякуємо! Взаємодії записуються знеособлено.' : 'Запис взаємодій вимкнено.',
    'info',
  )
}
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
}
onMounted(load)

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
    ui.toast('Профіль збережено. Відкриті пропозиції позначено як застарілі.')
    store.invalidate()
    await load()
  } catch (e) {
    error.value = errorMessage(e)
  }
}
const goalLabel: Record<string, string> = {
  preserve: 'збереження капіталу',
  income: 'регулярний дохід',
  growth: 'зростання капіталу',
  aggressive_growth: 'максимальне зростання',
}
const drawdownLabel: Record<string, string> = {
  sell_all: 'продати все',
  sell_part: 'продати частину',
  hold: 'тримати, не докуповувати',
  buy_more: 'докупити',
}
</script>

<template>
  <PageHeader pretitle="Ваш профіль" title="Профіль ризику">
    <template #actions
      ><button type="button" class="btn btn-primary" @click="start">
        {{ profile ? 'Пройти анкету заново' : 'Заповнити анкету' }}
      </button></template
    >
  </PageHeader>

  <div v-if="!profile" class="card">
    <div class="card-body">
      <h3>Профіль ще не заповнено</h3>
      <p class="text-secondary">
        Сім коротких питань: досвід, мета, горизонт, реакція на просадку, потреба в ліквідності,
        виключені сектори, ліміт частки. Наприкінці ви побачите, як система вас зрозуміла, і зможете
        підтвердити.
      </p>
    </div>
  </div>

  <div v-else class="row row-cards">
    <div class="col-lg-5">
      <div class="card h-100">
        <div class="card-header">
          <h3 class="card-title">Ваш профіль: {{ profile.label }}</h3>
          <span class="ms-2 badge bg-primary-lt text-primary">{{ profile.score }} / 100</span>
        </div>
        <div class="card-body">
          <dl class="row mb-0">
            <dt class="col-6">Мета портфеля</dt>
            <dd class="col-6">{{ goalLabel[profile.goal] ?? profile.goal }}</dd>
            <dt class="col-6">Горизонт</dt>
            <dd class="col-6">≈ {{ profile.horizon_years }} р.</dd>
            <dt class="col-6">Реакція на просадку −20 %</dt>
            <dd class="col-6">
              {{ drawdownLabel[profile.drawdown_reaction] ?? profile.drawdown_reaction }}
            </dd>
            <dt class="col-6">Виключені сектори</dt>
            <dd class="col-6">{{ profile.excluded_sectors.join(', ') || 'немає' }}</dd>
            <dt class="col-6">Ліміт частки позиції</dt>
            <dd class="col-6">{{ Math.round(Number(profile.max_position_weight) * 100) }} %</dd>
          </dl>
        </div>
        <div class="card-footer text-secondary small">
          Версія {{ profile.version }} від {{ fmtDate(profile.created_at) }}. Попередніх версій:
          {{ Math.max(0, versions.length - 1) }}.
        </div>
      </div>
    </div>
    <div class="col-lg-7">
      <div class="card h-100">
        <div class="card-header"><h3 class="card-title">Як профіль впливає на оптимізацію</h3></div>
        <div class="table-responsive">
          <table class="table card-table table-vcenter">
            <thead>
              <tr>
                <th>Поле профілю</th>
                <th>Значення</th>
                <th>Параметр оптимізатора</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in profile.explanation" :key="row.field">
                <td>{{ row.field }}</td>
                <td>{{ row.value }}</td>
                <td class="text-secondary">{{ row.effect }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="card-footer text-secondary small">
          Ярлик профілю — не оцінка людини, а набір обмежень для оптимізатора; ви завжди можете
          змінити відповіді.
        </div>
      </div>
    </div>
  </div>
  <div class="card mt-3">
    <div class="card-body d-flex flex-wrap align-items-center gap-3">
      <label class="form-check form-switch mb-0">
        <input
          class="form-check-input"
          type="checkbox"
          :checked="auth.user?.research_consent ?? false"
          @change="setConsent"
        />
        <span class="form-check-label"
          >Дозволити знеособлений запис моїх дій для дослідження зручності системи</span
        >
      </label>
      <span class="text-secondary small"
        >Записуються лише дії в інтерфейсі (без імені, email і сум). Можна вимкнути будь-коли; на
        роботу системи це не впливає.</span
      >
    </div>
  </div>

  <AppModal
    :title="preview ? 'Ось як я вас зрозумів' : `Питання ${step + 1} з ${questions.length}`"
    :open="open"
    @close="open = false"
  >
    <div v-if="!preview && current">
      <div class="progress progress-sm mb-3">
        <div class="progress-bar" :style="{ width: `${((step + 1) / questions.length) * 100}%` }" />
      </div>
      <h4 class="mb-3">{{ current.question }}</h4>
      <div class="list-group">
        <label
          v-for="o in current.options"
          :key="o.value"
          class="list-group-item d-flex gap-2 align-items-center"
        >
          <input
            v-if="current.multiple"
            class="form-check-input m-0"
            type="checkbox"
            :checked="(answers[current.key] as string[]).includes(o.value)"
            @change="toggleMulti(o.value)"
          />
          <input
            v-else
            v-model="answers[current.key]"
            class="form-check-input m-0"
            type="radio"
            :name="current.key"
            :value="o.value"
          />
          <span>{{ o.label }}</span>
        </label>
      </div>
    </div>
    <div v-else-if="preview">
      <p>
        Профіль: <strong>{{ preview.label }}</strong> ({{ preview.score }} / 100). Перевірте, чи
        правильно система вас зрозуміла, і підтвердьте — або поверніться й змініть відповіді.
      </p>
      <table class="table table-sm">
        <tbody>
          <tr v-for="row in preview.explanation" :key="row.field">
            <td>{{ row.field }}</td>
            <td>{{ row.value }}</td>
            <td class="text-secondary">{{ row.effect }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="error" class="alert alert-danger mt-3 mb-0" role="alert">{{ error }}</div>
    <template #footer>
      <button
        v-if="step > 0"
        type="button"
        class="btn"
        @click="preview ? ((preview = null), step--) : step--"
      >
        Назад
      </button>
      <button
        v-if="!preview"
        type="button"
        class="btn btn-primary"
        :disabled="!answered"
        @click="next"
      >
        {{ step === questions.length - 1 ? 'Показати результат' : 'Далі' }}
      </button>
      <button v-else type="button" class="btn btn-primary" @click="confirm">Підтвердити</button>
    </template>
  </AppModal>
</template>
