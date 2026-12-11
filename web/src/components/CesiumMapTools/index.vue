<template>
  <div>
    <div class="z-50 flex flex-row items-end gap-3">
      <!-- 左下角工具条（缩小/放大/重置/图层） -->
      <div class="map-toolbar flex flex-col overflow-hidden rounded-[10px]" role="toolbar" aria-label="地图工具条">
        <button v-for="_tool in visibleTools" :key="_tool.command" class="map-toolbar__btn" type="button"
          :title="_tool.title" :aria-label="_tool.title" :disabled="_tool.disabled" @click="handleClick(_tool)">
          <component :is="_tool.icon"></component>
        </button>
      </div>

      <transition name="layer-panel-slide">
        <div v-if="layerPanelVisible" class="layer-panel w-[220px] overflow-hidden rounded-[10px]">
          <div class="layer-panel__header">
            <span>{{ panelTitle }}</span>
            <button type="button" class="layer-panel__close" aria-label="关闭图层面板" @click="layerPanelVisible = false">
              <i class="fas fa-times"></i>
            </button>
          </div>
          <div class="layer-panel__list flex flex-row flex-wrap">
            <button v-for="_layer in layerList" :key="_layer.type" type="button" class="layer-panel__item"
              :class="{ 'is-active': getActiveLayerType() === _layer.type }" :title="_layer.name"
              @click="handleLayerSelect(_layer)">
              <span v-if="_layer.iconClass" class="layer-panel__icon-wrap">
                <i :class="_layer.iconClass"></i>
              </span>
              <img v-else class="layer-panel__thumb" :src="_layer.image" :alt="_layer.name" />
              <span class="layer-panel__name">{{ _layer.name }}</span>
            </button>
          </div>
        </div>
      </transition>

      <transition name="layer-panel-slide">
        <poi-search-panel v-if="placePanelVisible" :get-viewer="props.getViewer" @close="placePanelVisible = false" />
      </transition>

      <transition name="layer-panel-slide">
        <drive-plan-panel v-if="drivePanelVisible" :get-viewer="props.getViewer" @close="drivePanelVisible = false" />
      </transition>
      <transition name="layer-panel-slide">
        <scene-effects-panel
          v-if="sceneEffectsPanelVisible"
          :get-viewer="props.getViewer"
          @close="sceneEffectsPanelVisible = false"
        />
      </transition>
      <transition name="layer-panel-slide">
        <district-locate-panel
          v-show="districtPanelVisible"
          :get-viewer="props.getViewer"
          @close="districtPanelVisible = false"
        />
      </transition>
    </div>
    <transition name="capture-flash">
      <div v-if="captureFlashVisible" class="capture-flash-overlay" aria-hidden="true"></div>
    </transition>
  </div>
</template>
<script setup lang="ts">
import { Viewer } from 'cesium';
import { appLogger } from '@/utils/logger';
import { CesiumMapLayerItem, CesiumMapToolItem, zoomIn, zoomOut, resetView, toggleLayers, measureAction, saveScene } from '.';
import { computed, h, ref } from 'vue';
import VecImg from '@/assets/images/vec.png';
import ImgImg from '@/assets/images/img.png';
import TerImg from '@/assets/images/ter.png';
import PoiSearchPanel from './PoiSearchPanel.vue';
import DrivePlanPanel from './DrivePlanPanel.vue';
import SceneEffectsPanel from './SceneEffectsPanel.vue';
import DistrictLocatePanel from './DistrictLocatePanel.vue';


interface IProps {
  getViewer?: () => Viewer | undefined;
  list?: CesiumMapToolItem[];
}

