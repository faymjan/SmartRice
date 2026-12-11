/*
 * @Author: Xi Weidong
 * @Date: 2026-01-18 15:52:14
 * @LastEditors: xiweidong 1324156920@qq.com
 * @LastEditTime: 2026-02-03 14:45:22
 * @Description:
 * @FilePath: \web-app\src\main.ts
 */
import { createApp } from "vue";
import "element-plus/dist/index.css";
import "element-plus/theme-chalk/dark/css-vars.css";
import * as ElementPlusIconsVue from "@element-plus/icons-vue";
import "uno.css";
import DisableDevtool from "disable-devtool";
import directives from "./plugins/directives";
import logger from "./plugins/logger";

import App from "./App.vue";
import router from "./router";
import store from "./store";
import "./permission";
import "./styles/main.scss";

if (import.meta.env.PROD) {
  // 禁用所有一切可以进入开发者工具的方法，防止通过开发者工具进行的 ‘代码搬运’
  DisableDevtool({
    disableSelect: true,
    disableCopy: true,
    disableCut: true,
    disablePaste: true
  });
}

console.log('import;:',import.meta.env)

const app = createApp(App);

//注册自定义指令
directives(app);

// 注册所有 Element Plus 图标
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component);
}

app.use(logger);
app.use(store);
app.use(router);

app.mount("#app");
