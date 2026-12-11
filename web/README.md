# GeoShowHub Web App 介绍

基于 Vue 3 + Vite + TypeScript + Element Plus + SCSS + UnoCSS 的 WebGIS 应用与项目展示平台。

## 技术栈

- **框架**: Vue 3 (Composition API)
- **构建工具**: Vite 5
- **类型支持**: TypeScript
- **UI组件库**: Element Plus
- **样式**: SCSS + UnoCSS
- **路由**: Vue Router 4
- **状态管理**: Pinia
- **HTTP客户端**: Axios

## 项目结构

```
web-app/
├── src/
│   ├── components/          # 公共组件
│   │   ├── Layout/         # 布局组件
│   │   ├── ProjectCard/    # 项目卡片组件
│   │   └── ArticleCard/    # 文章卡片组件
│   ├── views/              # 页面组件
│   │   ├── Home/           # 首页
│   │   ├── Projects/       # 项目展厅
│   │   ├── Articles/       # 技术文库
│   │   ├── Components/     # 开源组件
│   │   ├── Cooperation/    # 合作咨询
│   │   ├── About/          # 关于我们
│   │   └── Login/          # 登录页面
│   ├── router/             # 路由配置
│   ├── styles/             # 样式文件
│   │   ├── variables.scss  # SCSS变量
│   │   ├── reset.scss      # 样式重置
│   │   └── common.scss     # 通用样式
│   ├── App.vue             # 根组件
│   └── main.ts             # 入口文件
├── public/                 # 静态资源
├── index.html              # HTML模板
├── vite.config.ts          # Vite配置
├── tsconfig.json           # TypeScript配置
├── uno.config.ts           # UnoCSS配置
└── package.json            # 依赖配置
```

## 开发指南

### 安装依赖

```bash
npm install
# 或
yarn install
# 或
pnpm install
```

### 开发运行

```bash
npm run dev
```

### 类型检查

```bash
npm run type-check
```

### 构建生产

```bash
npm run build
```

### 预览生产构建

```bash
npm run preview
```

## 开发规范

### 组件命名

- 组件文件使用 PascalCase：`Header.vue`
- 组件目录使用小写字母和连字符：`project-card/`

### 样式规范

- 使用 SCSS 变量定义颜色、间距等
- 组件样式使用 `scoped`
- 原子化样式使用 UnoCSS

### 类型定义

- 优先使用 TypeScript 类型推断
- 接口类型使用 `interface` 定义
- Props 使用 `defineProps<T>()` 定义类型

## 功能特性

- ✅ Vue 3 Composition API
- ✅ TypeScript 类型支持
- ✅ Element Plus UI组件
- ✅ Vue Router 路由管理
- ✅ Pinia 状态管理
- ✅ SCSS 样式预处理器
- ✅ UnoCSS 原子化CSS
- ✅ 响应式布局
- ✅ 代码自动导入

## 待开发功能

- [ ] 项目展厅页面完整实现
- [ ] 技术文库页面完整实现
- [ ] 开源组件页面完整实现
- [ ] 合作咨询表单功能
- [ ] 登录/注册功能
- [ ] 搜索功能
- [ ] API 接口对接
- [ ] 单元测试

## 参考原型

本项目基于 `GeoShowHub/原型页面/` 目录下的 HTML 原型页面开发，保持了相同的设计风格和交互体验。
