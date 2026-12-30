<template>
  <nav class="app-taskbar" :aria-label="t(textKeys.menuTitle)">
    <!-- 入梦按钮已注释：暂时移除任务栏开始按钮，其余元素左移填位
    <RouterLink class="app-taskbar__start" :to="siteRoutes.home">
      <span class="app-taskbar__start-icon" :style="pixelIconStyle(pixelSparklesIcon)" aria-hidden="true"></span>
      <span>{{ t(textKeys.homeDream) }}</span>
      <span class="app-taskbar__command" aria-hidden="true">{{ t(textKeys.homeCommand) }}</span>
    </RouterLink>
    -->

    <div class="app-taskbar__scroll-region">
      <div class="app-taskbar__windows">
        <a
          v-for="link in homeSocialLinks"
          :key="link.id"
          class="app-taskbar__window"
          :href="link.href"
          target="_blank"
          rel="noopener noreferrer"
          :aria-label="t(link.labelKey)"
          :title="t(link.labelKey)"
        >
          <img class="app-taskbar__social-icon" :src="link.icon" alt="" aria-hidden="true">
          <span>{{ t(link.labelKey) }}</span>
        </a>
      </div>

      <span class="app-taskbar__icp">{{ t(textKeys.homeIcpRecord) }}</span>
    </div>

    <button
      type="button"
      class="app-taskbar__clock"
      :aria-label="t(textKeys.homeDesktopClock)"
      @pointerenter="expectThemeToggle"
      @focus="expectThemeToggle"
      @click="toggleTheme"
    >
      <span class="app-taskbar__mode" aria-hidden="true">
        <span class="app-taskbar__mode-icon app-taskbar__mode-icon--day" :style="modeIconStyle(sunIcon)"></span>
        <span class="app-taskbar__mode-icon app-taskbar__mode-icon--night" :style="modeIconStyle(moonIcon)"></span>
      </span>
      <span>{{ eorzeaTime }}</span>
      <span class="app-taskbar__command" aria-hidden="true">{{ t(textKeys.homeTimeCommand) }}</span>
    </button>
  </nav>
</template>

<script setup lang="ts">
import { type CSSProperties } from 'vue'
// 以下 import 仅供已注释的“入梦”开始按钮使用，暂保留注释
// import { RouterLink } from 'vue-router'
// import pixelSparklesIcon from '@/assets/icons/pixelarticons/sparkles.svg'
import moonIcon from '@/assets/icons/moon.svg'
import sunIcon from '@/assets/icons/sun-alt.svg'
// import { siteRoutes } from '@/config/site'
import { siteSocialLinks } from '@/config/socialLinks'
import { homeTextKeys as textKeys } from '@/locales/keys/home'
import { homeUiMessages } from '@/locales/modules/home'
import { loadMessages, useLocale } from '@/stores/locale'
import { useTheme } from '@/stores/theme'
import { useHomeAdventureClock } from '@/pages/home/composables/useHomeAdventureClock'

loadMessages(homeUiMessages)

const { t } = useLocale()
const { current: themeMode, expectThemeToggle, setThemeMode } = useTheme()

const { eorzeaTime } = useHomeAdventureClock()

const homeSocialLinks = siteSocialLinks.map((link) => ({
  ...link,
  labelKey: `home.social.${link.id}`
}))

function toggleTheme() {
  setThemeMode(themeMode.value === 'night' ? 'day' : 'night')
}

// 以下 helper 仅供已注释的“入梦”开始按钮使用，暂保留注释
// function pixelIconStyle(icon: string): CSSProperties {
//   return { '--app-taskbar-icon-url': `url("${icon}")` } as CSSProperties
// }

function modeIconStyle(icon: string): CSSProperties {
  return { '--app-taskbar-mode-icon-url': `url("${icon}")` } as CSSProperties
}
</script>

<style scoped>
/* ---- Taskbar Container ---- */
.app-taskbar {
  --ns-font-ui: var(--ns-font-pixel);
  --ns-font-data: var(--ns-font-pixel);
  position: fixed;
  right: 0;
  bottom: 0;
  left: 0;
  z-index: 100;
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 4px;
  min-height: 28px;
  padding: 0 4px;
  border-top: var(--ns-line-width) solid var(--ns-pixel-border);
  background: var(--ns-top-nav-bg);
  font-family: var(--ns-font-pixel);
}

/* ---- Base button / link style ---- */
.app-taskbar__start,
.app-taskbar__window,
.app-taskbar__clock {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 26px;
  padding: 0 8px;
  border: 0;
  border-radius: var(--ns-radius-xs);
  background: transparent;
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 11px;
  font-weight: 900;
  line-height: 1;
  white-space: nowrap;
  text-decoration: none;
  box-shadow: none;
  cursor: pointer;
  transition:
    background var(--ns-transition-fast),
    color var(--ns-transition-fast),
    transform var(--ns-transition-fast),
    box-shadow var(--ns-transition-fast);
}

