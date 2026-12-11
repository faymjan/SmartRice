import type * as echarts from 'echarts';

type CarouselOpts = {
  /** 轮播间隔（ms） */
  interval?: number;
  /** 默认轮播第几个系列 */
  seriesIndex?: number;
  /** 开始时是否立刻显示一次 tooltip */
  immediate?: boolean;
};

/**
 * ECharts tooltip 自动轮播（鼠标悬浮时暂停，移出后继续）
 *
 * - 使用 dispatchAction({ type:'showTip' }) 按 dataIndex 轮播
 * - 监听 echarts 的 mouseover/globalout 事件实现暂停/恢复
 */
export function useEchartsTooltipCarousel(opts: CarouselOpts = {}) {
  const interval = opts.interval ?? 2000;
  const seriesIndex = opts.seriesIndex ?? 0;
  const immediate = opts.immediate ?? true;

  let timer: number | undefined;
  let paused = false;
  let currentIndex = -1;
  let removeListeners: (() => void) | undefined;

  const stop = () => {
    if (timer !== undefined) {
      window.clearInterval(timer);
      timer = undefined;
    }
  };

  const start = (chart: echarts.ECharts, dataLen: number) => {
    stop();
    if (!chart || dataLen <= 0) return;

    const show = (idx: number) => {
      chart.dispatchAction({
        type: 'showTip',
        seriesIndex,
        dataIndex: idx
      });
      // 兼容某些主题：同时高亮点
      chart.dispatchAction({ type: 'highlight', seriesIndex, dataIndex: idx });
    };

    const downplay = (idx: number) => {
      chart.dispatchAction({ type: 'downplay', seriesIndex, dataIndex: idx });
    };

    if (immediate) {
      currentIndex = (currentIndex + 1) % dataLen;
      show(currentIndex);
    }

    timer = window.setInterval(() => {
      if (paused) return;
      if (currentIndex >= 0) downplay(currentIndex);
      currentIndex = (currentIndex + 1) % dataLen;
      show(currentIndex);
    }, interval);

    // hover 暂停；移出恢复（globalout：鼠标离开图表区域）
    const onMouseOver = () => {
      paused = true;
    };
    const onGlobalOut = () => {
      paused = false;
    };
    chart.on('mouseover', onMouseOver);
    chart.on('globalout', onGlobalOut);

    removeListeners = () => {
      chart.off('mouseover', onMouseOver);
      chart.off('globalout', onGlobalOut);
    };
  };

  const dispose = () => {
    stop();
    removeListeners?.();
    removeListeners = undefined;
  };

  return { start, stop, dispose };
}

