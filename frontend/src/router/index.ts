import { createRouter, createWebHistory } from "vue-router";

import { getAuthToken } from "@/api/token";
import KanbanView from "@/views/KanbanView.vue";
import KnowledgeView from "@/views/KnowledgeView.vue";
import LoginView from "@/views/LoginView.vue";
import ProductsView from "@/views/ProductsView.vue";
import WorkbenchView from "@/views/WorkbenchView.vue";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/login",
      name: "login",
      component: LoginView,
      meta: { title: "登录", public: true },
    },
    {
      path: "/",
      redirect: "/workbench",
    },
    {
      path: "/workbench",
      name: "workbench",
      component: WorkbenchView,
      meta: { title: "询盘工作台" },
    },
    {
      path: "/products",
      name: "products",
      component: ProductsView,
      meta: { title: "产品目录库" },
    },
    {
      path: "/knowledge",
      name: "knowledge",
      component: KnowledgeView,
      meta: { title: "企业知识库" },
    },
    {
      path: "/kanban",
      name: "kanban",
      component: KanbanView,
      meta: { title: "询盘看板" },
    },
  ],
});

router.beforeEach((to) => {
  const isPublic = to.meta.public === true;
  const hasToken = Boolean(getAuthToken());

  if (!isPublic && !hasToken) {
    return { name: "login" };
  }
  if (isPublic && hasToken && to.name === "login") {
    return { name: "workbench" };
  }
  return true;
});

router.afterEach((to) => {
  const pageTitle = typeof to.meta.title === "string" ? to.meta.title : "";
  document.title = pageTitle
    ? `${pageTitle} - TradeFlow AI`
    : "TradeFlow AI - 外贸智能询盘与报价工作台";
});

export default router;
