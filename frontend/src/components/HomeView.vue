<script setup>
const emit = defineEmits(['open-tool'])
</script>

<template>
  <section class="home-view" aria-labelledby="home-heading">
    <div class="home-hero">
      <span class="home-eyebrow">
        <span class="home-eyebrow__dot" aria-hidden="true"></span>
        Free tools · No login needed
      </span>
      <h1 id="home-heading">Every tool you need for images and PDFs in one place.</h1>
      <p class="home-lead">
        Turn images into editable text and convert PDFs into Word files in a few
        clicks. Simple, fast, and free to use — no account required.
      </p>
    </div>

    <div class="feature-grid" aria-label="ToolBox tools">
      <button
        type="button"
        class="feature-card feature-card--ocr"
        data-tool="image-to-text"
        @click="emit('open-tool', 'image-to-text')"
      >
        <span class="feature-card__top">
          <span class="tool-icon tool-icon--ocr" aria-hidden="true">
            <span class="tool-icon__tile tool-icon__tile--back">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
                <rect x="3.5" y="4.5" width="17" height="15" rx="3" />
                <circle cx="8.5" cy="9.3" r="1.4" fill="currentColor" stroke="none" />
                <path d="m5.5 16.5 4.2-4.2 3.2 3.2 2.2-2.2 3.4 3.4" stroke-linecap="round" stroke-linejoin="round" />
              </svg>
            </span>
            <span class="tool-icon__tile tool-icon__tile--front">T</span>
          </span>
          <span class="feature-card__arrow" aria-hidden="true">
            <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.9">
              <path d="M4.5 10h11M11 5.5 15.5 10 11 14.5" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </span>
        </span>

        <span class="feature-card__body">
          <strong class="feature-card__title">Image to Text</strong>
          <span class="feature-card__copy">
            Turn screenshots, receipts, signs, and scanned pages into editable
            text in Khmer, English, and 17 languages.
          </span>
        </span>
      </button>

      <button
        type="button"
        class="feature-card feature-card--pdf"
        data-tool="pdf-to-word"
        @click="emit('open-tool', 'pdf-to-word')"
      >
        <span class="feature-card__top">
          <span class="tool-icon tool-icon--pdf" aria-hidden="true">
            <span class="tool-icon__tile tool-icon__tile--back">W</span>
            <span class="tool-icon__tile tool-icon__tile--front">PDF</span>
          </span>
          <span class="feature-card__arrow" aria-hidden="true">
            <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.9">
              <path d="M4.5 10h11M11 5.5 15.5 10 11 14.5" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </span>
        </span>

        <span class="feature-card__body">
          <strong class="feature-card__title">PDF to Word</strong>
          <span class="feature-card__copy">
            Convert text-based PDFs into editable .docx files with paragraphs,
            images, tables, and layout kept close to the original.
          </span>
        </span>
      </button>
    </div>

    <section class="benefits" aria-labelledby="benefits-heading">
      <div class="benefits__header">
        <span class="section-eyebrow">Why ToolBox</span>
        <h2 id="benefits-heading">Built to be simple from the first click.</h2>
      </div>

      <div class="benefit-grid">
        <article class="benefit-card">
          <span class="benefit-card__icon benefit-card__icon--green" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M13 3.5 6.5 13H12l-1 7.5L17.5 11H12z" stroke-linejoin="round" />
            </svg>
          </span>
          <h3>No login needed</h3>
          <p>Open any tool and start working right away. Sign in only if you want a ToolBox account.</p>
        </article>

        <article class="benefit-card">
          <span class="benefit-card__icon benefit-card__icon--violet" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M12 3.5 19 6v5.3c0 4.2-2.8 7.6-7 9.2-4.2-1.6-7-5-7-9.2V6z" stroke-linejoin="round" />
              <path d="m9 12 2 2 4-4.5" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </span>
          <h3>Private by design</h3>
          <p>Images stay on this machine and PDFs convert locally on your ToolBox server. Files are not stored.</p>
        </article>

        <article class="benefit-card">
          <span class="benefit-card__icon benefit-card__icon--orange" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8">
              <path d="M4.5 6.5h9M4.5 11.5h6M4.5 16.5h7" stroke-linecap="round" />
              <path d="M15.5 4.5h4v5h-4zM14 14.5h7v5h-7z" stroke-linejoin="round" />
            </svg>
          </span>
          <h3>Made for Khmer &amp; English</h3>
          <p>Read Khmer, English, and 17 languages, with dedicated Khmer recognition for sharper results.</p>
        </article>
      </div>
    </section>

    <p class="home-footnote">No credit card. No hidden limits. Just tools that work.</p>
  </section>
