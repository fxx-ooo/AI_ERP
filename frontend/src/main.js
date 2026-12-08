import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'element-plus/theme-chalk/base.css'
import 'element-plus/theme-chalk/el-message.css'
import 'element-plus/theme-chalk/el-message-box.css'
import './styles/tokens.css'
import './styles/base.css'
import App from './App.vue'
import router from './router/index.js'

// Element Plus 按使用点按需引入（写操作确认与轻提示），不做全量注册，避免把整套组件库塞进首屏。
const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
