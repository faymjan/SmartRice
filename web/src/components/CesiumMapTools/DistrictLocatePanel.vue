<template>
  <div class="district-locate-panel w-[460px] overflow-hidden rounded-[10px]" v-loading="loading">
    <div class="district-locate-panel__header">
      <span>区划定位</span>
      <button type="button" class="district-locate-panel__close" aria-label="关闭区划定位面板" @click="emit('close')">
        <i class="fas fa-xmark"></i>
      </button>
    </div>
    <div class="district-locate-panel__searchbar">
      <input
        v-model.trim="keyword"
        class="district-locate-panel__input"
        type="text"
        placeholder="输入省/市/区县名称过滤"
        @keyup.enter="handleSearch"
      />
      <el-tooltip content="搜索" placement="top" :show-after="120">
        <button type="button" class="district-locate-panel__icon-btn" aria-label="搜索" @click="handleSearch">
          <i class="fas fa-magnifying-glass"></i>
        </button>
      </el-tooltip>
      <el-tooltip content="重置" placement="top" :show-after="120">
        <button type="button" class="district-locate-panel__icon-btn" aria-label="重置" @click="handleReset">
          <i class="fas fa-rotate-right"></i>
        </button>
      </el-tooltip>
    </div>
    <div class="district-locate-panel__content app-scrollbar">
      <div v-if="!filteredProvinceGroups.length && !loading" class="district-locate-panel__empty">暂无匹配结果</div>
      <div v-for="_prov in filteredProvinceGroups" :key="_prov.code" class="district-locate-panel__province">
        <button
          type="button"
          class="district-locate-panel__province-name"
          :class="{ 'is-active': activeCode === _prov.code }"
          :data-code="_prov.code"
          :title="_prov.name"
          @click="handleNodeClick(_prov.code, _prov.name, 'province')"
        >
          {{ _prov.name }}
        </button>
        <div class="district-locate-panel__cities">
          <div v-for="_city in _prov.cities" :key="_city.code" class="district-locate-panel__city-block">
            <button
              type="button"
              class="district-locate-panel__city"
              :class="{ 'is-active': activeCode === _city.code }"
              :data-code="_city.code"
              :title="_city.name"
              @click="handleNodeClick(_city.code, _city.name, 'city')"
            >
              {{ _city.name }}
            </button>
            <div class="district-locate-panel__districts">
              <button
                v-for="_dist in _city.districts"
                :key="_dist.code"
                type="button"
                class="district-locate-panel__district"
                :class="{ 'is-active': activeCode === _dist.code }"
                :data-code="_dist.code"
                :title="_dist.name"
                @click="handleNodeClick(_dist.code, _dist.name, 'district')"
              >
                {{ _dist.name }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { Viewer } from "cesium";
import { useDistrictLocateHook } from "./useDistrictLocateHook";

interface IProps {
  getViewer?: () => Viewer | undefined;
  autoLocateOnSelect?: boolean;
}

const props = withDefaults(defineProps<IProps>(), {
  getViewer: undefined,
  autoLocateOnSelect: true
});

const emit = defineEmits<{
  close: [];
}>();

const { loading, keyword, activeCode, filteredProvinceGroups, handleSearch, handleReset, handleNodeClick } =
  useDistrictLocateHook({
    getViewer: props.getViewer,
    autoLocateOnSelect: props.autoLocateOnSelect
  });
</script>

<style scoped lang="scss">
.district-locate-panel {
  height: 640px;
  display: flex;
  flex-direction: column;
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

  &__searchbar {
    flex: 0 0 auto;
    padding: 10px;
    display: flex;
    align-items: center;
    gap: 8px;
    border-bottom: 1px solid rgba(64, 158, 255, 0.2);
  }

  &__input {
    flex: 1;
    height: 34px;
    padding: 0 10px;
    border-radius: 6px;
    border: 1px solid rgba(64, 158, 255, 0.35);
    background: rgba(0, 30, 50, 0.35);
    color: rgba(230, 240, 255, 0.95);
    font-size: 13px;
    outline: none;
    transition: border-color 150ms ease, box-shadow 150ms ease;
    &::placeholder {
      color: rgba(190, 210, 236, 0.65);
    }
    &:focus {
      border-color: rgba(64, 158, 255, 0.75);
      box-shadow: 0 0 0 2px rgba(64, 158, 255, 0.2);
    }
  }

  &__icon-btn {
    width: 34px;
    height: 34px;
    border: 1px solid rgba(64, 158, 255, 0.4);
    border-radius: 6px;
    color: rgba(230, 240, 255, 0.95);
    background: rgba(64, 158, 255, 0.2);
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    transition: background-color 150ms ease, border-color 150ms ease;
    &:hover {
      background: rgba(64, 158, 255, 0.32);
      border-color: rgba(64, 158, 255, 0.68);
    }
  }

  &__content {
    flex: 1 1 auto;
    overflow-y: auto;
    padding: 10px 12px 12px;
  }

  &__province {
    padding: 8px 0 10px;
    border-bottom: 1px dashed rgba(64, 158, 255, 0.18);
    &:last-child {
      border-bottom: 0;
    }
  }

  &__province-name {
    display: inline-flex;
    max-width: 128px;
    border: 0;
    padding: 0;
    background: transparent;
    text-align: left;
    cursor: pointer;
    color: rgba(84, 168, 255, 0.98);
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 0.02em;
    margin-bottom: 6px;
    transition: color 140ms ease, text-shadow 140ms ease;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;

    &:hover {
      color: #ffffff;
      text-shadow: 0 0 6px rgba(64, 158, 255, 0.45);
    }

    &.is-active {
      color: #ffffff;
      text-shadow: 0 0 10px rgba(64, 158, 255, 0.65);
    }
  }

  &__cities {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  &__city-block {
    display: grid;
    grid-template-columns: minmax(72px, 112px) 1fr;
    gap: 8px;
  }

  &__city {
    display: block;
    width: 100%;
    border: 0;
    padding: 0;
    background: transparent;
    text-align: left;
    cursor: pointer;
    color: rgba(55, 195, 255, 0.95);
    font-size: 15px;
    font-weight: 600;
    line-height: 1.6;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    transition: color 140ms ease, text-shadow 140ms ease;

    &:hover {
      color: #ffffff;
      text-shadow: 0 0 6px rgba(64, 158, 255, 0.45);
    }

    &.is-active {
      color: #ffffff;
      text-shadow: 0 0 10px rgba(64, 158, 255, 0.65);
    }
  }

  &__districts {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 8px;
  }

  &__district {
    border: 0;
    padding: 0;
    background: transparent;
    color: rgba(218, 231, 248, 0.92);
    font-size: 13px;
    line-height: 1.7;
    cursor: pointer;
    transition: color 140ms ease, text-shadow 140ms ease;
    &:hover {
      color: #ffffff;
      text-shadow: 0 0 6px rgba(64, 158, 255, 0.45);
    }

    &.is-active {
      color: #ffffff;
      text-shadow: 0 0 10px rgba(64, 158, 255, 0.65);
    }
  }

  &__empty {
    padding: 18px 12px;
    color: rgba(190, 210, 236, 0.75);
    font-size: 13px;
    text-align: center;
  }
}
</style>
