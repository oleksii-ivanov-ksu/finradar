<script setup lang="ts">
import { IconEdit, IconRefresh } from '@tabler/icons-vue'
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

import { authApi } from '@/api/auth'
import { marketApi } from '@/api/market'
import type {
  Compliance,
  MacroResponse,
  Outcomes,
  ProfileDraft,
  ProfileVersion,
  TreasuryResponse,
} from '@/api/types'
import InfoTip from '@/components/InfoTip.vue'
import PageHeader from '@/components/PageHeader.vue'
import BehaviourCard from '@/components/profile/BehaviourCard.vue'
import ComplianceTable from '@/components/profile/ComplianceTable.vue'
import FlagList from '@/components/profile/FlagList.vue'
import MappingTable from '@/components/profile/MappingTable.vue'
import OutcomesChart from '@/components/profile/OutcomesChart.vue'
import ProfileRadar from '@/components/profile/ProfileRadar.vue'
import ProfileTimeline from '@/components/profile/ProfileTimeline.vue'
import RiskGauge from '@/components/profile/RiskGauge.vue'
import { useDemo } from '@/composables/useDemo'
import { useAuthStore } from '@/stores/auth'
import { usePortfolioStore } from '@/stores/portfolio'
import { useUiStore } from '@/stores/ui'
import { fmtDate, fmtMoney, fmtPercent } from '@/utils/format'

/**
 * Profile workspace: level gauge, five dimensions, historical outcomes in money, the
 * portfolio-vs-profile compliance table, the optimiser mapping, consistency flags, habits,
 * version history. The questionnaire itself lives on its own route.
 */
const ui = useUiStore()
const store = usePortfolioStore()
const auth = useAuthStore()
const { t, locale } = useI18n()
const { isDemo } = useDemo()

const profile = ref<ProfileVersion | null>(null)
const versions = ref<ProfileVersion[]>([])
const draft = ref<ProfileDraft | null>(null)
const compliance = ref<Compliance | null>(null)
const complianceError = ref(false)
const outcomes = ref<Outcomes | null>(null)
const outcomesLoading = ref(false)
const premium = ref<MacroResponse | null>(null)
const rates = ref<TreasuryResponse | null>(null)
const compareWithPrevious = ref(false)
const loading = ref(true)

const previous = computed(
  () => versions.value.find((v) => v.version === (profile.value?.version ?? 0) - 1) ?? null,
)
const isLegacy = computed(() => !!profile.value && profile.value.questionnaire_version !== '2.0')
const amount = computed(() => {
  const total = store.valuation ? Number(store.valuation.total_value) : 0
  if (total > 0) return { value: total, source: t('riskProfile.outcomes.portfolioValue') }
  if (profile.value?.budget_amount) {
    return { value: Number(profile.value.budget_amount), source: t('riskProfile.outcomes.budget') }
  }
  return { value: 10_000, source: t('riskProfile.outcomes.sampleAmount') }
})
const range = computed<[number, number] | null>(() =>
  profile.value
    ? [Number(profile.value.range_floor_pct), Number(profile.value.range_ceiling_pct)]
    : null,
)
const breaches = computed(() => compliance.value?.rows.filter((r) => r.status === 'breached') ?? [])

async function load() {
  loading.value = true
  try {
    profile.value = await authApi.profile()
  } catch {
    profile.value = null
  }
  const [vs, d] = await Promise.all([
    authApi.profileVersions().catch(() => [] as ProfileVersion[]),
    authApi.getDraft().catch(() => null),
  ])
  versions.value = vs
  draft.value = d
  loading.value = false
  await Promise.all([loadOutcomes(), loadCompliance(), loadMarketInputs()])
}
async function loadOutcomes() {
  outcomesLoading.value = true
  try {
    const p = profile.value
    outcomes.value = await authApi.profileOutcomes(
      p
        ? {
            cap: Number(p.max_position_weight),
            sector_cap: Number(p.max_sector_weight),
            min_cash: Number(p.min_cash_weight),
            exclude_sectors: p.excluded_sectors,
            exclude_industries: p.excluded_industries,
            exclude_tickers: p.excluded_tickers,
          }
        : { cap: 0.15 },
    )
  } catch {
    outcomes.value = null
  } finally {
    outcomesLoading.value = false
  }
}
async function loadCompliance() {
  complianceError.value = false
  if (!profile.value || !store.selected) {
    compliance.value = null
    return
  }
  try {
    compliance.value = await authApi.profileCompliance(store.selected.id)
  } catch {
    compliance.value = null
    complianceError.value = true
  }
}
async function loadMarketInputs() {
  try {
    ;[premium.value, rates.value] = await Promise.all([
      marketApi.macro(['federalFunds'], 30),
      marketApi.treasury(30),
    ])
  } catch {
    /* market context is optional here */
  }
}
onMounted(async () => {
  await store.load()
  await load()
})
watch(locale, load)
watch(
  () => store.selected?.id,
  (id, prev) => {
    if (id !== prev) loadCompliance()
  },
)
async function setConsent(event: Event) {
  const value = (event.target as HTMLInputElement).checked
  auth.user = await authApi.updateMe({ research_consent: value })
  ui.toast(t(value ? 'riskProfile.consentOn' : 'riskProfile.consentOff'), 'info')
}
async function discardDraft() {
  await authApi.deleteDraft()
  draft.value = null
}
const acceptedCodes = computed(
  () => profile.value?.consistency_flags.filter((f) => f.accepted).map((f) => f.code) ?? [],
)
</script>

