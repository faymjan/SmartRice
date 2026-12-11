<template>
  <div class="weather-text-row">
    <img
      v-if="iconUrl && !iconLoadFailed"
      class="weather-icon-img"
      :src="iconUrl"
      alt="weather icon"
      @error="handleIconError"
    />
    <el-icon v-else class="weather-icon-fallback" aria-label="天气图标">
      <component :is="weatherIconComponent" />
    </el-icon>
    <span class="weather-temp">{{ temperatureText }}</span>
    <span v-if="weatherDescriptionText" class="weather-desc">{{ weatherDescriptionText }}</span>
    <span class="weather-divider">|</span>
    <span class="weather-city">{{ cityText }}</span>
  </div>
</template>

<script lang="ts" setup>
import { queryWeather } from '@/api/geo/geo-service'
import to from 'await-to-js'
import { computed, onMounted, ref } from 'vue'
import type { Component } from 'vue'
import type { WeatherInfo } from '@/api/geo/geo-service/types'
import {
  Cloudy,
  Drizzling,
  Lightning,
  MoonNight,
  MostlyCloudy,
  PartlyCloudy,
  Pouring,
  Sunny,
} from '@element-plus/icons-vue'

const props = withDefaults(
  defineProps<{
    cityName?: string
  }>(),
  {
    cityName: '崇明区'
  }
)

const weatherInfo = ref<WeatherInfo | null>(null)
const iconLoadFailed = ref(false)
const requestCityName = computed(() => (props.cityName || '').trim())

const iconUrl = computed(() => {
  const icon = weatherInfo.value?.icon
  if (!icon) return ''
  // The old payload/media path is intermittently unavailable. The documented
  // weather icon endpoint is stable and supports the same OpenWeather codes.
  return `https://openweathermap.org/img/wn/${icon}@2x.png`
})

const iconComponents: Record<string, Component> = {
  '01d': Sunny,
  '01n': MoonNight,
  '02d': PartlyCloudy,
  '02n': PartlyCloudy,
  '03d': Cloudy,
  '03n': Cloudy,
  '04d': MostlyCloudy,
  '04n': MostlyCloudy,
  '09d': Drizzling,
  '09n': Drizzling,
  '10d': Pouring,
  '10n': Pouring,
  '11d': Lightning,
  '11n': Lightning,
  '13d': Cloudy,
  '13n': Cloudy,
  '50d': Cloudy,
  '50n': Cloudy,
}

const weatherIconComponent = computed<Component>(() => {
  const icon = weatherInfo.value?.icon?.trim().toLowerCase()
  return (icon && iconComponents[icon]) || Cloudy
})

const temperatureText = computed(() => {
  const temp = weatherInfo.value?.temperature
  if (temp == null) return '--°C'
  return `${Math.round(temp)}°C`
})

const weatherDescriptionText = computed(() => {
  return weatherInfo.value?.weatherDescription || ''
})

const cityText = computed(() => {
  return requestCityName.value || '—'
})

const getData = async () => {
  const cityName = requestCityName.value
  const [err, res] = await to(queryWeather({
    cityName
  }));
  if (err) return
  iconLoadFailed.value = false
  weatherInfo.value = res?.data ?? null
}

const handleIconError = () => {
  iconLoadFailed.value = true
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

  .weather-icon-img {
    width: 24px;
    height: 24px;
    object-fit: contain;
    filter: drop-shadow(0 0 6px rgba(255, 216, 111, 0.25));
  }

  .weather-icon-fallback {
    width: 24px;
    height: 24px;
    color: #ffd86f;
    filter: drop-shadow(0 0 6px rgba(255, 216, 111, 0.25));
  }

  .weather-temp {
    color: #e6f3ff;
    font-weight: 600;
  }

  .weather-desc {
    color: rgba(207, 231, 247, 0.9);
    font-weight: 500;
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
