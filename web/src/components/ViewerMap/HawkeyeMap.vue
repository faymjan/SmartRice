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
        </div>
    </div>

</template>

<script lang="ts" setup>
import { Viewer, SceneMode } from 'cesium';
import 'cesium/Build/Cesium/Widgets/widgets.css';
import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue';
import { appLogger } from '@/utils/logger';
import MapViewer from './MapViewer';
import { loadTdtLayers } from './utils';

//emits
interface IEmits {
    (e: 'map-init', viewer: Viewer, sceneMode: SceneMode): void;
    (e: 'map-destroy'): void;
}
//IProps
interface IProps {
    sceneMode: SceneMode;
    isDebug?: boolean;
    enableGeoNav?: boolean;
}

const emits = defineEmits<IEmits>();
const props = withDefaults(defineProps<IProps>(), {
    sceneMode: SceneMode.SCENE3D,
    isDebug: import.meta.env.DEV,
    enableGeoNav: false
}
);

const mapContainerRef = ref<HTMLElement | null>(null);
let mapViewer: MapViewer | undefined;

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
            loadTdtLayers(viewer, import.meta.env.VITE_TDT_ACCESS_KEY, 'img');
            emits('map-init', viewer, sceneMode);
        }
    });
})

onBeforeUnmount(() => {
    mapViewer?.destroy();
    emits('map-destroy');
})

</script>
<style lang="scss" scoped></style>