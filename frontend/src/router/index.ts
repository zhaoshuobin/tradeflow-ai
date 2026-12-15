import { createRouter, createWebHistory } from "vue-router";

import KanbanView from "@/views/KanbanView.vue";
import KnowledgeView from "@/views/KnowledgeView.vue";
import ProductsView from "@/views/ProductsView.vue";
import WorkbenchView from "@/views/WorkbenchView.vue";

const router = createRouter({
  history: createWebHistory(),
  routes: [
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

router.afterEach((to) => {
  const pageTitle = typeof to.meta.title === "string" ? to.meta.title : "";
  document.title = pageTitle
    ? `${pageTitle} - TradeFlow AI`
    : "TradeFlow AI - 外贸智能询盘与报价工作台";
});

export default router;