<template>
  <PageHeader
    :pretitle="t('riskProfile.pretitle')"
    :title="t('riskProfile.title')"
    :sub="t('riskProfile.sub')"
  >
    <template #actions>
      <span v-if="isDemo" class="xs mut">{{ t('common.demoReadOnly') }}</span>
      <RouterLink
        v-if="profile && !isDemo"
        class="btn"
        :to="{ name: 'risk-profile-questionnaire', query: { block: 'constraints', prefill: '1' } }"
      >
        <IconEdit class="ic sm" :size="16" />{{ t('riskProfile.editConstraints') }}
      </RouterLink>
      <RouterLink
        v-if="!isDemo"
        class="btn btn-primary"
        :to="{ name: 'risk-profile-questionnaire', query: profile ? { fresh: '1' } : {} }"
      >
        <IconRefresh class="ic sm" :size="16" />{{
          profile ? t('riskProfile.redo') : t('riskProfile.fill')
        }}
      </RouterLink>
    </template>
  </PageHeader>

  <div v-if="draft" class="alert info" style="margin-bottom: 12px">
    <div class="row-sb sm" style="gap: 12px; flex-wrap: wrap">
      <span>{{ t('riskProfile.draftBanner', { date: fmtDate(draft.updated_at) }) }}</span>
      <span class="row" style="gap: 8px">
        <RouterLink class="btn btn-sm btn-primary" :to="{ name: 'risk-profile-questionnaire' }">{{
          t('riskProfile.draftContinue')
        }}</RouterLink>
        <button type="button" class="btn btn-sm" @click="discardDraft">
          {{ t('riskProfile.draftDiscard') }}
        </button>
      </span>
    </div>
  </div>

  <div v-if="loading" class="card">
    <div class="card-b mut sm" aria-busy="true">{{ t('common.loading') }}</div>
  </div>

  <!-- empty state -->
  <template v-else-if="!profile">
    <div class="grid g-2">
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('riskProfile.notFilledTitle') }}</div>
        </div>
        <div class="card-b sm">
          <p>{{ t('riskProfile.notFilledText') }}</p>
          <ul class="wizard-list">
            <li
              v-for="k in [
                'knowledge',
                'capacity',
                'tolerance',
                'behaviour',
                'goal',
                'constraints',
              ]"
              :key="k"
            >
              {{ t(`riskProfile.blocks.${k}`) }}
            </li>
          </ul>
          <RouterLink class="btn btn-primary" :to="{ name: 'risk-profile-questionnaire' }">{{
            t('riskProfile.fill')
          }}</RouterLink>
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('riskProfile.outcomes.title') }}</div>
          <span class="xs mut">{{ t('riskProfile.outcomes.teaser') }}</span>
        </div>
        <div class="card-b">
          <OutcomesChart
            :outcomes="outcomes"
            :loading="outcomesLoading"
            :amount="10000"
            :amount-source="t('riskProfile.outcomes.sampleAmount')"
          />
        </div>
      </div>
    </div>
  </template>

  <template v-else>
    <div v-if="isLegacy" class="alert warn" style="margin-bottom: 12px">
      <div class="sm">{{ t('riskProfile.legacyBanner') }}</div>
    </div>

    <!-- hero -->
    <div class="grid g-2">
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('riskProfile.yourProfile', { label: t(`riskProfile.bands.${profile.band}`) }) }}
          </div>
          <span class="badge b-azure">{{ profile.score }} / 100</span>
        </div>
        <div class="card-b">
          <RiskGauge
            :score="profile.score"
            :tolerance="profile.tolerance_score"
            :capacity="profile.capacity_score"
            :band="profile.band"
          />
          <p class="sm mt8">{{ t(`riskProfile.summary.${profile.band}`) }}</p>
          <p v-if="profile.tolerance_score - profile.capacity_score >= 30" class="xs mut">
            {{ t('riskProfile.summary.boundedByCapacity') }}
          </p>
        </div>
        <div class="card-f xs mut">
          {{ t('riskProfile.updated', { date: fmtDate(profile.created_at) }) }}
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('riskProfile.radar.title') }}<InfoTip :text="t('riskProfile.tips.radar')" />
          </div>
          <label v-if="previous" class="row xs mut" style="gap: 6px">
            <input v-model="compareWithPrevious" type="checkbox" />{{
              t('riskProfile.radar.compare', { v: previous.version })
            }}
          </label>
        </div>
        <div class="card-b">
          <ProfileRadar
            :profile="profile"
            :answers="profile.answers"
            :previous="
              compareWithPrevious && previous
                ? { profile: previous, answers: previous.answers }
                : null
            "
          />
        </div>
      </div>
    </div>

    <!-- outcomes + compliance -->
    <div class="grid g-2 mt16">
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('riskProfile.outcomes.title') }}<InfoTip :text="t('riskProfile.tips.outcomes')" />
          </div>
          <span class="xs mut">{{ t('riskProfile.outcomes.sub') }}</span>
        </div>
        <div class="card-b">
          <OutcomesChart
            :outcomes="outcomes"
            :loading="outcomesLoading"
            :amount="amount.value"
            :amount-source="amount.source"
            :range="range"
          />
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">
            {{ t('riskProfile.compliance.title')
            }}<InfoTip :text="t('riskProfile.tips.compliance')" />
          </div>
          <span v-if="store.selected" class="xs mut">{{ store.selected.name }}</span>
        </div>
        <div v-if="!store.selected" class="card-b empty">
          {{ t('riskProfile.compliance.noPortfolio') }}
        </div>
        <div v-else-if="complianceError" class="card-b sm mut">{{ t('common.error') }}</div>
        <div v-else-if="!compliance" class="card-b sm mut" aria-busy="true">
          {{ t('common.loading') }}
        </div>
        <template v-else>
          <div v-if="!compliance.is_current" class="alert warn" style="margin: 0 12px 8px">
            <div class="xs">
              {{ t('riskProfile.compliance.olderVersion', { v: compliance.profile_version }) }}
            </div>
          </div>
          <ComplianceTable :rows="compliance.rows" />
          <div class="card-f row-sb" style="gap: 8px; flex-wrap: wrap">
            <span class="xs mut">
              {{
                breaches.length
                  ? t('riskProfile.compliance.breaches', { n: breaches.length })
                  : t('riskProfile.compliance.allGood')
              }}
            </span>
            <span class="row" style="gap: 8px">
              <RouterLink
                v-if="breaches.length"
                class="btn btn-sm btn-primary"
                :to="{ name: 'portfolio', params: { tab: 'optimize' } }"
                >{{ t('riskProfile.compliance.recompute') }}</RouterLink
              >
              <RouterLink
                class="btn btn-sm"
                :to="{ name: 'sofia', query: { q: t('riskProfile.compliance.askSofia') } }"
              >
                {{ t('riskProfile.compliance.why') }}
              </RouterLink>
            </span>
          </div>
        </template>
      </div>
    </div>

    <!-- mapping + flags -->
    <div class="grid g-2 mt16">
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('riskProfile.howAffects') }}</div>
        </div>
        <MappingTable :rows="profile.explanation" />
        <div class="card-f">
          <details>
            <summary class="sm">{{ t('riskProfile.method.title') }}</summary>
            <ul class="xs mut wizard-list">
              <li>{{ t('riskProfile.method.scores') }}</li>
              <li>{{ t('riskProfile.method.composite') }}</li>
              <li>{{ t('riskProfile.method.bands') }}</li>
              <li>{{ t('riskProfile.method.overrides') }}</li>
            </ul>
          </details>
          <div class="xs mut mt4">{{ t('riskProfile.howFooter') }}</div>
        </div>
      </div>
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('riskProfile.flags.title') }}</div>
          <span class="xs mut">{{ t('riskProfile.flags.sub') }}</span>
        </div>
        <div class="card-b">
          <FlagList :flags="profile.consistency_flags" :accepted="acceptedCodes" />
          <div
            v-if="profile.need_fit !== 'not_needed' && profile.required_return_pct != null"
            class="alert info mt8"
          >
            <div class="sm">
              {{
                t(`riskProfile.needFitText.${profile.need_fit}`, {
                  required: fmtPercent(Number(profile.required_return_pct), 1),
                  target: fmtMoney(Number(profile.target_amount)),
                  date: fmtDate(profile.target_date),
                })
              }}
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- behaviour + history -->
    <div class="grid g-2 mt16">
      <BehaviourCard :profile="profile" />
      <div class="card">
        <div class="card-h">
          <div class="card-title">{{ t('riskProfile.history.title') }}</div>
          <span class="xs mut">{{ t('riskProfile.history.sub') }}</span>
        </div>
        <ProfileTimeline :versions="versions" />
      </div>
    </div>
  </template>

  <!-- market inputs (unchanged) -->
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
</template>
