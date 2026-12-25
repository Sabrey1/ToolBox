<script setup>
defineProps({
  tone: {
    type: String,
    default: 'dark',
    validator: (value) => ['dark', 'light'].includes(value),
  },
})
</script>

<template>
  <span class="brand" :class="`brand--${tone}`">
    <span class="brand__mark" aria-hidden="true">
      <svg viewBox="0 0 32 32" focusable="false">
        <rect x="4.5" y="10.5" width="23" height="15.5" rx="5" fill="currentColor" />
        <path
          d="M11.5 10.5V9.25A2.75 2.75 0 0 1 14.25 6.5h3.5a2.75 2.75 0 0 1 2.75 2.75v1.25"
          fill="none"
          stroke="currentColor"
          stroke-width="2.6"
          stroke-linecap="round"
        />
        <rect x="9.5" y="16.5" width="6" height="2.6" rx="1.3" fill="var(--brand-cut, #1a2238)" />
        <circle cx="21.2" cy="17.8" r="1.55" fill="var(--brand-cut, #1a2238)" />
      </svg>
    </span>
    <span class="brand__word">Tool<span>Box</span></span>
  </span>
</template>

<style scoped>
.brand {
  display: inline-flex;
  align-items: center;
  gap: 0.65rem;
  line-height: 1;
}

.brand__mark {
  display: grid;
  place-items: center;
  width: 2.5rem;
  height: 2.5rem;
  flex: none;
  color: #fff;
  background: linear-gradient(140deg, #ff9a5c 0%, #ff6b3d 48%, #ef4d2b 100%);
  border-radius: 0.85rem;
  box-shadow:
    0 8px 20px -8px rgba(239, 77, 43, 0.75),
    inset 0 1px 0 rgba(255, 255, 255, 0.28);
}

.brand__mark svg {
  width: 100%;
  height: 100%;
  display: block;
}

.brand__word {
  font-family: var(--font-display);
  font-size: 1.4rem;
  font-weight: 800;
  letter-spacing: -0.045em;
  color: var(--ink-950);
}

.brand__word span {
  color: var(--accent);
}

.brand--light .brand__word {
  color: #fff;
}

.brand--light .brand__word span {
  color: #ffb38b;
}

@media (max-width: 480px) {
  .brand__mark {
    width: 2.25rem;
    height: 2.25rem;
    border-radius: 0.75rem;
  }

  .brand__word {
    font-size: 1.28rem;
  }
}
</style>
