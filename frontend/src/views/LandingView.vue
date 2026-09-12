<script setup lang="ts">
import {
  IconArrowRight,
  IconBook2,
  IconChartPie,
  IconFileSearch,
  IconMail,
  IconMailForward,
  IconMessageChatbot,
  IconShieldCheck,
  IconSparkles,
} from '@tabler/icons-vue'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { RouterLink } from 'vue-router'

import AppEntryLink from '@/components/AppEntryLink.vue'
import { useScreenshots } from '@/composables/useScreenshots'
import { CONTACT_EMAIL } from '@/hosts'
import { useAuthStore } from '@/stores/auth'

interface Step {
  title: string
  text: string
}
interface Feature {
  key: string
  title: string
  text: string
}

const auth = useAuthStore()
const { t, tm, rt } = useI18n()
const shots = useScreenshots()

const icons = { chartPie: IconChartPie, sparkles: IconSparkles, fileSearch: IconFileSearch }
const pillars = computed(() =>
  (tm('landing.pillars') as { icon: keyof typeof icons; title: string; text: string }[]).map(
    (p) => ({
      icon: icons[rt(p.icon) as keyof typeof icons],
      title: rt(p.title),
      text: rt(p.text),
    }),
  ),
)
const steps = computed(() =>
  (tm('landing.how.steps') as Step[]).map((s) => ({ title: rt(s.title), text: rt(s.text) })),
)
const features = computed(() =>
  (tm('landing.features.items') as Feature[]).map((f) => ({
    key: rt(f.key),
    title: rt(f.title),
    text: rt(f.text),
  })),
)
const trust = computed(() => (tm('landing.trust.items') as string[]).map((s) => rt(s)))
</script>

<template>
  <section class="hero">
    <div class="hero-text">
      <div class="pretitle">{{ t('landing.pretitle') }}</div>
      <h1 class="hero-title">{{ t('landing.title') }}</h1>
      <p class="hero-sub">{{ t('landing.sub') }}</p>
      <div class="hero-cta">
        <AppEntryLink>
          <span class="btn btn-primary">
            {{ auth.isAuthenticated ? t('public.openApp') : t('landing.cta') }}
            <IconArrowRight class="ic sm" :size="16" />
          </span>
        </AppEntryLink>
        <RouterLink :to="{ name: 'about' }" class="btn" style="text-decoration: none">
          <IconBook2 class="ic sm" :size="16" />
          {{ t('public.about') }}
        </RouterLink>
      </div>
      <div class="hero-note xs mut">{{ t('landing.demoNote') }}</div>
    </div>
    <div class="hero-shot">
      <img
        v-if="!shots.hidden('portfolio')"
        :src="shots.src('portfolio')"
        :alt="t('landing.heroAlt')"
        @error="shots.failed('portfolio')"
      />
    </div>
  </section>

  <div class="grid g-3 mt16">
    <div v-for="p in pillars" :key="p.title" class="card">
      <div class="card-b landing-pillar">
        <div class="landing-icon"><component :is="p.icon" :size="22" /></div>
        <div class="card-title">{{ p.title }}</div>
        <p class="sm mut">{{ p.text }}</p>
      </div>
    </div>
  </div>

  <div class="card mt16">
    <div class="card-h">
      <div class="card-title">{{ t('landing.how.title') }}</div>
      <span class="formula">{{ t('landing.how.chain') }}</span>
    </div>
    <div class="card-b">
      <ol class="landing-steps">
        <li v-for="(s, i) in steps" :key="s.title">
          <div class="landing-step-n">{{ i + 1 }}</div>
          <div>
            <b>{{ s.title }}</b>
            <div class="sm mut">{{ s.text }}</div>
          </div>
        </li>
      </ol>
    </div>
  </div>

  <h2 class="landing-h">{{ t('landing.features.title') }}</h2>
  <div class="grid g-2">
    <div v-for="f in features" :key="f.key" class="card landing-feature">
      <div v-if="!shots.hidden(f.key)" class="landing-shot">
        <img :src="shots.src(f.key)" :alt="f.title" loading="lazy" @error="shots.failed(f.key)" />
      </div>
      <div class="card-b">
        <div class="card-title">{{ f.title }}</div>
        <p class="sm mut">{{ f.text }}</p>
      </div>
    </div>
  </div>
  <p class="sm mut landing-features-note">{{ t('landing.features.note') }}</p>

  <div class="grid g-2 mt16">
    <div class="card">
      <div class="card-h">
        <div class="card-title">
          <IconMessageChatbot class="ic sm" :size="16" /> {{ t('landing.sofia.title') }}
        </div>
      </div>
      <div class="card-b">
        <p class="sm">{{ t('landing.sofia.text') }}</p>
        <div class="quote sm">{{ t('landing.sofia.example') }}</div>
      </div>
    </div>
    <div class="card">
      <div class="card-h">
        <div class="card-title">
          <IconShieldCheck class="ic sm" :size="16" /> {{ t('landing.trust.title') }}
        </div>
      </div>
      <div class="card-b">
        <ul class="about-ul sm">
          <li v-for="item in trust" :key="item">{{ item }}</li>
        </ul>
      </div>
    </div>
  </div>

  <section class="card mt16 landing-research">
    <div class="card-b">
      <div class="card-title">{{ t('landing.research.title') }}</div>
      <p class="sm">{{ t('landing.research.text') }}</p>
      <div class="landing-access">
        <div class="landing-icon"><IconMailForward :size="20" /></div>
        <div>
          <div class="card-title">{{ t('landing.access.title') }}</div>
          <p class="sm">{{ t('landing.access.text') }}</p>
          <a
            :href="`mailto:${CONTACT_EMAIL}?subject=${encodeURIComponent(t('landing.access.subject'))}`"
            class="btn btn-sm"
            style="text-decoration: none"
          >
            <IconMail class="ic sm" :size="16" />
            {{ CONTACT_EMAIL }}
          </a>
        </div>
      </div>
      <div class="hero-cta">
        <AppEntryLink>
          <span class="btn btn-primary">
            {{ auth.isAuthenticated ? t('public.openApp') : t('landing.cta') }}
            <IconArrowRight class="ic sm" :size="16" />
          </span>
        </AppEntryLink>
        <RouterLink :to="{ name: 'about' }" class="btn" style="text-decoration: none">
          {{ t('public.about') }}
        </RouterLink>
        <RouterLink :to="{ name: 'terms' }" class="btn" style="text-decoration: none">
          {{ t('public.terms') }}
        </RouterLink>
        <RouterLink :to="{ name: 'privacy' }" class="btn" style="text-decoration: none">
          {{ t('public.privacy') }}
        </RouterLink>
      </div>
    </div>
  </section>
</template>
