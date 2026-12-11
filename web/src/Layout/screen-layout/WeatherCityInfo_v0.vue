<template>
  <div class="weather-text-row">
    <el-icon :size="14" class="weather-icon">
      <Sunny />
    </el-icon>
    <span class="weather-temp">{{ weatherText }}</span>
    <span class="weather-divider">|</span>
    <span class="weather-city">{{ cityText }}</span>
  </div>
</template>

<script lang="ts" setup>
import { queryWeather } from '@/api/geo/geo-service'
import { Sunny } from '@element-plus/icons-vue'
import to from 'await-to-js'
import { onMounted } from 'vue'

const weatherText = '27°C'
const cityText = '上海'


const getData = async () => {
  const [err, res] = await to(queryWeather({
    cityName: '崇明区'
  }));
  console.log('getData::', err, res);
}

onMounted(()=>{
  getData();
})


</script>

<style lang="scss" scoped>
.weather-text-row {
  margin-top: 4px;
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  color: #cfe7f7;
  letter-spacing: 0.3px;

  .weather-icon {
    color: #ffd86f;
    filter: drop-shadow(0 0 6px rgba(255, 216, 111, 0.35));
  }

  .weather-temp {
    color: #e6f3ff;
    font-weight: 600;
  }

  .weather-divider {
    color: rgba(159, 195, 220, 0.7);
  }

  .weather-city {
    color: #cfe7f7;
    font-weight: 600;
  }
}
</style>
