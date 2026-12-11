import { defineConfig, loadEnv } from 'vite'
import cesium from 'vite-plugin-cesium';
import vue from '@vitejs/plugin-vue'
import vueJsx from '@vitejs/plugin-vue-jsx'
import UnoCSS from 'unocss/vite'
import { createSvgIconsPlugin } from 'vite-plugin-svg-icons'
import legacy from '@vitejs/plugin-legacy'
import { resolve } from 'path'
import { existsSync, readFileSync } from 'fs'
import AutoImport from 'unplugin-auto-import/vite'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'
import { createHtmlPlugin } from 'vite-plugin-html'

// https://vitejs.dev/config/
export default defineConfig(({ command, mode })=>{
  const _env = loadEnv(mode, process.cwd(), '');
  const backendProxyTarget = process.env.SMART_RICE_BACKEND_URL || _env.SMART_RICE_BACKEND_URL || 'http://127.0.0.1:12653';
  const localRsaPublicKeyPath = resolve(__dirname, '..', '.runtime', 'local-config', 'SMART_RICE_RSA_PUBLIC_KEY.pem');
  const localRsaPublicKey = existsSync(localRsaPublicKeyPath)
    ? readFileSync(localRsaPublicKeyPath, 'utf8')
    : '';
  const rsaPublicKey = (process.env.VITE_SMART_RICE_RSA_PUBLIC_KEY || _env.VITE_SMART_RICE_RSA_PUBLIC_KEY || localRsaPublicKey)
    .replace(/\\n/g, '\n')
    .trim();
  const rsaBody = rsaPublicKey
    .replace('-----BEGIN PUBLIC KEY-----', '')
    .replace('-----END PUBLIC KEY-----', '')
    .replace(/\s/g, '');
  if (
    !rsaPublicKey.startsWith('-----BEGIN PUBLIC KEY-----') ||
    !rsaPublicKey.endsWith('-----END PUBLIC KEY-----') ||
    rsaBody.length < 256 ||
    !/^[A-Za-z0-9+/=]+$/.test(rsaBody)
  ) {
    throw new Error('VITE_SMART_RICE_RSA_PUBLIC_KEY is missing or malformed');
  }
  return {
    // The public key is intentionally part of the browser bundle. `loadEnv`
    // only validates the controlled local fallback; without this replacement
    // Vite leaves the corresponding import.meta.env property undefined at
    // runtime, so the login route cannot mount.
    define: {
      'import.meta.env.VITE_SMART_RICE_RSA_PUBLIC_KEY': JSON.stringify(rsaPublicKey)
    },
    plugins: [
      cesium(),
      vue(),
      vueJsx(),
      UnoCSS(),
      createSvgIconsPlugin({
        // Specify the icon folder to be cached
        iconDirs: [resolve(process.cwd(), 'src/icons')],
        // Specify symbolId format
        symbolId: 'icon-[dir]-[name]',
  
        /**
         * custom insert position
         * @default: body-last
         */
        inject: 'body-first',
        /**
         * custom dom id
         * @default: __svg__icons__dom__
         */
        customDomId: '__svg__icons__dom__',
      }),
      AutoImport({
        resolvers: [ElementPlusResolver()],
      }),
      Components({
        resolvers: [ElementPlusResolver()],
      }),
      legacy({
        targets: ['defaults', 'not IE 11'],
      }),
      createHtmlPlugin({
        minify: true,
        /**
         * After writing entry here, you will not need to add script tags in `index.html`, the original tags need to be deleted
         * @default src/main.ts
         */
        entry: 'src/main.ts',
        /**
         * If you want to store `index.html` in the specified folder, you can modify it, otherwise no configuration is required
         * @default index.html
         */
        template: 'index.html',
  
        /**
         * Data that needs to be injected into the index.html ejs template
         */
        inject: {
          data: {
            title: _env.VITE_APP_TITLE,
            // injectScript: `<script src="./inject.js"></script>`,
          },
          tags: [
            {
              injectTo: 'body-prepend',
              tag: 'div',
              attrs: {
                id: 'tag',
              },
            },
          ],
        },
      })
    ],
    resolve: {
      alias: {
        '@': resolve(__dirname, 'src')
      }
    },
    css: {
      preprocessorOptions: {
        scss: {
          additionalData: `@import "@/styles/variables.scss";`,
          // 抑制弃用警告
          silenceDeprecations: ['legacy-js-api', 'import']
        }
      }
    },
    assetsInclude: ['**/*.wasm'],
    worker: {
      format: 'es'
    },
    optimizeDeps: {
      exclude: ['whitebox-wasm']
    },
    build: {
      target: 'esnext'
    },
    server: {
      port: 16539,
      host: '0.0.0.0',
      open: false,
      proxy: {
        '/paddy-assets': {
          // Local-only authenticated delivery, not anonymous access to private S3.
          target: backendProxyTarget,
          changeOrigin: true
        },
        '/api': {
          target: backendProxyTarget,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api/, ''),
          // SSE 长连接：避免代理缓冲 / 短超时切断 /events
          timeout: 0,
          proxyTimeout: 0,
          configure: (proxy) => {
            proxy.on('proxyRes', (proxyRes, req) => {
              if (String(req.url || '').includes('/events')) {
                proxyRes.headers['cache-control'] = 'no-cache, no-transform'
                proxyRes.headers['x-accel-buffering'] = 'no'
              }
            })
          }
        },
        '/oss-server': {
          target: 'http://127.0.0.1:19000',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/oss-server/, '')
        },
        // '/map-server': {
        //   target: 'http://127.0.0.1:10654',
        //   changeOrigin: true,
        //   rewrite: (path) => path.replace(/^\/map-server/, '')
        // },
        '/geoserver': {
          target: 'http://127.0.0.1:8080/geoserver',
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/geoserver/, '')
        }
      }
    }
  }
})
