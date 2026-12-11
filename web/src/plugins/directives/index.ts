import { App } from 'vue'

import vHasPermission from './v-has-Permission'


export default function install(app: App) {
  app.directive('has-permission', vHasPermission)
}