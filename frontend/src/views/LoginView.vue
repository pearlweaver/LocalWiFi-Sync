<script setup>
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import FormField from "../components/FormField.vue";
import ScallopedButton from "../components/ScallopedButton.vue";
import { ApiError } from "../api/client";
import { login } from "../session/session";

const route = useRoute();
const router = useRouter();

const email = ref("");
const password = ref("");
const errors = ref({});
const formError = ref("");
const busy = ref(false);
const emailInput = ref(null);

const expired = computed(() => route.query.expired === "1");

onMounted(() => {
  emailInput.value?.focus();
});

async function submit() {
  errors.value = {};
  formError.value = "";
  busy.value = true;
  try {
    await login(email.value, password.value);
    const redirect = typeof route.query.redirect === "string" ? route.query.redirect : "";
    await router.push(redirect.startsWith("/") ? redirect : "/networks");
  } catch (error) {
    if (error instanceof ApiError && error.fields) {
      errors.value = error.fields;
    } else if (error instanceof ApiError) {
      formError.value = error.message;
    } else {
      formError.value = "The server did not answer.";
    }
  } finally {
    busy.value = false;
  }
}
</script>

<template>
  <main id="main">
    <section class="page-section">
      <div class="wrap">
        <div class="auth-shell">
          <h1>Sign in</h1>
          <p class="auth-note">Your session is kept in an HttpOnly cookie. No token is stored in this browser tab.</p>

          <p v-if="expired" class="form-status" role="status" aria-live="polite">
            Session expired, sign in again.
          </p>

          <form novalidate @submit.prevent="submit">
            <div class="auth-fields">
              <FormField
                id="email"
                ref="emailInput"
                v-model="email"
                label="Email"
                type="email"
                autocomplete="email"
                :error="errors.email"
                required
              />
              <FormField
                id="password"
                v-model="password"
                label="Password"
                type="password"
                autocomplete="current-password"
                :error="errors.password"
                required
              />
            </div>

            <p v-if="formError" class="form-status err" role="status" aria-live="polite">
              {{ formError }}
            </p>

            <div class="auth-actions">
              <ScallopedButton type="submit" :disabled="busy">
                {{ busy ? "Signing in…" : "Log in" }}
                <i aria-hidden="true">→</i>
              </ScallopedButton>
              <RouterLink class="auth-link" to="/register">Need an account? Register</RouterLink>
            </div>
          </form>
        </div>
      </div>
    </section>
  </main>
</template>
