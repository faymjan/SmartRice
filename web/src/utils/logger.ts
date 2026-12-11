/**
 * 统一日志入口：与 `vue-logger-plugin` 配置一致（敏感字段脱敏、环境分级）。
 * 业务代码请使用本模块，避免直接调用 `console.*`。
 */
import appLogger from "@/plugins/logger";

export { appLogger };
export default appLogger;
