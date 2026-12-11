<template>
  <main id="main">
    <section class="page-section">
      <div class="wrap">
        <div class="error-shell">
          <span class="state-ico" aria-hidden="true">✦</span>
          <h1>Page not found</h1>
          <p>The page you asked for does not exist on this node. Check the address, or head back to the start.</p>
          <span class="btn-wrap">
            <RouterLink class="btn scalloped" to="/">
              Return home
              <i aria-hidden="true">→</i>
            </RouterLink>
          </span>
        </div>
      </div>
    </section>
  </main>
</template>