</template>

<style scoped>
.home-view {
  width: min(100% - 2.5rem, 72rem);
  margin: 0 auto;
  padding: 2.8rem 0 2.5rem;
}

.home-hero {
  max-width: 56rem;
  margin: 0 auto;
  text-align: center;
}

.home-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.42rem 0.82rem;
  color: var(--ink-700);
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 700;
  box-shadow: 0 8px 20px -18px rgba(20, 25, 43, 0.4);
  backdrop-filter: blur(8px);
}

.home-eyebrow__dot {
  width: 0.45rem;
  height: 0.45rem;
  background: #1eb980;
  border-radius: 50%;
  box-shadow: 0 0 0 4px rgba(30, 185, 128, 0.14);
}

.home-hero h1 {
  margin: 1.05rem 0 0.9rem;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: clamp(2.15rem, 5vw, 3.65rem);
  font-weight: 800;
  line-height: 1.06;
  letter-spacing: -0.055em;
  text-wrap: balance;
}

.home-lead {
  max-width: 42rem;
  margin: 0 auto;
  color: var(--muted);
  font-size: clamp(0.93rem, 1.6vw, 1.05rem);
  line-height: 1.7;
}

.feature-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.25rem;
  max-width: 54rem;
  margin: 2.35rem auto 0;
}

.feature-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 1.15rem;
  width: 100%;
  min-height: 14.5rem;
  padding: 1.5rem 1.6rem 1.5rem;
  color: inherit;
  text-align: left;
  background: #fff;
  border: 1px solid rgba(20, 25, 43, 0.08);
  border-radius: 1.15rem;
  box-shadow:
    0 2px 4px rgba(20, 25, 43, 0.03),
    0 18px 40px -34px rgba(20, 25, 43, 0.28);
  transition:
    transform 0.22s ease,
    box-shadow 0.22s ease,
    border-color 0.22s ease;
}

.feature-card:hover {
  border-color: rgba(233, 78, 27, 0.28);
  box-shadow:
    0 26px 50px -30px rgba(20, 25, 43, 0.35),
    0 4px 10px rgba(20, 25, 43, 0.04);
  transform: translateY(-4px);
}

.feature-card--pdf:hover {
  border-color: rgba(52, 85, 201, 0.28);
}

.feature-card__top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.tool-icon {
  position: relative;
  display: block;
  width: 4.1rem;
  height: 3.75rem;
  flex: none;
}

.tool-icon__tile {
  position: absolute;
  display: grid;
  place-items: center;
  width: 2.5rem;
  height: 2.5rem;
  border-radius: 0.65rem;
  font-weight: 800;
  box-shadow: 0 8px 16px -10px rgba(20, 25, 43, 0.35);
}

.tool-icon__tile--back {
  top: 0;
  left: 0;
}

.tool-icon__tile--front {
  right: 0;
  bottom: 0;
  border: 3px solid #fff;
}

.tool-icon--ocr .tool-icon__tile--back {
  color: var(--accent-strong);
  background: #fff0e6;
  border: 1px solid rgba(233, 78, 27, 0.18);
}

.tool-icon--ocr .tool-icon__tile--back svg {
  width: 1.35rem;
  height: 1.35rem;
}

