<template>
  <div class="place-search-panel-wrap">
    <div class="place-search-panel w-[360px] overflow-hidden rounded-[10px]">
      <div class="place-search-panel__header">
        <span>地名搜索<span v-if="placeSearched && placeTotal > 0" class="place-search-panel__total">（{{ placeTotal }}）</span></span>
      <button type="button" class="place-search-panel__close" aria-label="关闭地名搜索面板" @click="emit('close')">
        <i class="fas fa-times"></i>
      </button>
    </div>
    <div class="place-search-panel__searchbar">
      <input
        v-model.trim="placeKeyword"
        class="place-search-panel__input"
        type="text"
        placeholder="搜索位置、公交站、地铁站"
        @keyup.enter="handlePlaceSearch"
      />
      <button
        type="button"
        class="place-search-panel__search-btn"
        :disabled="placeSearching"
        @click="handlePlaceSearch"
      >
        <i class="fas fa-search"></i>
      </button>
      <button
        type="button"
        class="place-search-panel__reset-btn"
        title="重置"
        aria-label="重置"
        @click="handlePlaceReset"
      >
        <i class="fas fa-undo-alt"></i>
      </button>
    </div>
    <div class="place-search-panel__result app-scrollbar">
      <div v-if="placeSearching" class="place-search-panel__empty">正在搜索...</div>
      <div v-else-if="!placeResults.length" class="place-search-panel__empty">暂无检索结果</div>
      <div v-else>
        <div class="place-search-panel__list">
          <div v-for="(_item, _index) in placeResults" :key="`${_item.name}-${_index}`" class="place-search-item">
            <div class="place-search-item__meta">
              <div class="place-search-item__head">
                <div class="place-search-item__title">{{ _index + 1 }}. {{ _item.address || '暂无地址信息' }}</div>
                <button type="button" class="place-search-item__action" @click="handleLocatePlace(_item)">
                  <i class="fas fa-location-dot"></i>
                </button>
              </div>
              <div class="place-search-item__tags">
                <span v-if="_item.typeName" class="place-search-item__tag">{{ _item.typeName }}</span>
                <span v-if="formatRegion(_item)" class="place-search-item__tag">{{ formatRegion(_item) }}</span>
                <span v-else-if="_item.poiType" class="place-search-item__tag">类型{{ _item.poiType }}</span>
              </div>
              <div class="place-search-item__subline flex flex-row items-center justify-between gap-2">
                <span class="place-search-item__address">{{ _item.name || '未命名POI' }}</span>
                <span v-if="_item.lonlat" class="place-search-item__coord">
                  <i class="fas fa-map-marker-alt"></i>
                  <span>{{ _item.lonlat }}</span>
                </span>
              </div>
              <div v-if="_item.phone" class="place-search-item__phone">
                <i class="fas fa-phone-alt"></i>
                <span>{{ _item.phone }}</span>
              </div>
            </div>
          </div>
        </div>
        <div class="place-search-panel__footer">
          <el-checkbox v-model="placeResultsOnMap" @change="handlePlaceResultMapToggle">
            一键上图
          </el-checkbox>
        </div>
      </div>
    </div>
    </div>
    <div v-if="selectedPoiDetail" class="place-detail-popup app-scrollbar">
      <div class="place-detail-popup__header">
        <span class="place-detail-popup__title">{{ selectedPoiDetail.name || "未命名POI" }}</span>
        <button
          type="button"
          class="place-detail-popup__close"
          aria-label="关闭POI详情"
          @click="closePoiDetailPopup"
        >
          <i class="fas fa-times"></i>
        </button>
      </div>
      <div class="place-detail-popup__content">
        <div v-for="_field in selectedPoiDetailEntries" :key="_field.key" class="place-detail-popup__row">
          <span class="place-detail-popup__label">{{ _field.label }}</span>
          <span class="place-detail-popup__value">{{ _field.value }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from "vue";
import type { Viewer } from "cesium";
import { usePoiSearchHook } from "./usePoiSearchHook";
import type { PoiSearchInfo } from "@/api/geo/geo-service/types";

interface IProps {
  getViewer?: () => Viewer | undefined;
}

const props = defineProps<IProps>();
const emit = defineEmits<{
  close: [];
}>();

const {
  placeKeyword,
  placeSearching,
  placeResults,
  placeTotal,
  placeSearched,
  placeResultsOnMap,
  selectedPoiDetail,
  handlePlaceSearch,
  handlePlaceReset,
  handlePlaceResultMapToggle,
  handleLocatePlace,
  closePoiDetailPopup,
  formatRegion
} = usePoiSearchHook({
  getViewer: props.getViewer
});

const poiDetailFieldDefs: Array<{ key: keyof PoiSearchInfo; label: string }> = [
  { key: "name", label: "名称" },
  { key: "address", label: "地址" },
  { key: "phone", label: "电话" },
  { key: "typeName", label: "类型名称" },
  { key: "poiType", label: "POI类型" },
  { key: "province", label: "省份" },
  { key: "county", label: "区县" },
  { key: "lonlat", label: "经纬度" },
  { key: "source", label: "数据来源" },
  { key: "hotPointID", label: "热点ID" },
  { key: "provinceCode", label: "省编码" },
  { key: "countyCode", label: "区县编码" },
  { key: "typeCode", label: "类型编码" },
  { key: "ename", label: "英文名称" },
  { key: "eaddress", label: "英文地址" }
];

const selectedPoiDetailEntries = computed(() => {
  const detail = selectedPoiDetail.value;
  if (!detail) return [];
  return poiDetailFieldDefs
    .map((_field) => {
      const rawValue = detail[_field.key];
      const value = rawValue == null ? "" : String(rawValue).trim();
      return value ? { ..._field, value } : null;
    })
    .filter(Boolean) as Array<{ key: string; label: string; value: string }>;
});
</script>

<style scoped lang="scss">
.place-search-panel-wrap {
  position: relative;
  display: inline-flex;
}

.place-search-panel {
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

  &__searchbar {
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

  &__search-btn {
    width: 34px;
    height: 34px;
    border: 1px solid rgba(64, 158, 255, 0.4);
    border-radius: 6px;
    color: rgba(230, 240, 255, 0.95);
    background: rgba(64, 158, 255, 0.2);
    cursor: pointer;
    transition: background-color 150ms ease, border-color 150ms ease;
    &:hover:not(:disabled) {
      background: rgba(64, 158, 255, 0.32);
      border-color: rgba(64, 158, 255, 0.68);
    }
    &:disabled {
      cursor: not-allowed;
      opacity: 0.6;
    }
  }

  &__reset-btn {
    width: 34px;
    height: 34px;
    border: 1px solid rgba(64, 158, 255, 0.34);
    border-radius: 6px;
    color: rgba(210, 230, 255, 0.92);
    background: rgba(0, 30, 50, 0.35);
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-size: 13px;
    cursor: pointer;
    transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
    &:hover {
      background: rgba(64, 158, 255, 0.2);
      border-color: rgba(64, 158, 255, 0.62);
      color: #ffffff;
    }
  }

  &__result {
    max-height: 520px;
    overflow-y: auto;
  }

  &__empty {
    padding: 18px 12px;
    color: rgba(190, 210, 236, 0.75);
    font-size: 13px;
    text-align: center;
  }

  &__list {
    padding: 0 10px 8px;
  }

  &__footer {
    position: sticky;
    bottom: 0;
    z-index: 2;
    padding: 8px 10px 10px;
    display: flex;
    justify-content: flex-end;
    border-top: 1px solid rgba(64, 158, 255, 0.2);
    background: linear-gradient(180deg, rgba(12, 28, 42, 0.78) 0%, rgba(12, 28, 42, 0.95) 100%);
    backdrop-filter: blur(6px);
  }
}

.place-search-item {
  display: block;
  padding: 12px 0;
  border-bottom: 1px solid rgba(64, 158, 255, 0.2);
  &:last-child {
    border-bottom: 0;
  }
  &__meta {
    flex: 1;
    min-width: 0;
  }
  &__head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  &__title {
    color: rgba(230, 240, 255, 0.95);
    font-size: 14px;
    line-height: 1.4;
    font-weight: 500;
    margin-bottom: 6px;
  }
  &__tags {
    display: flex;
    gap: 6px;
    margin-bottom: 6px;
    flex-wrap: wrap;
  }
  &__tag {
    display: inline-flex;
    align-items: center;
    height: 20px;
    padding: 0 8px;
    border-radius: 10px;
    border: 1px solid rgba(64, 158, 255, 0.35);
    background: rgba(64, 158, 255, 0.12);
    color: rgba(190, 220, 255, 0.95);
    font-size: 11px;
    line-height: 1;
  }
  &__address {
    color: rgba(186, 205, 232, 0.86);
    font-size: 12px;
    line-height: 1.5;
    margin-bottom: 6px;
    word-break: break-all;
  }
  &__coord {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: rgba(170, 205, 240, 0.9);
    font-size: 12px;
    margin-bottom: 6px;
  }
  &__phone {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    color: rgba(170, 205, 240, 0.9);
    font-size: 12px;
    margin-bottom: 8px;
  }
  &__action {
    padding: 0;
    border: 0;
    background: transparent;
    color: rgba(84, 168, 255, 1);
    font-size: 12px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
    white-space: nowrap;
  }
}

.place-detail-popup {
  position: absolute;
  top: 0;
  left: calc(100% + 12px);
  width: 340px;
  max-height: 520px;
  overflow-y: auto;
  border-radius: 10px;
  background: rgba(12, 28, 42, 0.92);
  border: 1px solid rgba(64, 158, 255, 0.6);
  box-shadow:
    0 8px 32px rgba(0, 0, 0, 0.4),
    0 0 0 1px rgba(64, 158, 255, 0.3),
    inset 0 0 20px rgba(64, 158, 255, 0.08);
  backdrop-filter: blur(10px);
  z-index: 999 !important;

  &__header {
    position: sticky;
    top: 0;
    z-index: 1;
    height: 42px;
    padding: 0 10px 0 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-bottom: 1px solid rgba(64, 158, 255, 0.28);
    background: rgba(12, 28, 42, 0.92);
  }

  &__title {
    color: rgba(230, 240, 255, 0.95);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.03em;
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

  &__content {
    padding: 10px 12px 12px;
  }

  &__row {
    display: grid;
    grid-template-columns: 78px 1fr;
    gap: 8px;
    padding: 6px 0;
    border-bottom: 1px dashed rgba(64, 158, 255, 0.18);
    &:last-child {
      border-bottom: 0;
    }
  }

  &__label {
    color: rgba(170, 205, 240, 0.9);
    font-size: 12px;
    line-height: 1.4;
  }

  &__value {
    color: rgba(230, 240, 255, 0.95);
    font-size: 12px;
    line-height: 1.5;
    word-break: break-all;
  }
}
</style>
