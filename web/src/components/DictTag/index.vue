<template>
  <div>
    <template v-for="(item, index) in options">
      <template v-if="values.includes(item.value)">
        <span
          v-if="shouldRenderSpan(item)"
          :key="item.value"
          :index="index"
          :class="item.elTagClass"
        >
          {{ item.label + ' ' }}
        </span>
        <el-tag
          v-else
          :key="item.value + ''"
          :disable-transitions="true"
          :index="index"
          :type="resolveElTagType(item)"
          :class="item.elTagClass"
        >
          {{ item.label + ' ' }}
        </el-tag>
      </template>
    </template>
    <template v-if="unmatch && showValue">
      {{ unmatchArray }}
    </template>
  </div>
</template>

<script setup lang="ts">
import { DictDataOption } from '@/api/types';
import { computed } from 'vue';

interface Props {
  options: Array<DictDataOption>;
  value: number | string | Array<number | string>;
  showValue?: boolean;
  separator?: string;
}
const props = withDefaults(defineProps<Props>(), {
  showValue: true,
  separator: ','
});

const values = computed(() => {
  if (props.value === '' || props.value === null || typeof props.value === 'undefined') return [];
  return Array.isArray(props.value) ? props.value.map((item) => '' + item) : String(props.value).split(props.separator);
});

const TAG_TYPE_SET = new Set(['primary', 'success', 'info', 'warning', 'danger']);

const getRawTagType = (item: DictDataOption) => {
  // 兼容：有些字典用 elTagType，有些用 listClass 来表示 el-tag 的 type
  // console.log('getRawTagType::',item.elTagType, item.listClass);
  return item.elTagType ?? item.listClass;
};

const shouldRenderSpan = (item: DictDataOption) => {
  const rawType = getRawTagType(item);
  // rawType 只有在明确为 default/空时才走 span 分支：
  // 避免 rawType 为空(undefined)导致行为变化（默认仍使用 el-tag primary）
  return (rawType === 'default' || rawType === '') && (item.elTagClass === '' || item.elTagClass == null);
};

const resolveElTagType = (item: DictDataOption) => {
  const rawType = getRawTagType(item);
  return rawType && TAG_TYPE_SET.has(rawType) ? rawType : 'primary';
};

const unmatch = computed(() => {
  if (props.options?.length == 0 || props.value === '' || props.value === null || typeof props.value === 'undefined') return false;
  // 传入值为非数组
  let unmatch = false; // 添加一个标志来判断是否有未匹配项
  values.value.forEach((item) => {
    if (!props.options.some((v) => v.value === item)) {
      unmatch = true; // 如果有未匹配项，将标志设置为true
    }
  });
  return unmatch; // 返回标志的值
});

const unmatchArray = computed(() => {
  // 记录未匹配的项
  const itemUnmatchArray: Array<string | number> = [];
  if (props.value !== '' && props.value !== null && typeof props.value !== 'undefined') {
    values.value.forEach((item) => {
      if (!props.options.some((v) => v.value === item)) {
        itemUnmatchArray.push(item);
      }
    });
  }
  // 没有value不显示
  return handleArray(itemUnmatchArray);
});

const handleArray = (array: Array<string | number>) => {
  if (array.length === 0) return '';
  return array.reduce((pre, cur) => {
    return pre + ' ' + cur;
  });
};
</script>

<style scoped>
.el-tag + .el-tag {
  margin-left: 10px;
}
</style>