.tool-icon--ocr .tool-icon__tile--front {
  color: #fff;
  background: linear-gradient(135deg, #ff9a5c 0%, #ff6b3d 48%, #e94e1b 100%);
  font-family: var(--font-display);
  font-size: 1.05rem;
}

.tool-icon--pdf .tool-icon__tile--back {
  color: #2b5bd7;
  background: #eaf0ff;
  border: 1px solid rgba(52, 85, 201, 0.18);
  font-family: var(--font-display);
  font-size: 0.95rem;
}

.tool-icon--pdf .tool-icon__tile--front {
  color: #fff;
  background: linear-gradient(135deg, #ff7c6d 0%, #e5322d 100%);
  font-size: 0.64rem;
  letter-spacing: 0.03em;
}

.feature-card__arrow {
  display: grid;
  place-items: center;
  width: 2.2rem;
  height: 2.2rem;
  flex: none;
  color: var(--muted);
  background: #f7f5f0;
  border: 1px solid var(--line);
  border-radius: 999px;
  transition:
    color 0.2s ease,
    background-color 0.2s ease,
    border-color 0.2s ease,
    transform 0.2s ease;
}

.feature-card:hover .feature-card__arrow {
  color: #fff;
  background: var(--accent);
  border-color: var(--accent);
  transform: translateX(2px);
}

.feature-card--pdf:hover .feature-card__arrow {
  background: #3455c9;
  border-color: #3455c9;
}

.feature-card__arrow svg {
  width: 1rem;
  height: 1rem;
}

.feature-card__body {
  display: block;
}

.feature-card__title {
  display: block;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: 1.42rem;
  font-weight: 800;
  line-height: 1.2;
  letter-spacing: -0.03em;
}

.feature-card__copy {
  display: block;
  margin-top: 0.45rem;
  color: var(--muted);
  font-size: 0.9rem;
  line-height: 1.65;
}

.benefits {
  max-width: 60rem;
  margin: 3.3rem auto 0;
}

.benefits__header {
  margin-bottom: 1.4rem;
  text-align: center;
}

.section-eyebrow {
  color: var(--accent-strong);
  font-size: 0.7rem;
  font-weight: 750;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.benefits__header h2 {
  margin: 0.4rem 0 0;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: clamp(1.4rem, 3vw, 1.9rem);
  font-weight: 800;
  letter-spacing: -0.04em;
}

.benefit-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
}

.benefit-card {
  padding: 1.25rem 1.3rem;
  background: rgba(255, 255, 255, 0.78);
  border: 1px solid var(--line);
  border-radius: 1rem;
  box-shadow: 0 14px 30px -30px rgba(20, 25, 43, 0.35);
  backdrop-filter: blur(6px);
}

.benefit-card__icon {
  display: grid;
  place-items: center;
  width: 2.4rem;
  height: 2.4rem;
  margin-bottom: 0.85rem;
  border-radius: 0.7rem;
}

.benefit-card__icon svg {
  width: 1.25rem;
  height: 1.25rem;
}

.benefit-card__icon--green {
  color: #128f63;
  background: #eafaf3;
}

.benefit-card__icon--violet {
  color: #5146c9;
  background: #eeecff;
}

.benefit-card__icon--orange {
  color: var(--accent-strong);
  background: var(--accent-soft);
}

.benefit-card h3 {
  margin: 0;
  color: var(--ink-950);
  font-family: var(--font-display);
  font-size: 1rem;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.benefit-card p {
  margin: 0.45rem 0 0;
  color: var(--muted);
  font-size: 0.82rem;
  line-height: 1.65;
}

.home-footnote {
  margin: 2.1rem 0 0;
  color: var(--muted-light);
  font-size: 0.76rem;
  text-align: center;
}

@media (max-width: 800px) {
  .benefit-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .benefit-card {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    column-gap: 0.9rem;
    align-items: start;
  }

  .benefit-card__icon {
    grid-row: span 2;
    margin-bottom: 0;
  }

  .benefit-card p {
    margin-top: 0.25rem;
  }
}

@media (max-width: 700px) {
  .home-view {
    width: calc(100% - 2rem);
    padding: 1.9rem 0 2rem;
  }

  .feature-grid {
    grid-template-columns: minmax(0, 1fr);
    gap: 1rem;
    margin-top: 1.8rem;
  }

  .feature-card {
    min-height: 0;
    padding: 1.3rem 1.2rem 1.25rem;
  }

  .benefits {
    margin-top: 2.4rem;
  }
}

@media (max-width: 460px) {
  .home-hero h1 {
    font-size: 2.05rem;
  }

  .feature-card__title {
    font-size: 1.28rem;
  }

  .benefit-card {
    padding: 1.05rem 1rem;
  }
}

@media (prefers-reduced-motion: reduce) {
  .feature-card,
  .feature-card__arrow {
    transition: none;
  }

  .feature-card:hover {
    transform: none;
  }
}
</style>
