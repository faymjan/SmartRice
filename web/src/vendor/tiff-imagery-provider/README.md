# TIFFImageryProvider（本地 vendor）

来源：[hongfaqiu/TIFFImageryProvider@v2.17.5](https://github.com/hongfaqiu/TIFFImageryProvider/tree/v2.17.5)  
产物：官方 npm 包 `tiff-imagery-provider@2.17.5` 的 `dist/`（`geotiff` 为运行时依赖，项目已安装）。

## 目录

| 文件 | 说明 |
|------|------|
| `dist/index.js` | ESM 实现 |
| `dist/index.d.ts` | 类型（含 `requestOptions.headers`） |
| `index.ts` | 项目出口 `@/vendor/tiff-imagery-provider` |
| `package.json` | 上游版本钉扎 |

## fromUrl 请求头（鉴权）

官方已将 geotiff 的 client 选项挂在 `TIFFImageryProviderOptions.requestOptions`：

```ts
import { getToken } from '@/utils/auth'
import { TIFFImageryProvider } from '@/vendor/tiff-imagery-provider'

const provider = await TIFFImageryProvider.fromUrl(cogUrl, {
  workerPoolSize: 0,
  requestOptions: {
    headers: {
      Authorization: `Bearer ${getToken() || ''}`
    }
  }
})
```

对应类型字段（见 `dist/index.d.ts`）：

- `requestOptions.headers` — 自定义 HTTP 头（Range 请求一并带上）
- `requestOptions.credentials` / `forceXHR` / `maxRanges` / `allowFullFile`

## 升级

```powershell
npm pack tiff-imagery-provider@2.17.5
# 解压后覆盖本目录 dist/ 与 package.json
```
