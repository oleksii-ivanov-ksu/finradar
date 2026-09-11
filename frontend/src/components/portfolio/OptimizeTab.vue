<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'

import { analysisApi } from '@/api/analysis'
import { authApi } from '@/api/auth'
import { errorMessage } from '@/api/errors'
import { portfoliosApi } from '@/api/portfolios'
import { track } from '@/api/research'
import type {
  InvestmentView,
  InvestmentViewDetail,
  Portfolio,
  ProfileVersion,
  Proposal,
} from '@/api/types'
import EvidenceQuote from '@/components/EvidenceQuote.vue'
import ViewBadge from '@/components/ViewBadge.vue'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate, fmtNumber, fmtPercent } from '@/utils/format'

const props = defineProps<{ portfolio: Portfolio }>()
const store = usePortfolioStore()
const ui = useUiStore()

const tilt = ref(10) // 0..20 → 0..2
const tiltValue = computed(() => tilt.value / 10)
const tiltWord = computed(() =>
  tiltValue.value === 0
    ? 'вимкнено'
    : tiltValue.value < 1
      ? 'обережно'
      : tiltValue.value === 1
        ? 'помірно'
        : 'рішуче',
)
const profile = ref<ProfileVersion | null>(null)
const proposals = ref<Proposal[]>([])
const current = ref<Proposal | null>(null)
const busy = ref(false)
const error = ref<string | null>(null)
const expanded = ref<string | null>(null)
const viewDetails = ref<Record<string, InvestmentViewDetail>>({})
const signals = ref<InvestmentView[]>([])
let timer: number | undefined

const extraTickers = computed(() => [...ui.screenerSelection])

async function load() {
  try {
    profile.value = await authApi.profile()
  } catch {
    profile.value = null
  }
  proposals.value = await portfoliosApi.proposals(props.portfolio.id)
  current.value =
    proposals.value.find((p) => p.id === props.portfolio.active_proposal_id) ??
    proposals.value[0] ??
    null
  signals.value = await analysisApi.signals(store.asOfDate)
  await store.loadValuation()
  if (current.value?.params.tilt_strength !== undefined)
    tilt.value = Math.round(current.value.params.tilt_strength * 10)
}
onMounted(load)
watch(() => props.portfolio.id, load)
onBeforeUnmount(() => window.clearInterval(timer))

async function compute() {
  track('proposal.requested', { tilt: tiltValue.value, extra: extraTickers.value.length })
  busy.value = true
  error.value = null
  try {
    const { id } = await portfoliosApi.createProposal(props.portfolio.id, {
      tilt_strength: tiltValue.value,
      extra_tickers: extraTickers.value,
      as_of: store.asOfDate,
    })
    window.clearInterval(timer)
    timer = window.setInterval(async () => {
      const p = await portfoliosApi.proposal(props.portfolio.id, id)
      current.value = p
      if (p.status === 'ready' || p.status === 'failed') {
        window.clearInterval(timer)
        busy.value = false
        proposals.value = await portfoliosApi.proposals(props.portfolio.id)
        if (p.status === 'failed') error.value = p.error
      }
    }, 1500)
  } catch (e) {
    error.value = errorMessage(e)
    busy.value = false
  }
}

async function accept() {
  if (!current.value) return
  track('proposal.accepted', { proposal_id: current.value.id })
  try {
    current.value = await portfoliosApi.decide(props.portfolio.id, current.value.id, 'accept')
    await store.load(true)
    ui.toast('Ваги застосовано як цільові. Угод не створено — це план, а не операція.')
  } catch (e) {
    ui.toast(errorMessage(e), 'danger')
  }
}
async function reject() {
  if (!current.value) return
  track('proposal.rejected', { proposal_id: current.value.id })
  current.value = await portfoliosApi.decide(props.portfolio.id, current.value.id, 'reject')
  ui.toast('Пропозицію відхилено.', 'info')
}

async function toggle(ticker: string, viewId?: string) {
  expanded.value = expanded.value === ticker ? null : ticker
  if (expanded.value)
    track('evidence.opened', { ticker, view_id: viewId ?? null, place: 'optimize' })
  if (viewId && !viewDetails.value[viewId])
    viewDetails.value[viewId] = await analysisApi.view(viewId)
}