const props = withDefaults(defineProps<IProps>(), {
  viewer: undefined,
  list: () => ([
    {
      command: 'zoomOut',
      icon: h('i', { class: 'fas fa-search-plus' }),
      title: '放大地图',
      tooltip: '放大地图',
      click: (_self: CesiumMapToolItem, _viewer?: Viewer) => zoomOut(_viewer),
      disabled: false,
      visible: true,
    },
    {
      command: 'zoomIn',
      icon: h('i', { class: 'fas fa-search-minus' }),
      title: '缩小地图',
      tooltip: '缩小地图',
      click: (_self: CesiumMapToolItem, _viewer?: Viewer) => zoomIn(_viewer),
      disabled: false,
      visible: true,
    },
    {
      command: 'sceneEffects',
      icon: h('i', { class: 'fas fa-wand-magic-sparkles' }),
      title: '场景特效',
      tooltip: '场景特效',
      click: (_self: CesiumMapToolItem, _viewer?: Viewer) => { },
      disabled: false,
      visible: true,
    },
    {
      command: 'districtLocate',
      icon: h('i', { class: 'fas fa-draw-polygon' }),
      title: '区划定位',
      tooltip: '区划定位',
      click: (_self: CesiumMapToolItem, _viewer?: Viewer) => { },
      disabled: false,
      visible: true,
    },
    {
      command: 'placeSearch',
      icon: h('i', { class: 'fas fa-search' }),
      title: '地名搜索',
      tooltip: '地名搜索',
      click: (_self: CesiumMapToolItem, _viewer?: Viewer) => { },
      disabled: false,
      visible: true,
    },
    {
      command: 'drivePlan',
      icon: h('i', { class: 'fas fa-car' }),
      title: '驾车规划',
      tooltip: '驾车规划',
      click: (_self: CesiumMapToolItem, _viewer?: Viewer) => { },
      disabled: false,
      visible: true,
    },
    {
      command: 'toggleLayers',
      icon: h('i', { class: 'fas fa-layer-group' }),
      title: '图层切换',
      tooltip: '图层切换',
      click: (_self: CesiumMapToolItem, _viewer?: Viewer) => toggleLayers(_self, _viewer),
      disabled: false,
      visible: true,
      layers: [
        {
          image: ImgImg,
          type: 'img',
          name: '影像地图'
        },
        {
          image: VecImg,
          type: 'vec',
          name: '矢量地图'
        },
        {
          image: TerImg,
          type: 'ter',
          name: '地形图'
        }
      ] as CesiumMapLayerItem[]
    },
    {
      command: 'measureTool',
      icon: h('i', { class: 'fas fa-ruler-combined' }),
      title: '量测工具',
      tooltip: '量测工具',
      click: (_self: CesiumMapToolItem, _viewer?: Viewer) => measureAction(_self, _viewer),
      disabled: false,
      visible: true,
      layers: [
        {
          iconClass: 'fas fa-ruler-horizontal',
          type: 'line',
          name: '距离量测'
        },
        {
          iconClass: 'fas fa-draw-polygon',
          type: 'area',
          name: '面积量测'
        },
        {
          iconClass: 'fas fa-ruler-combined',
          type: 'triangle',
          name: '三角量测'
        },
        {
          iconClass: 'fas fa-location-crosshairs',
          type: 'coordinate',
          name: '坐标量测'
        },
        {
          iconClass: 'fas fa-mountain',
          type: 'elevation',
          name: '高程量测'
        },
        {
          iconClass: 'fas fa-eraser',
          type: 'clear',
          name: '清除量测'
        }
      ] as CesiumMapLayerItem[]
    },
    {
      command: 'saveScene',
      icon: h('i', { class: 'fas fa-camera' }),
      title: '保存场景',
      tooltip: '保存场景',
      click: (_self: CesiumMapToolItem, _viewer?: Viewer) => saveScene(_viewer),
      disabled: false,
      visible: true,
    },
    {
      command: 'resetView',
      icon: h('i', { class: 'fas fa-crosshairs' }),
      title: '视图重置',
      tooltip: '视图重置',
      click: (_self: CesiumMapToolItem, _viewer?: Viewer) => resetView(_viewer),
      disabled: false,
      visible: true,
    }
  ] as any[])
});

const layerPanelVisible = ref(false);
const placePanelVisible = ref(false);
const drivePanelVisible = ref(false);
const sceneEffectsPanelVisible = ref(false);
const districtPanelVisible = ref(false);
const panelToolCommand = ref('');
const activeLayerTypeMap = ref<Record<string, string>>({});
const captureFlashVisible = ref(false);
let captureFlashTimer: ReturnType<typeof setTimeout> | null = null;

const visibleTools = computed(() => props.list.filter((item) => item.visible));
const panelTool = computed(() => props.list.find((item) => item.command === panelToolCommand.value));
const layerList = computed<CesiumMapLayerItem[]>(() => panelTool.value?.layers || []);
const panelTitle = computed(() => panelTool.value?.title || '配置面板');

