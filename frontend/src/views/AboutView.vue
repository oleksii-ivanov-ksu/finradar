<script setup lang="ts">
import { IconAlertTriangle, IconMail, IconSchool } from '@tabler/icons-vue'
import { computed, reactive, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import PageHeader from '@/components/PageHeader.vue'
import { useAuthStore } from '@/stores/auth'

interface Step {
  title: string
  text: string
}
interface Feature {
  key: string
  title: string
  text: string
  bullets: string[]
}

const CONTACT_EMAIL = 'oleksii.ivanov@university.kherson.ua'
const SUPERVISOR_URL =
  'https://kspu.edu/About/Faculty/FPhysMathemInformatics/ChairInformatics/Staff/KobetzVN?culture=uk'

const auth = useAuthStore()
const { t, tm, rt, locale } = useI18n()

const steps = computed(() =>
  (tm('about.how.steps') as Step[]).map((s) => ({ title: rt(s.title), text: rt(s.text) })),
)
const features = computed(() =>
  (tm('about.features.items') as Feature[]).map((f) => ({
    key: rt(f.key),
    title: rt(f.title),
    text: rt(f.text),
    bullets: f.bullets.map((b) => rt(b)),
  })),
)
const dataCols = computed(() => (tm('about.data.cols') as string[]).map((c) => rt(c)))
const dataRows = computed(() =>
  (tm('about.data.rows') as string[][]).map((row) => row.map((c) => rt(c))),
)
const limits = computed(() => (tm('about.limits.items') as string[]).map((l) => rt(l)))

/* screenshots live in public/screens/<key>.jpg (English UI); a <key>.<locale>.jpg variant is tried first for other locales;
   a missing file simply hides the frame */
const shotStage = reactive<Record<string, number>>({})
function shotSrc(key: string): string {
  const localized = locale.value !== 'en' && (shotStage[key] ?? 0) === 0
  return localized ? `/screens/${key}.${locale.value}.jpg` : `/screens/${key}.jpg`
}
function shotFailed(key: string) {
  shotStage[key] = (shotStage[key] ?? 0) + 1
}
watch(locale, () => {
  for (const key of Object.keys(shotStage)) shotStage[key] = 0
})
</script>

<template>
  <PageHeader :pretitle="t('about.pretitle')" :title="t('about.title')" :sub="t('about.sub')">
    <template #actions>
      <RouterLink
        :to="auth.isAuthenticated ? { name: 'portfolio' } : { name: 'login' }"
        class="btn btn-primary"
        style="text-decoration: none"
      >
        {{ auth.isAuthenticated ? t('public.openApp') : t('public.signIn') }}
      </RouterLink>
    </template>
  </PageHeader>

  <div class="alert warn about-notice">
    <IconAlertTriangle class="ic" :size="20" />
    <div>
      <b>{{ t('about.notice.title') }}</b>
      <div class="sm mt4">{{ t('about.notice.text') }}</div>
    </div>
  </div>

  <div class="grid g-2 mt16">
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('about.author.title') }}</div>
      </div>
      <div class="card-b">
        <div class="about-author">
          <div class="about-avatar"><IconSchool :size="26" /></div>
          <div>
            <div class="about-name">{{ t('about.author.name') }}</div>
            <div class="sm mut">{{ t('about.author.role') }}</div>
            <div class="sm">{{ t('about.author.university') }}</div>
            <div class="sm mut">{{ t('about.author.department') }}</div>
          </div>
        </div>
        <dl class="about-dl">
          <dt>{{ t('about.author.dissertationLabel') }}</dt>
          <dd>«{{ t('about.author.dissertation') }}»</dd>
          <dt>{{ t('about.author.specialtyLabel') }}</dt>
          <dd>{{ t('about.author.specialty') }}</dd>
          <dt>{{ t('about.author.supervisorLabel') }}</dt>
          <dd>
            {{ t('about.author.supervisor') }}
            <br />
            <a :href="SUPERVISOR_URL" target="_blank" rel="noopener">{{
              t('about.author.supervisorLink')
            }}</a>
          </dd>
          <dt>{{ t('about.author.purposeLabel') }}</dt>
          <dd>{{ t('about.author.purpose') }}</dd>
          <dt>{{ t('about.author.contactLabel') }}</dt>
          <dd>
            {{ t('about.author.contact') }}
            <a :href="`mailto:${CONTACT_EMAIL}`">{{ CONTACT_EMAIL }}</a>
          </dd>
        </dl>
      </div>
    </div>

    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('about.how.title') }}</div>
        <span class="formula">{{ t('about.how.chain') }}</span>
      </div>
      <div class="card-b">
        <ol class="about-steps">
          <li v-for="s in steps" :key="s.title">
            <b>{{ s.title }}</b>
            <div class="sm mut">{{ s.text }}</div>
          </li>
        </ol>
      </div>
    </div>
  </div>

  <h3 class="about-h">{{ t('about.features.title') }}</h3>
  <p class="sm mut" style="margin: -6px 0 12px">{{ t('about.features.note') }}</p>
  <div
    v-for="f in features"
    :key="f.key"
    class="card about-feature"
    :class="{ noshot: (shotStage[f.key] ?? 0) > 1 }"
  >
    <div v-if="(shotStage[f.key] ?? 0) <= 1" class="about-shot">
      <img :src="shotSrc(f.key)" :alt="f.title" loading="lazy" @error="shotFailed(f.key)" />
    </div>
    <div class="about-feature-text">
      <div class="card-title">{{ f.title }}</div>
      <p class="sm">{{ f.text }}</p>
      <ul v-if="f.bullets.length" class="about-ul sm mut">
        <li v-for="b in f.bullets" :key="b">{{ b }}</li>
      </ul>
    </div>
  </div>

  <div class="card mt16">
    <div class="card-h">
      <div class="card-title">{{ t('about.data.title') }}</div>
    </div>
    <div class="tbl-wrap">
      <table class="tbl">
        <thead>
          <tr>
            <th v-for="c in dataCols" :key="c">{{ c }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in dataRows" :key="row[0]">
            <td>
              <b>{{ row[0] }}</b>
            </td>
            <td>{{ row[1] }}</td>
            <td class="mut">{{ row[2] }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="card-f sm mut">{{ t('about.data.note') }}</div>
  </div>

  <div class="grid g-2 mt16">
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('about.limits.title') }}</div>
      </div>
      <div class="card-b">
        <ul class="about-ul sm">
          <li v-for="l in limits" :key="l">{{ l }}</li>
        </ul>
      </div>
    </div>
    <div class="card">
      <div class="card-h">
        <div class="card-title">{{ t('about.tech.title') }}</div>
      </div>
      <div class="card-b">
        <p class="sm">{{ t('about.tech.text') }}</p>
        <div class="hr" />
        <div class="card-title">{{ t('about.contact.title') }}</div>
        <p class="sm">{{ t('about.contact.text') }}</p>
        <a class="btn" :href="`mailto:${CONTACT_EMAIL}`">
          <IconMail class="ic sm" :size="16" />{{ CONTACT_EMAIL }}
        </a>
        <div class="sm mut mt8">
          {{ t('about.legalLinks') }}
          <RouterLink :to="{ name: 'terms' }">{{ t('public.terms') }}</RouterLink> ·
          <RouterLink :to="{ name: 'privacy' }">{{ t('public.privacy') }}</RouterLink>
        </div>
      </div>
    </div>
  </div>
</template>
