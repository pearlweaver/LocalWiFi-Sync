<template>
  <main id="main">
    <section class="page-section">
      <div class="wrap">
        <div class="error-shell">
          <span class="state-ico err" aria-hidden="true">!</span>
          <h1>Forbidden</h1>
          <p>You are signed in, but this area needs a role or membership you don’t have. Ask a network admin for access.</p>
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