.app-taskbar__start:hover,
.app-taskbar__window:hover,
.app-taskbar__clock:hover {
  background: color-mix(in srgb, var(--ns-pixel-surface) 72%, transparent);
  color: var(--ns-color-text);
  transform: none;
  box-shadow: none;
}

.app-taskbar__start:active,
.app-taskbar__window:active,
.app-taskbar__clock:active {
  background: color-mix(in srgb, var(--ns-color-accent) 18%, var(--ns-pixel-surface));
  transform: none;
  box-shadow: none;
}

/* ---- Start button ---- */
.app-taskbar__start {
  flex: 0 0 auto;
  min-width: auto;
}

.app-taskbar__command {
  padding: 2px 4px;
  margin-left: 2px;
  color: var(--ns-color-text-muted);
  font-size: 9px;
  letter-spacing: 0.02em;
}

.app-taskbar__start-icon {
  display: block;
  flex: 0 0 auto;
  width: 16px;
  height: 16px;
  background: currentColor;
  color: var(--ns-color-accent);
  image-rendering: pixelated;
  mask: var(--app-taskbar-icon-url) center / contain no-repeat;
  -webkit-mask: var(--app-taskbar-icon-url) center / contain no-repeat;
}

/* ---- Windows area ---- */
.app-taskbar__scroll-region {
  display: flex;
  flex: 1 1 auto;
  min-width: 0;
  align-items: center;
  gap: 4px;
}

.app-taskbar__windows {
  display: flex;
  flex: 1 1 auto;
  min-width: 0;
  align-items: center;
  gap: 4px;
}

.app-taskbar__window {
  position: relative;
  flex: 0 1 auto;
  max-width: 200px;
  justify-content: flex-start;
}

.app-taskbar__window::after {
  position: absolute;
  right: 8px;
  bottom: 2px;
  left: 8px;
  height: 2px;
  border-radius: 1px;
  background: transparent;
  content: '';
}

.app-taskbar__window:hover::after,
.app-taskbar__window:focus-visible::after {
  background: var(--ns-color-accent-strong);
}

.app-taskbar__window--social img {
  width: 16px;
  height: 16px;
  flex: 0 0 auto;
  image-rendering: pixelated;
}

.app-taskbar__social-icon {
  width: 16px;
  height: 16px;
  flex: 0 0 auto;
  image-rendering: pixelated;
}

.app-taskbar__window span:last-child {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ---- ICP text ---- */
.app-taskbar__icp {
  flex: 0 0 auto;
  padding: 0 4px;
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-ui);
  font-size: 10px;
  font-weight: 900;
  line-height: 1;
  white-space: nowrap;
}

/* ---- Clock button ---- */
.app-taskbar__clock {
  flex: 0 0 auto;
  min-width: auto;
  justify-content: center;
  font-family: var(--ns-font-data);
  cursor: pointer;
}

.app-taskbar__mode {
  position: relative;
  display: block;
  flex: 0 0 auto;
  width: 16px;
  height: 16px;
}

.app-taskbar__mode-icon {
  position: absolute;
  inset: 0;
  display: block;
  width: 100%;
  height: 100%;
  background: currentColor;
  image-rendering: pixelated;
  mask: var(--app-taskbar-mode-icon-url) center / contain no-repeat;
  -webkit-mask: var(--app-taskbar-mode-icon-url) center / contain no-repeat;
}

.app-taskbar__mode-icon--day {
  color: #f5a623;
  opacity: 1;
  transition: opacity 0.3s ease;
}

.app-taskbar__mode-icon--night {
  color: #7fd9e3;
  opacity: 0;
  transition: opacity 0.3s ease;
}

:root[data-theme='night'] .app-taskbar__mode-icon--day {
  opacity: 0;
}

:root[data-theme='night'] .app-taskbar__mode-icon--night {
  opacity: 1;
}

/* ---- Responsive ---- */
@media (max-width: 640px) {
  .app-taskbar__scroll-region {
    display: flex;
    flex: 1 1 auto;
    min-width: 0;
    overflow-x: auto;
    overflow-y: hidden;
    overscroll-behavior-x: contain;
    scroll-snap-type: x proximity;
    scrollbar-width: none;
    touch-action: pan-x;
    -webkit-overflow-scrolling: touch;
  }

  .app-taskbar__scroll-region::-webkit-scrollbar {
    display: none;
  }

  .app-taskbar__windows {
    flex: 0 0 auto;
    overflow: visible;
  }

  .app-taskbar__window {
    flex: 0 0 auto;
    scroll-snap-align: start;
  }

  .app-taskbar__icp {
    scroll-snap-align: start;
  }

  .app-taskbar__clock {
    min-width: auto;
    font-size: 11px;
  }
}
</style>
