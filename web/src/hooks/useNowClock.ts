/*
 * 顶部时间显示通用 Hook
 * 依赖 @vueuse/core 的 useNow / useDateFormat，用于在页面中实时展示当前日期和时间。
 */
import { computed } from 'vue';
import { useDateFormat, useNow } from '@vueuse/core';

export const useNowClock = () => {
  const now = useNow();

  // 日期（中文展示）：YYYY年MM月DD日
  const dateText = useDateFormat(now, 'YYYY年MM月DD日');
  // 日期（ISO）：YYYY-MM-DD（如需接口入参/日志展示可用）
  const dateTextISO = useDateFormat(now, 'YYYY-MM-DD');
  // 时间：HH:mm:ss
  const timeText = useDateFormat(now, 'HH:mm:ss');

  // 如果后续需要其它格式，可以在这里继续扩展
  const fullText = computed(() => `${dateText.value} ${timeText.value}`);

  return {
    now,
    dateText,
    dateTextISO,
    timeText,
    fullText,
  };
};

