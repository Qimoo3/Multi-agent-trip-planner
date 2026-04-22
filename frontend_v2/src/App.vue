<template>
  <div id="app">
    <a-layout class="app-layout">
      <a-layout-header class="app-header">
        <div class="header-brand">
          <span class="brand-icon">
            <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" width="28" height="28">
              <path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7z" fill="currentColor"/>
              <circle cx="12" cy="9" r="2.5" fill="white"/>
            </svg>
          </span>
          <span class="brand-title">智能旅行助手</span>
        </div>
        <div class="header-tagline">AI驱动的个性化旅行规划</div>
      </a-layout-header>

      <a-layout-content class="app-content">
        <router-view />
      </a-layout-content>

      <a-layout-footer class="app-footer">
        <div class="footer-inner">
          <span class="footer-copy">智能旅行助手 &copy; {{ new Date().getFullYear() }}</span>
          <span class="footer-divider">|</span>
          <span class="footer-tech">基于 LangGraph + MCP 架构</span>
        </div>
      </a-layout-footer>
    </a-layout>
  </div>
</template>

<script setup lang="ts">
</script>

<style>
:root {
  --font-display: 'Noto Serif SC', 'Georgia', serif;
  --font-body: 'Noto Sans SC', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;

  --color-ink: #1a1a2e;
  --color-slate: #16213e;
  --color-accent: #0f3460;
  --color-warm: #e94560;
  --color-cream: #faf9f6;
  --color-paper: #ffffff;
  --color-muted: #8b8b9a;
  --color-border: rgba(26, 26, 46, 0.08);
}

#app {
  font-family: var(--font-body);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  color: var(--color-ink);
}

.app-layout {
  min-height: 100vh;
  background: var(--color-cream);
}

.app-header {
  background: var(--color-ink) !important;
  padding: 0 48px;
  height: 64px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid rgba(255,255,255,0.06);
  position: sticky;
  top: 0;
  z-index: 100;
  backdrop-filter: blur(12px);
}

.header-brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand-icon {
  color: var(--color-warm);
  display: flex;
  align-items: center;
  justify-content: center;
}

.brand-title {
  font-family: var(--font-display);
  color: #ffffff;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 1px;
}

.header-tagline {
  color: var(--color-muted);
  font-size: 13px;
  font-weight: 400;
  letter-spacing: 0.5px;
}

.app-content {
  background: var(--color-cream);
}

.app-footer {
  background: var(--color-paper) !important;
  border-top: 1px solid var(--color-border);
  padding: 20px 48px;
  text-align: center;
}

.footer-inner {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  color: var(--color-muted);
  font-size: 13px;
}

.footer-divider {
  opacity: 0.4;
}

.footer-tech {
  font-weight: 500;
  color: var(--color-accent);
}
</style>