const handleClick = (_tool: CesiumMapToolItem) => {
  appLogger.debug('handleClick::', _tool);
  if (_tool.disabled) return;
  if (_tool.command === 'placeSearch') {
    placePanelVisible.value = !placePanelVisible.value;
    drivePanelVisible.value = false;
    districtPanelVisible.value = false;
    layerPanelVisible.value = false;
    return;
  }
  if (_tool.command === 'drivePlan') {
    drivePanelVisible.value = !drivePanelVisible.value;
    placePanelVisible.value = false;
    sceneEffectsPanelVisible.value = false;
    districtPanelVisible.value = false;
    layerPanelVisible.value = false;
    return;
  }
  if (_tool.command === 'sceneEffects') {
    sceneEffectsPanelVisible.value = !sceneEffectsPanelVisible.value;
    placePanelVisible.value = false;
    drivePanelVisible.value = false;
    districtPanelVisible.value = false;
    layerPanelVisible.value = false;
    return;
  }
  if (_tool.command === 'districtLocate') {
    districtPanelVisible.value = !districtPanelVisible.value;
    placePanelVisible.value = false;
    drivePanelVisible.value = false;
    sceneEffectsPanelVisible.value = false;
    layerPanelVisible.value = false;
    return;
  }
  if (_tool.layers?.length) {
    if (panelToolCommand.value === _tool.command) {
      layerPanelVisible.value = !layerPanelVisible.value;
    } else {
      panelToolCommand.value = _tool.command;
      layerPanelVisible.value = true;
      placePanelVisible.value = false;
      drivePanelVisible.value = false;
      sceneEffectsPanelVisible.value = false;
      districtPanelVisible.value = false;
    }
    return;
  }
  if (_tool.command === 'saveScene') {
    triggerCaptureFlash();
  }
  layerPanelVisible.value = false;
  placePanelVisible.value = false;
  drivePanelVisible.value = false;
  sceneEffectsPanelVisible.value = false;
  districtPanelVisible.value = false;
  appLogger.debug('_tool?.click::', _tool?.click, props.getViewer?.());
  _tool?.click(_tool, props.getViewer?.());
}

const handleLayerSelect = (_layer: CesiumMapLayerItem) => {
  const _self = panelTool.value;
  if (!_self || !_self.click) return;
  activeLayerTypeMap.value[_self.command] = _layer.type === 'clear' ? '' : _layer.type;
  _self.click(
    {
      ..._self,
      layers: [_layer]
    },
    props.getViewer?.()
  );
  if (_self.command === 'measureTool') {
    layerPanelVisible.value = false;
  }
}

const getActiveLayerType = () => {
  return panelToolCommand.value ? activeLayerTypeMap.value[panelToolCommand.value] || '' : '';
}

const triggerCaptureFlash = () => {
  captureFlashVisible.value = false;
  if (captureFlashTimer) {
    clearTimeout(captureFlashTimer);
  }
  requestAnimationFrame(() => {
    captureFlashVisible.value = true;
    captureFlashTimer = setTimeout(() => {
      captureFlashVisible.value = false;
      captureFlashTimer = null;
    }, 180);
  });
}

</script>
<style scoped lang="scss">
.map-toolbar {
  background: rgba(12, 28, 42, 0.9);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(64, 158, 255, 0.6);
  box-shadow:
    0 8px 32px rgba(0, 0, 0, 0.4),
    0 0 0 1px rgba(64, 158, 255, 0.3),
    inset 0 0 20px rgba(64, 158, 255, 0.08);
  isolation: isolate;
}

.map-toolbar__btn {
  width: 44px;
  height: 44px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: rgba(230, 240, 255, 0.92);
  background: transparent;
  border: 0;
  cursor: pointer;
  transition:
    background-color 160ms ease,
    color 160ms ease,
    transform 160ms ease,
    box-shadow 160ms ease;

  &+& {
    border-top: 1px solid rgba(64, 158, 255, 0.28);
  }

  &:hover {
    background: rgba(0, 30, 50, 0.5);
    color: rgba(255, 255, 255, 1);
    box-shadow: inset 0 0 16px rgba(64, 158, 255, 0.12);
  }

  &:active {
    transform: translateY(0.5px) scale(0.98);
    background: rgba(64, 158, 255, 0.2);
  }

  &:focus-visible {
    outline: 2px solid rgba(64, 158, 255, 0.55);
    outline-offset: 2px;
  }

  i {
    font-size: 16px;
    line-height: 1;
    filter: drop-shadow(0 0 6px rgba(64, 158, 255, 0.45));
  }
}

