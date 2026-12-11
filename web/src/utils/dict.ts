import { DictDataOption, ElTagType } from '@/api/types';
import { useDictStore } from '../store/modules/dict';
import { ref } from 'vue';
import { getDictDataByType } from '@/api/system/dict-data';
import { DictDataListResponse } from '@/api/system/dict-data/types';
/**
 * 获取字典数据
 */
export const useDict = (...args: string[]): { [key: string]: DictDataOption[] } => {
  const res = ref<{
    [key: string]: DictDataOption[];
  }>({});

  // el-tag 的 type 只接受固定枚举值，后端 listClass 可能是空/非枚举，需要做类型收敛
  const normalizeElTagType = (listClass?: string): ElTagType | undefined => {
    if (!listClass) return undefined
    const allowed: ElTagType[] = ['primary', 'success', 'info', 'warning', 'danger']
    return allowed.includes(listClass as ElTagType) ? (listClass as ElTagType) : undefined
  }

  return (() => {
    args.forEach(async (dictType) => {
      res.value[dictType] = [];
      const dicts = useDictStore().getDict(dictType);
      if (dicts) {
        res.value[dictType] = dicts;
      } else {
        await getDictDataByType(dictType).then((resp: DictDataListResponse) => {
          res.value[dictType] = (resp.data ?? []).map((p): DictDataOption => ({
            label: p.dictLabel ?? '',
            value: p.dictValue ?? '',
            elTagType: normalizeElTagType(p.listClass),
            elTagClass: p.cssClass
          }));
          useDictStore().setDict(dictType, res.value[dictType]);
        });
      }
    });
    return res.value;
  })();
};
