/*
 * @Author: xiweidong 1324156920@qq.com
 * @Date: 2026-02-03 08:49:08
 * @LastEditors: xiweidong 1324156920@qq.com
 * @LastEditTime: 2026-02-03 11:40:35
 * @FilePath: \GeoShowHub\web-app\src\utils\request.ts
 * @Description: 这是默认设置,请设置`customMade`, 打开koroFileHeader查看配置 进行设置: https://github.com/OBKoro1/koro1FileHeader/wiki/%E9%85%8D%E7%BD%AE
 */
import axios from "axios";
import { appLogger } from "@/utils/logger";
import { getToken, removeToken } from "./auth";
import { HttpStatus } from "@/enums";
import errorCode from "./errorCode";
import { ElMessage, ElNotification, ElMessageBox } from "element-plus";
import { useUserStore } from "@/store/modules/user";
import EventBus, { EventType } from "./event-bus";

// 是否显示重新登录
export const isRelogin = { show: false };

axios.defaults.headers['Content-Type'] = 'application/json;charset=utf-8';
const request = axios.create({
  // 兜底为 /api，避免环境变量缺失时请求绕过 vite 代理
  baseURL: import.meta.env.VITE_BASE_API || "/api",
  timeout: 1000 * 60,
});

// 添加请求拦截器
request.interceptors.request.use(
  function (config) {
    // 在发送请求之前做些什么
    //1.获取是否需要携带token的标记值
    const _isToken: boolean = config.headers["isToken"];
    if (_isToken === undefined || _isToken === true) {
      //获取token
      const _tokenValue: string | null = getToken() || '';
      //配置请求头
      config.headers["Authorization"] = "Bearer " + _tokenValue;
    }

    return config;
  },
  function (error) {
    // 对请求错误做些什么
    return Promise.reject(error);
  },
);

