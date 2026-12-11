<template>
  <section class="form-section form-section--in-tab">
    <h4 class="form-section__title">地图与检索范围</h4>
    <p class="mb-2 text-xs leading-relaxed text-[#9fc3dc]">
      在地图上选择田块或绘制 AOI，再设置日期与云量条件。卫星影像由服务在任务执行时真实检索。
    </p>

    <div class="mb-3 flex items-center justify-between gap-2">
      <span class="text-xs text-[#9fc3dc]">AOI 状态</span>
      <el-tag size="small" :type="aoiReady ? 'success' : 'info'" effect="dark">
        {{ aoiReady ? `已锁定${fieldCount ? ` · ${fieldCount}块田` : ''}` : '未锁定' }}
      </el-tag>
    </div>

    <div v-if="fieldNames.length" class="mb-2 rounded border border-[#2f627e]/60 bg-[rgba(12,28,42,0.68)] px-2 py-2">
      <p class="text-[10px] text-[#6f9fbc]">当前田块</p>
      <p class="mt-1 truncate text-xs text-[#d7ebfb]" :title="fieldNames.join('、')">{{ fieldNames.join('、') }}</p>
    </div>

    <div class="mb-2 flex flex-wrap gap-2">
      <el-button size="small" class="field-action-btn" @click="emit('aoi-reset')">重置</el-button>
      <el-button size="small" class="field-action-btn field-action-btn--accent" @click="emit('start-area-select')">
        绘制选区
      </el-button>
    </div>

    <p class="mb-3 rounded border border-[#2f627e]/60 bg-[rgba(12,28,42,0.55)] px-2 py-2 text-xs leading-relaxed text-[#9fc3dc]">
      任务提交后将由卫星服务自动检索符合时间与云量条件的可用影像。
    </p>

    <div class="grid grid-cols-2 gap-2">
      <el-form-item label="起始日期" required>
        <el-date-picker
          v-model="inputParams.dateStart"
          type="date"
          value-format="YYYY-MM-DD"
          size="small"
          class="screen-field-date w-full"
          popper-class="screen-panel-date-popper"
        />
      </el-form-item>
      <el-form-item label="结束日期" required>
        <el-date-picker
          v-model="inputParams.dateEnd"
          type="date"
          value-format="YYYY-MM-DD"
          size="small"
          class="screen-field-date w-full"
          popper-class="screen-panel-date-popper"
        />
      </el-form-item>
    </div>

    <el-form-item :label="`最大云量：${inputParams.maxCloudCover ?? 15}%`">
      <el-slider v-model="inputParams.maxCloudCover" :min="0" :max="100" :step="1" />
    </el-form-item>

    <el-form-item label="目标追肥日期">
      <el-date-picker
        v-model="inputParams.targetFertilizationDate"
        type="date"
        value-format="YYYY-MM-DD"
        size="small"
        class="screen-field-date w-full"
        popper-class="screen-panel-date-popper"
        placeholder="缺省按结束日期"
      />
    </el-form-item>

    <el-form-item label="最大影像时效（天）">
      <el-input-number v-model="inputParams.maxSceneAgeDays" class="w-full" :controls="false" :min="1" :max="60" />
    </el-form-item>

    <div
      v-if="candidateScenes.length"
      class="candidate-list max-h-[140px] space-y-1.5 overflow-y-auto rounded border border-[#2f627e]/60 bg-[rgba(12,28,42,0.72)] p-2"
    >
      <p class="text-xs text-[#9fc3dc]">影像数据源列表</p>
      <div
        v-for="scene in candidateScenes"
        :key="String(scene.sceneId || scene.id)"
        class="rounded border border-[#2f627e]/50 px-2 py-1 text-[11px] text-[#d7ebfb]"
        :class="{ 'border-[#60add6]/80': scene.selected }"
      >
        <div>{{ scene.sceneId || scene.id }}</div>
        <div class="text-[#7ea8c4]">
          {{ scene.acquisitionDate || scene.shoot_date || '-' }} · 云量
          {{ scene.cloudCover ?? scene.cloud_cover ?? '-' }}%
        </div>
      </div>
    </div>
    <div
      v-else
      class="rounded border border-dashed border-[#2f627e]/60 bg-[rgba(12,28,42,0.55)] px-2 py-3 text-center text-xs text-[#7ea8c4]"
    >
      当前没有独立场景发现接口；提交后将按 AOI、日期与云量条件检索并生成，不展示模拟场景。
    </div>
  </section>
</template>

<script setup lang="ts">
import type { PrescriptionInputParams } from '@/api/business/prescription-task/types'

withDefaults(
  defineProps<{
    aoiReady?: boolean
    fieldCount?: number
    fieldNames?: string[]
    candidateScenes?: Array<Record<string, unknown>>
  }>(),
  {
    aoiReady: false,
    fieldCount: 0,
    fieldNames: () => [],
    candidateScenes: () => []
  }
)

const emit = defineEmits<{
  (e: 'aoi-reset'): void
  (e: 'start-area-select'): void
}>()

const inputParams = defineModel<PrescriptionInputParams>('inputParams', { required: true })
</script>

<style scoped lang="scss">
@import '../../styles/screen-panel.scss';
</style>
