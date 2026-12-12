import { createRouter, createWebHistory } from "vue-router";
import { loadSession, session } from "../session/session";
import HomeView from "../views/HomeView.vue";
import LoginView from "../views/LoginView.vue";
import RegisterView from "../views/RegisterView.vue";
import AccountView from "../views/AccountView.vue";
import RecordsView from "../views/RecordsView.vue";
import NetworksView from "../views/NetworksView.vue";
import NetworkDetailView from "../views/NetworkDetailView.vue";
import ConflictsView from "../views/ConflictsView.vue";
import ForbiddenView from "../views/ForbiddenView.vue";
import NotFoundView from "../views/NotFoundView.vue";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", name: "home", component: HomeView },
    { path: "/login", name: "login", component: LoginView, meta: { guestOnly: true } },
    { path: "/register", name: "register", component: RegisterView, meta: { guestOnly: true } },
    { path: "/account", name: "account", component: AccountView, meta: { requiresAuth: true } },
    { path: "/networks", name: "networks", component: NetworksView, meta: { requiresAuth: true } },
    { path: "/networks/:id", name: "network-detail", component: NetworkDetailView, meta: { requiresAuth: true } },
    { path: "/networks/:id/conflicts", name: "conflicts", component: ConflictsView, meta: { requiresAuth: true } },
    { path: "/records", name: "records", component: RecordsView, meta: { requiresAuth: true } },
    { path: "/forbidden", name: "forbidden", component: ForbiddenView },
    { path: "/:pathMatch(.*)*", name: "not-found", component: NotFoundView },
  ],
});

router.beforeEach(async (to) => {
  if (!session.ready) await loadSession();
  if (to.meta.requiresAuth && !session.user) {
    return { name: "login", query: { redirect: to.fullPath } };
  }
  if (to.meta.guestOnly && session.user) {
    return { name: "networks" };
  }
});

export default router;