// 添加响应拦截器
request.interceptors.response.use(
  function (response) {
    // 2xx 范围内的状态码都会触发该函数。
    // 未设置状态码则默认成功状态
    const code = response.data?.code ?? response.data?.data?.code ?? HttpStatus.OK;
    // 获取错误信息
    const msg = errorCode[code] || response.data?.msg || response.data?.data?.msg || errorCode["default"];
    appLogger.debug("##响应拦截器::", code, msg);
    // 二进制数据则直接返回
    if (
      response.request.responseType === "blob" ||
      response.request.responseType === "arraybuffer"
    ) {
      return response.data;
    }
    if (code === HttpStatus.Unauthorized) {
      //1. 未登录/Token过期（401）
      // 清除本地存储的 Token（和登录时的存储位置保持一致）
      removeToken();

      // 检测是否为管理页面
      const isAdminPage = window.location.pathname.startsWith('/admin');

      if (isAdminPage) {
        // 管理页面：清除用户状态并跳转登录
        // 避免重复提示和跳转
        if (!isRelogin.show) {
          isRelogin.show = true;

          // 清除用户状态（通过 localStorage，与 userStore 保持一致）
          localStorage.removeItem('User-IsLoggedIn');
          localStorage.removeItem('User-Info');
          localStorage.removeItem('User-Role');
          localStorage.removeItem('User-UnreadNotificationCount');

          ElMessageBox.alert('登录已过期，请重新登录', '提示', {
            confirmButtonText: '确定',
            type: 'warning',
            callback: () => {
              isRelogin.show = false;
              // 跳转到登录页，保存当前路径以便登录后返回
              const returnUrl = encodeURIComponent(window.location.pathname + window.location.search);
              window.location.href = `/login?return=${returnUrl}`;
            }
          });
        }
      } else {
        // 普通页面：自动拉起登录弹框，并给出轻提示
        if (!isRelogin.show) {
          isRelogin.show = true;
          EventBus.emit(EventType.AUTH_SHOW_LOGIN, { reason: '401' });
          ElMessage.error(msg || '请登录后访问');
          setTimeout(() => {
            isRelogin.show = false;
          }, 3000);
        }
      }

      // 抛出错误，让业务层捕获并做自定义处理
      return Promise.reject(new Error(msg));
    } else if (code === HttpStatus.Forbidden) {
      //2. 权限不足（403）：项目详情页按登录/会员/管理员分场景提示
      const currentPath = window.location.pathname;
      if (currentPath.startsWith('/projects/')) {
        const userStore = useUserStore();
        const role = userStore.userRole || userStore.userInfo?.userRole || 'guest';
        if (!userStore.isLoggedIn) {
          ElMessageBox.confirm('该内容需登录后访问，是否前往登录？', '访问受限', {
            confirmButtonText: '去登录',
            cancelButtonText: '取消',
            type: 'warning'
          }).then(() => {
            const returnUrl = encodeURIComponent(window.location.pathname + window.location.search);
            window.location.href = `/login?return=${returnUrl}`;
          }).catch(() => {});
        } else if (role !== 'member' && role !== 'admin') {
          ElMessage.warning('该内容为会员专享，请先升级会员');
        } else {
          ElMessage.warning('当前账号无权限访问该资源');
        }
      } else {
        ElMessage.warning(msg); // 用警告色更贴合“权限不足”场景
      }
      return Promise.reject(new Error(msg));
    } else if (code === HttpStatus.InternalServerError) {
      ElMessage({ message: msg, type: "error" });
      return Promise.reject(new Error(msg));
    } else if (code !== HttpStatus.OK) {
      ElNotification.error({ title: msg });
      return Promise.reject({ code, msg, message: msg });
    } else {
      return Promise.resolve(response.data);
    }

    // return response.data;
  },
  function (error) {
    // 超出 2xx 范围的状态码都会触发该函数。
    appLogger.warn("##响应错误处理::", error);
    const status = error?.response?.status;
    const respData = error?.response?.data;
    const bizCode = respData?.code ?? respData?.data?.code;
    const bizMsg = respData?.msg ?? respData?.data?.msg;

    if (status === HttpStatus.Unauthorized || bizCode === HttpStatus.Unauthorized) {
      removeToken();
      const isAdminPage = window.location.pathname.startsWith('/admin');
      if (isAdminPage) {
        if (!isRelogin.show) {
          isRelogin.show = true;
          localStorage.removeItem('User-IsLoggedIn');
          localStorage.removeItem('User-Info');
          localStorage.removeItem('User-Role');
          localStorage.removeItem('User-UnreadNotificationCount');
          ElMessageBox.alert('登录已过期，请重新登录', '提示', {
            confirmButtonText: '确定',
            type: 'warning',
            callback: () => {
              isRelogin.show = false;
              const returnUrl = encodeURIComponent(window.location.pathname + window.location.search);
              window.location.href = `/login?return=${returnUrl}`;
            }
          });
        }
      } else if (!isRelogin.show) {
        isRelogin.show = true;
        EventBus.emit(EventType.AUTH_SHOW_LOGIN, { reason: '401' });
        ElMessage.error(bizMsg || '请登录后访问');
        setTimeout(() => {
          isRelogin.show = false;
        }, 3000);
      }
      return Promise.reject(new Error(bizMsg || '未登录或登录已过期'));
    }

    if (status === HttpStatus.Forbidden || bizCode === HttpStatus.Forbidden) {
      ElMessage.warning(bizMsg || '当前操作没有权限');
      return Promise.reject(new Error(bizMsg || '权限不足'));
    }

    let { message } = error;
    if (message == "Network Error") {
      message = "后端接口连接异常";
    } else if (message.includes("timeout")) {
      message = "系统接口请求超时";
    } else if (message.includes("Request failed with status code")) {
      message = "系统接口" + message.substr(message.length - 3) + "异常";
    }
    ElMessage({ message: message, type: "error", duration: 5 * 1000 });
    return Promise.reject(error);
  },
);

export default request;
