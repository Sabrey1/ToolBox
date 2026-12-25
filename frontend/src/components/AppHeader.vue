<script setup>
import { computed, ref, watch } from 'vue'
import BrandMark from './BrandMark.vue'

const props = defineProps({
  user: {
    type: Object,
    default: null,
  },
  restoring: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['select-tool', 'logout'])

const avatarFailed = ref(false)

watch(
  () => props.user?.avatar_url,
  () => {
    avatarFailed.value = false
  },
)

const displayName = computed(() => props.user?.name?.trim() || 'ToolBox member')

const initials = computed(() => {
  const parts = displayName.value.split(/\s+/).filter(Boolean)
  if (!parts.length) {
    return '?'
  }
  const first = parts[0][0]
  const last = parts.length > 1 ? parts[parts.length - 1][0] : ''
  return `${first}${last}`.toUpperCase()
})

const showAvatarImage = computed(
  () => Boolean(props.user?.avatar_url) && !avatarFailed.value,
)
</script>

<template>
  <header class="app-header">
    <div class="app-header__inner">
      <button
        type="button"
        class="app-brand"
        aria-label="ToolBox home"
        @click="emit('select-tool', 'home')"
      >
        <BrandMark tone="dark" />
      </button>

      <div class="app-account">
        <span v-if="restoring" class="account-loading" role="status">
          <span class="spinner" aria-hidden="true"></span>
          <span>Checking session…</span>
        </span>

        <template v-else-if="user">
          <div class="account-chip">
            <span class="account-avatar" aria-hidden="true">
              <img
                v-if="showAvatarImage"
                :src="user.avatar_url"
                alt=""
                referrerpolicy="no-referrer"
                @error="avatarFailed = true"
              />
              <span v-else>{{ initials }}</span>
            </span>
            <span class="account-copy">
              <strong class="account-name">{{ displayName }}</strong>
              <span class="account-email">{{ user.email }}</span>
            </span>
          </div>
          <button type="button" class="signout-button" @click="emit('logout')">
            <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">
              <path d="M8 3.5H5.2A1.7 1.7 0 0 0 3.5 5.2v9.6a1.7 1.7 0 0 0 1.7 1.7H8" stroke-linecap="round" />
              <path d="M12.5 6.2 16.3 10l-3.8 3.8M16 10H8" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
            <span class="signout-label">Sign out</span>
          </button>
        </template>

      </div>
    </div>
  </header>
</template>

<style scoped>
.app-header {
  position: sticky;
  top: 0;
  z-index: 50;
  background: rgba(255, 255, 255, 0.94);
  border-bottom: 1px solid rgba(20, 25, 43, 0.08);
  box-shadow: 0 8px 24px -28px rgba(20, 25, 43, 0.45);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);
}

.app-header__inner {
  display: flex;
  align-items: center;
  gap: 1rem;
  width: min(100% - 2.5rem, 72rem);
  min-height: 4.5rem;
  margin: 0 auto;
  padding: 0.65rem 0;
}

.app-brand {
  display: inline-flex;
  flex: none;
  align-items: center;
  padding: 0;
  background: none;
  border: 0;
  border-radius: 0.8rem;
}

.app-account {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  margin-left: auto;
}

.account-chip {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  min-width: 0;
  padding: 0.3rem 0.75rem 0.3rem 0.32rem;
  background: rgba(255, 255, 255, 0.75);
  border: 1px solid var(--line);
  border-radius: 999px;
}

.account-avatar {
  display: grid;
  place-items: center;
  width: 2rem;
  height: 2rem;
  flex: none;
  overflow: hidden;
  color: #fff;
  background: linear-gradient(140deg, #ff9a5c 0%, #e94e1b 100%);
  border-radius: 50%;
  font-size: 0.7rem;
  font-weight: 800;
}

.account-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.account-copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.2;
}

.account-name,
.account-email {
  max-width: 10rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.account-name {
  color: var(--ink-900);
  font-size: 0.77rem;
  font-weight: 750;
}

.account-email {
  color: var(--muted);
  font-size: 0.66rem;
  font-weight: 550;
}

.signout-button {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.58rem 0.85rem;
  color: var(--ink-800);
  background: #fff;
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 700;
  white-space: nowrap;
  transition:
    border-color 0.2s ease,
    color 0.2s ease,
    transform 0.2s ease;
}

.signout-button:hover {
  color: var(--accent-strong);
  border-color: rgba(233, 78, 27, 0.35);
  transform: translateY(-1px);
}

.signout-button svg {
  width: 0.95rem;
  height: 0.95rem;
  flex: none;
}

.account-loading {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  color: var(--muted);
  font-size: 0.78rem;
  font-weight: 650;
  white-space: nowrap;
}

.account-loading .spinner {
  width: 0.85rem;
  height: 0.85rem;
}

@media (max-width: 900px) {
  .account-email {
    display: none;
  }

  .account-chip {
    padding: 0.26rem 0.55rem 0.26rem 0.26rem;
  }
}

@media (max-width: 760px) {
  .app-header__inner {
    flex-wrap: wrap;
    gap: 0.55rem 0.75rem;
    padding: 0.65rem 0 0.7rem;
  }

  .account-name {
    max-width: 7rem;
  }

  .signout-label {
    display: none;
  }

  .signout-button {
    padding: 0.58rem 0.65rem;
  }
}

@media (max-width: 460px) {
  .app-header__inner {
    width: calc(100% - 2rem);
  }

  .account-chip {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .signout-button {
    transition: none;
  }
}
</style>
