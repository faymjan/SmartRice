import { defineConfig, presetUno, transformerDirectives, transformerVariantGroup } from 'unocss'

export default defineConfig({
  presets: [
    presetUno()
  ],
  transformers: [
    transformerDirectives(),
    transformerVariantGroup()
  ],
  shortcuts: {
    'flex-center': 'flex items-center justify-center',
    'flex-between': 'flex items-center justify-between'
  },
  theme: {
    colors: {
      primary: '#007fff',
      'text-primary': '#1d2129',
      'text-secondary': '#4e5969',
      'text-tertiary': '#6b7785',
      'text-quaternary': '#969ba5',
      'bg-page': '#f7f8fa',
      'border-base': '#e5e6eb'
    }
  }
})
