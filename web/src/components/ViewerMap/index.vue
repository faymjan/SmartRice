<!--
 * @Author: Xi Weidong
 * @Date: 2025-09-16 21:44:43
 * @LastEditors: Xi Weidong
 * @LastEditTime: 2026-04-12 15:23:00
 * @Description: 
 * @FilePath: \web\src\components\ViewerMap\index.vue
-->
<template>
    <div class="viewer-map-wrapper w-full h-full flex flex-col justify-between">
        <div class="container-wrapper flex-1 relative">
            <div ref="mapContainerRef" class="map-container absolute left-0 top-0 h-full w-full">
                <slot name="default"></slot>
            </div>
            <div v-if="props.showHawkeye && props.sceneMode === SceneMode.SCENE3D" class="hawkeye-container">
                <HawkeyeMap :scene-mode="SceneMode.SCENE2D" :is-debug="false" :enable-geo-nav="false" @map-init="handleHawkeyeInit" />
            </div>
        </div>
    </div>

</template>

<script lang="ts" setup>
import { Viewer, SceneMode } from 'cesium';
import 'cesium/Build/Cesium/Widgets/widgets.css';
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import { appLogger } from '@/utils/logger';
import MapViewer, { syncViewer } from './MapViewer';
import HawkeyeMap from './HawkeyeMap.vue';

//emits
interface IEmits {
    (e: 'map-init', viewer: Viewer, sceneMode: SceneMode): void;
    (e: 'map-destroy'): void;
}
//IProps
interface IProps {
    sceneMode: SceneMode;
    isDebug?: boolean;
    showHawkeye?: boolean;
    enableGeoNav?: boolean;
}

const emits = defineEmits<IEmits>();
const props = withDefaults(defineProps<IProps>(), {
    sceneMode: SceneMode.SCENE3D,
    isDebug: import.meta.env.DEV,
    showHawkeye: true,
    enableGeoNav: true
}
);

const mapContainerRef = ref<HTMLElement | null>(null);
let mapViewer: MapViewer | undefined;
let mainViewer: Viewer | undefined;
let hawkeyeViewer: Viewer | undefined;

const trySyncViewer = () => {
    if (props.sceneMode !== SceneMode.SCENE3D) return;
    if (!mainViewer || !hawkeyeViewer) return;
    syncViewer(mainViewer, hawkeyeViewer);
}

const handleHawkeyeInit = (viewer: Viewer) => {
    hawkeyeViewer = viewer;
    trySyncViewer();
}

onMounted(async () => {
    await nextTick();
    if (!mapContainerRef.value) {
        throw new Error('ViewerMap container is not ready');
    }
    appLogger.debug('props::', props);
    mapViewer = new MapViewer({
        container: mapContainerRef.value,
        sceneMode: props.sceneMode,
        isDebug: props.isDebug,
        enableGeoNav: props.enableGeoNav,
        onMapInit: (viewer: Viewer, sceneMode: SceneMode) => {
            mainViewer = viewer;
            emits('map-init', viewer, sceneMode);
            trySyncViewer();
        }
    });
})

onBeforeUnmount(() => {
    mapViewer?.destroy();
    emits('map-destroy');
})

</script>
<style lang="scss" scoped>
.hawkeye-container {
    position: absolute;
    right: 10px;
    bottom: 40px;
    width: 280px;
    height: 180px;
    border: 1px solid rgba(64, 158, 255, 0.55);
    border-radius: 4px;
    overflow: hidden;
    box-shadow:
      0 14px 36px rgba(0, 0, 0, 0.52),
      0 0 0 1px rgba(64, 158, 255, 0.36),
      0 0 22px rgba(64, 158, 255, 0.3),
      inset 0 0 20px rgba(64, 158, 255, 0.14);
    background: rgba(10, 22, 34, 0.6);
    backdrop-filter: blur(4px);
    z-index: 40;
}
</style>