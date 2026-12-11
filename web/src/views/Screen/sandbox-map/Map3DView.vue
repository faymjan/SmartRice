<!--
 * @Author: Xi Weidong
 * @Date: 2026-04-14 20:39:44
 * @LastEditors: Xi Weidong
 * @LastEditTime: 2026-04-14 23:00:42
 * @Description: 
 * @FilePath: \web\src\views\Screen\sandbox-map\Map3DView.vue
-->
<template>
  <div class="screen-view relative flex h-full w-full items-center bg-[#0b1a28] justify-center text-[#e6f0ff]">
    <!-- <viewer-map
      :scene-mode="SceneMode.SCENE3D"
      :is-single-tile-layer="false"
      :show-cesium-info="false"
      :show-hawkeye="true"
      :enable-geo-nav="true"
      @map-init="mapLoadedHandler"
    ></viewer-map> -->

    <!-- 左下角工具条（缩小/放大/重置/图层） -->
    <cesium-map-tools
      class="absolute bottom-11 left-2"
      :get-viewer="getViewer"
    ></cesium-map-tools>
  </div>
</template>

<script setup lang="ts">
import CesiumMapTools from '@/components/CesiumMapTools/index.vue';
import { useScreenCesiumViewer } from '@/hooks/useScreenCesiumViewer';

const { getScreenViewer } = useScreenCesiumViewer();

const getViewer = () => getScreenViewer();

</script>

<style scoped lang="scss">

</style>