const statusClass: Record<string, string> = {
  used: 'bg-green-lt text-green',
  weak: 'bg-secondary-lt text-secondary',
  negative: 'bg-orange-lt text-orange',
  no_view: 'bg-secondary-lt text-secondary',
  excluded: 'bg-red-lt text-red',
  no_prices: 'bg-yellow-lt text-yellow',
}
const heldTickers = computed(() => new Set((store.valuation?.positions ?? []).map((p) => p.ticker)))
const heldSignals = computed(() => signals.value.filter((s) => heldTickers.value.has(s.ticker)))
const candidates = computed(() => {
  const held = heldTickers.value
  return signals.value
    .filter((s) => !held.has(s.ticker) && s.view_bps > 0 && s.confidence !== 'low')
    .sort((a, b) => b.view_bps - a.view_bps)
    .slice(0, 5)
})
</script>

<template>
  <div class="alert alert-info mb-3">
    <strong>Як це працює.</strong> Система читає свіжі квартальні та річні звіти компаній і обережно
    збільшує частки тих, чиї справи покращуються. Портфель завжди лишається диверсифікованим, а
    кожна зміна пояснюється ланцюжком «частка ← погляд ← цитати зі звіту».
  </div>

  <div class="row row-cards mb-3">
    <div class="col-lg-5">
      <div class="card h-100">
        <div class="card-header"><h3 class="card-title">Параметри оптимізації</h3></div>
        <div class="card-body">
          <label class="form-label d-flex justify-content-between" for="tilt"
            >Вплив звітності на частки
            <span class="badge bg-primary-lt text-primary">{{ tiltWord }}</span></label
          >
          <input
            id="tilt"
            v-model.number="tilt"
            type="range"
            class="form-range"
            min="0"
            max="20"
            step="1"
          />
          <p class="text-secondary small">
            Лівіше — частки ближчі до рівних. Правіше — сильніший вплив сигналів зі звітів.
          </p>
          <dl class="row mb-0 small">
            <dt class="col-7">Захист від концентрації</dt>
            <dd class="col-5 text-end">
              ліміт
              {{ profile ? fmtPercent(Number(profile.max_position_weight) * 100, 0) : '—' }} на
              позицію, мінімум 0,5 %
            </dd>
            <dt class="col-7">Які сигнали впливають</dt>
            <dd class="col-5 text-end">лише впевнені позитивні</dd>
            <dt class="col-7">Довіра до поглядів</dt>
            <dd class="col-5 text-end">
              σ ×{{ profile ? fmtNumber(Number(profile.sigma_scale), 1) : '—' }} ({{
                profile?.label ?? 'профіль не заповнено'
              }})
            </dd>
            <dt class="col-7">Виключені сектори</dt>
            <dd class="col-5 text-end">{{ profile?.excluded_sectors.join(', ') || 'немає' }}</dd>
            <dt v-if="extraTickers.length" class="col-7">Додано зі скринера</dt>
            <dd v-if="extraTickers.length" class="col-5 text-end">{{ extraTickers.join(', ') }}</dd>
          </dl>
          <div v-if="error" class="alert alert-danger mt-3 mb-0" role="alert">{{ error }}</div>
        </div>
        <div class="card-footer d-flex gap-2">
          <button
            type="button"
            class="btn btn-primary"
            :disabled="busy || !profile"
            @click="compute"
          >
            {{ busy ? 'Обчислюємо…' : 'Розрахувати нові ваги' }}
          </button>
          <RouterLink v-if="!profile" :to="{ name: 'risk-profile' }" class="btn"
            >Заповнити профіль</RouterLink
          >
        </div>
      </div>
    </div>
    <div class="col-lg-7">
      <div class="card h-100">
        <div class="card-header">
          <h3 class="card-title">Очікуваний ефект</h3>
          <span
            v-if="current"
            class="ms-2 badge"
            :class="
              current.status === 'ready'
                ? 'bg-green-lt text-green'
                : current.status === 'stale'
                  ? 'bg-yellow-lt text-yellow'
                  : 'bg-secondary-lt text-secondary'
            "
            >{{
              {
                ready: 'готово',
                stale: 'застаріло',
                queued: 'у черзі',
                running: 'обчислюється',
                failed: 'помилка',
              }[current.status]
            }}</span
          >
          <span v-if="current?.is_active" class="ms-2 badge bg-primary-lt text-primary"
            >прийнято як цільові</span
          >
        </div>
        <div v-if="current?.status === 'ready' || current?.status === 'stale'" class="card-body">
          <div class="row">
            <div class="col-6 col-md-3">
              <div class="subheader">Дохідність на одиницю ризику</div>
              <div class="h3 num mb-0">
                {{ fmtNumber(current.metrics.return_per_risk_equal, 2) }} →
                {{ fmtNumber(current.metrics.return_per_risk_target, 2) }}
              </div>
              <div class="text-secondary small">рівні частки → із сигналами</div>
            </div>
            <div class="col-6 col-md-3">
              <div class="subheader">Очікувана дохідність</div>
              <div class="h3 num mb-0">
                {{ fmtPercent(current.metrics.expected_return_target_pct, 1) }}
              </div>
              <div class="text-secondary small">модельна, річна</div>
            </div>
            <div class="col-6 col-md-3">
              <div class="subheader">Відхилення від рівних часток</div>
              <div class="h3 num mb-0">{{ fmtPercent(current.metrics.active_share_pct, 1) }}</div>
              <div class="text-secondary small">
                сигналів враховано: {{ current.metrics.views_used }}
              </div>
            </div>
            <div class="col-6 col-md-3">
              <div class="subheader">Готівка за планом</div>
              <div class="h3 num mb-0">{{ fmtPercent(current.metrics.cash_target_pct, 1) }}</div>
              <div class="text-secondary small">якщо ліміт не дає інвестувати все</div>
            </div>
          </div>
          <p class="text-secondary small mt-3 mb-0">
            {{ current.metrics.basis }} Профіль v{{ current.profile_version_number }} · дані станом
            на {{ fmtDate(current.as_of) }}.
          </p>
          <div v-if="current.constraints.violations?.length" class="alert alert-danger mt-3 mb-0">
            <strong>Обмеження порушено:</strong>
            <ul class="mb-0">
              <li v-for="(v, i) in current.constraints.violations" :key="i">{{ v.message }}</li>
            </ul>
          </div>
          <div v-if="current.status === 'stale'" class="alert alert-warning mt-3 mb-0">
            Профіль або портфель змінилися після розрахунку — перерахуйте пропозицію перед
            прийняттям.
          </div>
        </div>
        <div v-else class="card-body text-secondary">
          {{
            current
              ? 'Пропозиція обчислюється…'
              : 'Натисніть «Розрахувати нові ваги», щоб отримати пропозицію.'
          }}
        </div>
        <div
          v-if="current?.status === 'ready' && !current.is_active"
          class="card-footer d-flex gap-2"
        >
          <button
            type="button"
            class="btn btn-primary"
            :disabled="current.constraints.feasible === false"
            @click="accept"
          >
            Застосувати нові ваги
          </button>
          <button type="button" class="btn" @click="reject">Відхилити</button>
          <button type="button" class="btn btn-link" @click="compute">Перерахувати</button>
        </div>
      </div>
    </div>
  </div>

  <div v-if="current?.reasons.length" class="card mb-3">
    <div class="card-header">
      <h3 class="card-title">Як зміняться частки</h3>
      <span class="ms-2 text-secondary small"
        >порівняно з рівним розподілом · клік по рядку — чому</span
      >
    </div>
    <div class="table-responsive">
      <table class="table table-vcenter card-table">
        <thead>
          <tr>
            <th>Актив</th>
            <th>Погляд</th>
            <th>Статус</th>
            <th class="text-end">Зараз</th>
            <th class="text-end">Рівні частки</th>
            <th class="text-end">Пропоновані</th>
            <th class="text-end">Δ, п.п.</th>
          </tr>
        </thead>
        <tbody>
          <template v-for="r in current.reasons" :key="r.ticker">
            <tr class="cursor-pointer" @click="toggle(r.ticker, r.view_id)">
              <td>
                <strong>{{ r.ticker }}</strong>
              </td>
              <td>
                <ViewBadge
                  v-if="r.view_bps !== undefined"
                  :view-bps="r.view_bps"
                  :confidence="r.confidence"
                  :title="r.filing_type ? `${r.filing_type} від ${fmtDate(r.filing_date)}` : ''"
                /><span v-else class="text-secondary">немає</span>
              </td>
              <td>
                <span class="badge" :class="statusClass[r.status ?? 'no_view']">{{ r.label }}</span>
              </td>
              <td class="text-end num">{{ fmtPercent(r.base, 1) }}</td>
              <td class="text-end num">{{ fmtPercent(r.equal, 1) }}</td>
              <td class="text-end num fw-bold">{{ fmtPercent(r.target, 1) }}</td>
              <td
                class="text-end num"
                :class="
                  r.delta_pp > 0 ? 'text-green' : r.delta_pp < 0 ? 'text-red' : 'text-secondary'
                "
              >
                {{ r.delta_pp > 0 ? '+' : '' }}{{ fmtNumber(r.delta_pp, 2) }}
              </td>
            </tr>
            <tr v-if="expanded === r.ticker">
              <td colspan="7" class="bg-light">
                <div class="small mb-2">
                  <strong>Ланцюжок:</strong> частка {{ fmtPercent(r.target, 1) }} ← погляд
                  {{
                    r.view_bps !== undefined
                      ? `${r.view_bps > 0 ? '+' : ''}${r.view_bps} бп (впевненість: ${r.confidence})`
                      : 'відсутній'
                  }}
                  <span v-if="r.multiplier">← множник ×{{ fmtNumber(r.multiplier, 2) }}</span> ←
                  цитати зі звіту {{ r.filing_type }} від {{ fmtDate(r.filing_date) }}
                </div>
                <template v-if="r.view_id && viewDetails[r.view_id]">
                  <p class="mb-2">{{ viewDetails[r.view_id].reasoning }}</p>
                  <EvidenceQuote
                    v-for="e in viewDetails[r.view_id].evidence"
                    :key="e.position"
                    :evidence="e"
                    :edgar-url="viewDetails[r.view_id].edgar_url"
                  />
                </template>
                <p v-else-if="r.view_id" class="text-secondary mb-0">Завантаження…</p>
                <p v-else class="text-secondary mb-0">{{ r.label }}</p>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
    <div class="card-footer text-secondary small">
      Частка зростає лише за впевненого позитивного сигналу; в інших випадках лишається рівною (з
      урахуванням лімітів профілю).
    </div>
  </div>

  <div class="row row-cards">
    <div class="col-lg-7">
      <div class="card">
        <div class="card-header"><h3 class="card-title">Сигнали з останніх звітів</h3></div>
        <div class="card-body">
          <div v-if="!heldSignals.length" class="text-secondary">немає даних</div>
          <div class="row g-2">
            <div v-for="s in heldSignals" :key="s.id" class="col-md-6">
              <div class="border rounded p-2 h-100">
                <div class="d-flex justify-content-between">
                  <RouterLink :to="{ name: 'company', params: { ticker: s.ticker } }"
                    ><strong>{{ s.ticker }}</strong></RouterLink
                  ><ViewBadge :view-bps="s.view_bps" :confidence="s.confidence" />
                </div>
                <div class="text-secondary small">
                  Джерело: {{ s.filing_type }} від {{ fmtDate(s.filing_date) }} · цитат підтверджено
                  {{ s.grounding.grounded ?? 0 }}/{{ s.grounding.total_quotes ?? 0 }}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
    <div class="col-lg-5">
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Варто розглянути до портфеля</h3>
          <span class="ms-2 text-secondary small">топ-5 поза портфелем · лише порада</span>
        </div>
        <div class="table-responsive">
          <table class="table table-sm card-table table-vcenter">
            <thead>
              <tr>
                <th>Компанія</th>
                <th>Сигнал зі звітності</th>
                <th />
              </tr>
            </thead>
            <tbody>
              <tr v-for="s in candidates" :key="s.id">
                <td>
                  <RouterLink :to="{ name: 'company', params: { ticker: s.ticker } }">{{
                    s.ticker
                  }}</RouterLink>
                </td>
                <td><ViewBadge :view-bps="s.view_bps" :confidence="s.confidence" /></td>
                <td class="text-end">
                  <button
                    type="button"
                    class="btn btn-sm"
                    :class="
                      ui.screenerSelection.has(s.ticker) ? 'btn-success' : 'btn-outline-primary'
                    "
                    @click="ui.toggleSelection(s.ticker)"
                  >
                    {{ ui.screenerSelection.has(s.ticker) ? 'Додано ✓' : 'Додати у вибір' }}
                  </button>
                </td>
              </tr>
              <tr v-if="!candidates.length">
                <td colspan="3" class="text-secondary">
                  немає кандидатів із впевненим позитивним сигналом
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="card-footer text-secondary small">
          Кандидати: не в портфелі, позитивний погляд із впевненістю не нижче середньої. Рішення за
          вами.
        </div>
      </div>
    </div>
  </div>
</template>
