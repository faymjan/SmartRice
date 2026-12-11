<!--
 * @Author: xiweidong 1324156920@qq.com
 * @Date: 2025-07-23 08:36:08
 * @LastEditors: xiweidong 1324156920@qq.com
 * @LastEditTime: 2025-08-29 18:34:10
 * @FilePath: \web\src\views\index.vue
 * @Description: 这是默认设置,请设置`customMade`, 打开koroFileHeader查看配置 进行设置: https://github.com/OBKoro1/koro1FileHeader/wiki/%E9%85%8D%E7%BD%AE
-->
<template>
  <el-container class="h-full bg-gray-100 dark:bg-gray-800">
    <el-header class="flex items-center justify-between bg-white dark:bg-gray-900">
      <h1 class="dashboard-title text-xl font-bold">系统监控面板</h1>
    </el-header>
    <el-main class="p-4">
      <el-row :gutter="20">
        <!-- CPU 监控卡片 -->
        <el-col :xs="24" :sm="24" :md="8" :lg="8">
          <CpuCard :data="cpuInfo" :loading="loading" />
        </el-col>
        <!-- 内存监控卡片 -->
        <el-col :xs="24" :sm="24" :md="8" :lg="8">
          <MemoryCard :data="memInfo" :loading="loading" />
        </el-col>
        <!-- JVM 监控卡片 -->
        <el-col :xs="24" :sm="24" :md="8" :lg="8">
          <JvmCard :data="jvmInfo" :loading="loading" />
        </el-col>
        <!-- 系统信息卡片 -->
        <el-col class="mt-4" :xs="24" :sm="24" :md="24" :lg="6">
          <SysInfoCard :data="sysInfo" :loading="loading" />
        </el-col>
        <!-- 磁盘监控卡片 -->
        <el-col class="mt-4" :xs="24" :sm="24" :md="24" :lg="18">
          <DiskCard :data="diskInfo" :loading="loading" />
        </el-col>
      </el-row>
    </el-main>
  </el-container>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue';
import { getCpuInfo, getMemInfo, getJvmInfo, getSysInfo, getSysFileInfo } from '@/api/monitor/index';
import CpuCard from './components/CpuCard.vue';
import MemoryCard from './components/MemoryCard.vue';
import JvmCard from './components/JvmCard.vue';
import SysInfoCard from './components/SysInfoCard.vue';
import DiskCard from './components/DiskCard.vue';
import type { GetCpuInfoRes, GetJvmInfoRes, GetMemInfoRes, GetSysFileInfoRes, GetSysInfoRes } from '@/api/monitor/types';
import { appLogger } from '@/utils/logger';

const loading = ref(true);
const cpuInfo = ref<GetCpuInfoRes>({} as GetCpuInfoRes);
const memInfo = ref<GetMemInfoRes>({} as GetMemInfoRes);
const jvmInfo = ref<GetJvmInfoRes>({} as GetJvmInfoRes);
const sysInfo = ref<GetSysInfoRes>({} as GetSysInfoRes);
const diskInfo = ref<GetSysFileInfoRes[]>([] as GetSysFileInfoRes[]);

// 初始化数据
const fetchData = async () => {
  try {
    const [cpu, mem, jvm, sys, disk] = await Promise.all([getCpuInfo(), getMemInfo(), getJvmInfo(), getSysInfo(), getSysFileInfo()]);
    cpuInfo.value = cpu;
    memInfo.value = mem;
    jvmInfo.value = jvm;
    sysInfo.value = sys;
    diskInfo.value = disk;
  } catch (error) {
    appLogger.error('数据获取失败', error);
  } finally {
    loading.value = false;
  }
};

// 定时刷新（每5秒）
let timer: any;
onMounted(() => {
  fetchData();
  timer = setInterval(fetchData, 5000);
});
onUnmounted(() => clearInterval(timer));
</script>
