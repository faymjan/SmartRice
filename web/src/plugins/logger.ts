import { createLogger } from "vue-logger-plugin";
import type { LoggerHook } from "vue-logger-plugin";

const SENSITIVE_KEYS = ["password", "pwd", "token", "authorization", "cookie", "secret"];
const MASK_MAX_DEPTH = 6;

const isPlainObject = (value: object): boolean => {
  const tag = Object.prototype.toString.call(value);
  if (tag !== "[object Object]") {
    return false;
  }
  const proto = Object.getPrototypeOf(value);
  return proto === null || proto === Object.prototype;
};

const summarizeNonPlainObject = (value: object): string => {
  const name = value.constructor?.name;
  return name && name !== "Object" ? `[${name}]` : "[Object]";
};

const maskSensitiveValue = (
  value: unknown,
  seen = new WeakSet<object>(),
  depth = 0
): unknown => {
  if (value === null || value === undefined) {
    return value;
  }
  if (typeof value !== "object") {
    return value;
  }
  if (depth >= MASK_MAX_DEPTH) {
    return "[MaxDepth]";
  }

  const objectValue = value as object;
  if (seen.has(objectValue)) {
    return "[Circular]";
  }
  seen.add(objectValue);

  if (Array.isArray(value)) {
    return value.map((item) => maskSensitiveValue(item, seen, depth + 1));
  }

  if (!isPlainObject(objectValue)) {
    return summarizeNonPlainObject(objectValue);
  }

  const source = value as Record<string, unknown>;
  return Object.keys(source).reduce<Record<string, unknown>>((acc, key) => {
    const lowerKey = key.toLowerCase();
    acc[key] = SENSITIVE_KEYS.some((sensitive) => lowerKey.includes(sensitive))
      ? "***"
      : maskSensitiveValue(source[key], seen, depth + 1);
    return acc;
  }, {});
};

const MaskSensitiveHook: LoggerHook = {
  run(event) {
    event.argumentArray = event.argumentArray.map((arg) => maskSensitiveValue(arg));
  }
};

// Contract smoke tests run under Node/tsx, where Vite does not inject import.meta.env.
// Treat that context as non-development while preserving Vite's browser behaviour.
const isDev = import.meta.env?.DEV === true;

// create logger with options
const logger = createLogger({
  // 保持 logger 启用，通过 level 控制不同环境的输出粒度
  enabled: true,
  // 生产环境保留高优先级日志，避免 debug/info 噪音
  level: isDev ? "debug" : "warn",
  // 如需只做远程上报可关闭控制台输出并保留 hooks
  consoleEnabled: true,
  // callerInfo 开启会有额外性能开销，默认仅开发环境打开
  callerInfo: isDev,
  prefixFormat: ({ level, caller }) => {
    const now = new Date().toISOString();
    const callerPart = caller ? ` [${caller.fileName ?? "unknown"}:${caller.functionName ?? "anonymous"}:${caller.lineNumber ?? "0"}]` : "";
    return `[${now}] [${String(level).toUpperCase()}]${callerPart}`;
  },
  beforeHooks: [MaskSensitiveHook]
  // afterHooks: [ServerReportHook] // 预留：后续可接入远程日志上报
});

export default logger;

/** 与 default 相同，便于 `import { appLogger }` 在非插件处使用 */
export const appLogger = logger;