.layer-panel {
  background: rgba(12, 28, 42, 0.9);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(64, 158, 255, 0.6);
  box-shadow:
    0 8px 32px rgba(0, 0, 0, 0.4),
    0 0 0 1px rgba(64, 158, 255, 0.3),
    inset 0 0 20px rgba(64, 158, 255, 0.08);

  &__header {
    height: 42px;
    padding: 0 10px 0 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: rgba(230, 240, 255, 0.95);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.04em;
    border-bottom: 1px solid rgba(64, 158, 255, 0.28);
    text-shadow: 0 0 6px rgba(64, 158, 255, 0.35);
  }

  &__total {
    margin-left: 4px;
    color: rgba(160, 205, 255, 0.95);
    font-weight: 500;
  }

  &__close {
    width: 24px;
    height: 24px;
    border: 0;
    border-radius: 6px;
    color: rgba(230, 240, 255, 0.85);
    background: transparent;
    cursor: pointer;
    transition: background-color 150ms ease, color 150ms ease;

    &:hover {
      background: rgba(64, 158, 255, 0.16);
      color: #ffffff;
    }
  }

  &__list {
    padding: 10px;
    display: flex;
    flex-direction: row;
    align-items: stretch;
    justify-content: flex-start;
    flex-wrap: wrap;
    gap: 8px;
  }

  &__item {
    flex: 0 0 calc((100% - 16px) / 3);
    width: calc((100% - 16px) / 3);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-start;
    gap: 6px;
    padding: 6px;
    border: 1px solid rgba(64, 158, 255, 0.2);
    border-radius: 8px;
    background: rgba(0, 30, 50, 0.28);
    color: rgba(230, 240, 255, 0.92);
    cursor: pointer;
    transition:
      border-color 160ms ease,
      background-color 160ms ease,
      box-shadow 160ms ease;

    &:hover {
      border-color: rgba(64, 158, 255, 0.5);
      background: rgba(0, 30, 50, 0.52);
      box-shadow: inset 0 0 14px rgba(64, 158, 255, 0.14);
    }

    &.is-active {
      border-color: rgba(64, 158, 255, 0.85);
      background: rgba(64, 158, 255, 0.14);
      box-shadow:
        0 0 0 1px rgba(64, 158, 255, 0.35),
        inset 0 0 18px rgba(64, 158, 255, 0.16);
    }
  }

  &__thumb {
    width: 56px;
    height: 40px;
    object-fit: cover;
    border-radius: 6px;
    border: 1px solid rgba(64, 158, 255, 0.35);
    flex-shrink: 0;
  }

  &__icon-wrap {
    width: 56px;
    height: 40px;
    border-radius: 6px;
    border: 1px solid rgba(64, 158, 255, 0.35);
    background: linear-gradient(180deg, rgba(64, 158, 255, 0.2) 0%, rgba(0, 30, 50, 0.36) 100%);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;

    i {
      font-size: 18px;
      color: rgba(230, 240, 255, 0.95);
      text-shadow: 0 0 8px rgba(64, 158, 255, 0.45);
    }
  }

  &__name {
    font-size: 12px;
    line-height: 1.2;
    text-align: center;
    white-space: nowrap;
  }
}

.layer-panel-slide-enter-active,
.layer-panel-slide-leave-active {
  transition: all 220ms ease;
}

.layer-panel-slide-enter-from,
.layer-panel-slide-leave-to {
  opacity: 0;
  transform: translateX(-12px);
}

.capture-flash-overlay {
  position: fixed;
  inset: 0;
  z-index: 9999;
  pointer-events: none;
  background: radial-gradient(circle at center, rgba(255, 255, 255, 0.72) 0%, rgba(255, 255, 255, 0.35) 45%, rgba(255, 255, 255, 0.08) 100%);
  mix-blend-mode: screen;
}

.capture-flash-enter-active,
.capture-flash-leave-active {
  transition: opacity 180ms ease;
}

.capture-flash-enter-from,
.capture-flash-leave-to {
  opacity: 0;
}

.capture-flash-enter-to,
.capture-flash-leave-from {
  opacity: 1;
}
</style>
