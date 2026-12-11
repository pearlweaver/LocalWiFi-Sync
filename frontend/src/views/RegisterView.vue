<script setup>
import { onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import FormField from "../components/FormField.vue";
import ScallopedButton from "../components/ScallopedButton.vue";
import { ApiError } from "../api/client";
import { register } from "../session/session";

const router = useRouter();

const name = ref("");
const email = ref("");
const password = ref("");
const phone = ref("");
const errors = ref({});
const formError = ref("");
const busy = ref(false);
const nameInput = ref(null);

onMounted(() => {
  nameInput.value?.focus();
});

async function submit() {
  errors.value = {};
  formError.value = "";
  busy.value = true;
  try {
    await register({
      name: name.value,
      email: email.value,
      password: password.value,
      ...(phone.value ? { phone: phone.value } : {}),
    });
    await router.push("/account");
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
          <h1>Create account</h1>
          <p class="auth-note">Your name identifies you on every network. Your phone number is optional and encrypted at rest.</p>

          <form novalidate @submit.prevent="submit">
            <div class="auth-fields">
              <FormField
                id="name"
                ref="nameInput"
                v-model="name"
                label="Name"
                autocomplete="name"
                :error="errors.name"
                required
              />
              <FormField
                id="email"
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
                label="Password (min 12 chars)"
                type="password"
                autocomplete="new-password"
                hint="At least 12 characters."
                :error="errors.password"
                required
              />
              <FormField
                id="phone"
                v-model="phone"
                label="Phone (optional, encrypted)"
                type="tel"
                autocomplete="tel"
                hint="7 to 15 digits with an optional leading +."
                :error="errors.phone"
              />
            </div>

            <p v-if="formError" class="form-status err" role="status" aria-live="polite">
              {{ formError }}
            </p>

            <div class="auth-actions">
              <ScallopedButton type="submit" :disabled="busy">
                {{ busy ? "Creating account…" : "Register" }}
                <i aria-hidden="true">→</i>
              </ScallopedButton>
              <RouterLink class="auth-link" to="/login">Already have an account? Sign in</RouterLink>
            </div>
          </form>
        </div>
      </div>
    </section>
  </main>
</template>
