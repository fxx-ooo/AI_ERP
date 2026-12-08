<script setup>
import { useRouter } from 'vue-router'
import { useSessionStore } from '@/stores/session.js'

const router = useRouter()
const store = useSessionStore()

const notices = [
  { date: '2026-12-08', tag: '功能更新', title: '单据直达入口已上线', desc: '查询结果新增「查看原单」，可直接进入单据详情核对供应商、仓库、数量与日期。' },
  { date: '2026-12-05', tag: '使用提示', title: '可见范围配置说明', desc: '账号可查看的数据按组织、仓库、业务员三个维度设定，留空的维度不限制；如有调整请联系系统管理员。' },
  { date: '2026-11-28', tag: '版本发布', title: '操作留痕与审批能力开放', desc: '涉及写入的操作需先预览再二次确认，执行与撤销均生成记录，便于后续核对。' },
  { date: '2026-11-20', tag: '系统维护', title: '内容索引维护安排', desc: '每周日 22:00 – 23:00 进行索引维护，期间检索响应可能略有延迟，其余功能不受影响。' },
]

function enter() {
  router.push(store.isLoggedIn ? '/chat' : '/login')
}
</script>

<template>
  <div class="site">
    <header class="site__header">
      <div class="site__bar">
        <a class="site__brand" href="#top" aria-label="宏智制造首页">
          <svg class="site__logo" viewBox="0 0 32 32" aria-hidden="true">
            <rect x="2" y="4" width="28" height="24" rx="3" fill="none" stroke="currentColor" stroke-width="2" />
            <path d="M2 11h28M9 11v17M16 11v17" fill="none" stroke="currentColor" stroke-width="1.6" opacity="0.7" />
            <circle cx="23" cy="18" r="3.2" fill="currentColor" />
          </svg>
          <span class="site__brand-text">
            <strong>宏智制造</strong>
            <small>HONGZHI ERP</small>
          </span>
        </a>

        <nav class="site__nav" aria-label="主导航">
          <a href="#capability">产品能力</a>
          <a href="#scenario">业务场景</a>
          <a href="#service">服务支持</a>
          <a href="#notice">公告</a>
          <a href="#about">关于我们</a>
        </nav>

        <button type="button" class="site__enter" @click="enter">
          {{ store.isLoggedIn ? '进入工作台' : '登录 / 进入工作台' }} <span aria-hidden="true">→</span>
        </button>
      </div>
    </header>

    <main id="main" class="site__main" tabindex="-1">
      <section id="top" class="hero">
        <p class="hero__pill"><span class="hero__dot" aria-hidden="true"></span>面向制造企业的业务智能工作台</p>
        <h1 class="hero__title">让每一次查询<br /><span>变成能追到原单的答案</span></h1>
        <p class="hero__sub">宏智制造 · 连接采购、库存、生产与销售的业务服务平台</p>
        <p class="hero__tags">采购协同 <span>/</span> 库存追溯 <span>/</span> 生产洞察 <span>/</span> 单据溯源</p>
        <div class="hero__actions">
          <button type="button" class="btn" @click="enter">{{ store.isLoggedIn ? '进入工作台' : '立即体验' }}</button>
          <a class="btn btn--ghost" href="#capability">了解产品能力</a>
        </div>
      </section>

      <section id="capability" class="site__section" aria-labelledby="capability-title">
        <div class="site__section-head">
          <p class="site__eyebrow">产品能力</p>
          <h2 id="capability-title">从业务问题出发，到原单凭据结束</h2>
          <p class="site__section-desc">用日常语言提问，系统给出带依据的结果；每一条数据都能回到原始单据。</p>
        </div>
        <div class="site__cards">
          <article class="site__card">
            <span class="site__card-no">01</span>
            <h3>业务查询</h3>
            <p>采购、库存、生产、销售的数据随时可查，按账号自动套用可见范围。</p>
          </article>
          <article class="site__card">
            <span class="site__card-no">02</span>
            <h3>单据溯源</h3>
            <p>查询结果附上原单入口，点开即可核对供应商、仓库、数量与日期。</p>
          </article>
          <article class="site__card">
            <span class="site__card-no">03</span>
            <h3>操作留痕</h3>
            <p>写入先预览再确认，所有操作都有记录，可追溯、可核对。</p>
          </article>
        </div>
      </section>

      <section id="scenario" class="site__band" aria-labelledby="scenario-title">
        <div>
          <p class="site__eyebrow">业务场景</p>
          <h2 id="scenario-title">覆盖日常高频的核对工作</h2>
        </div>
        <ul class="site__list">
          <li>呆滞物料盘点与金额排序</li>
          <li>采购订单到货与供应商核对</li>
          <li>库存周转与最后出库日期追溯</li>
          <li>生产缺料与工单进度查询</li>
        </ul>
      </section>

      <section id="service" class="site__section site__section--tint" aria-labelledby="service-title">
        <div class="site__section-head">
          <p class="site__eyebrow">服务支持</p>
          <h2 id="service-title">上线之后，服务才刚开始</h2>
          <p class="site__section-desc">从账号开通到日常使用，提供贯穿全周期的支持，确保每个部门都能顺利上手。</p>
        </div>
        <div class="site__cards">
          <article class="site__card">
            <span class="site__card-no">01</span>
            <h3>实施与培训</h3>
            <p>协助完成账号开通、角色配置与可见范围设定，按部门分批培训，让业务人员上手即用。</p>
          </article>
          <article class="site__card">
            <span class="site__card-no">02</span>
            <h3>日常咨询</h3>
            <p>工作日受理使用答疑与操作指引需求，常见问题可查阅系统内的九步操作指引。</p>
          </article>
          <article class="site__card">
            <span class="site__card-no">03</span>
            <h3>运行保障</h3>
            <p>系统状态每日巡检，内容索引与缓存定期维护，异常按影响范围分级响应。</p>
          </article>
        </div>
        <dl class="site__support">
          <div><dt>服务窗口</dt><dd>工作日 09:00 – 18:00</dd></div>
          <div><dt>受理方式</dt><dd>由系统管理员统一提交与跟进</dd></div>
          <div><dt>响应原则</dt><dd>按影响范围分级处理，进度可查</dd></div>
        </dl>
      </section>

      <section id="notice" class="site__section" aria-labelledby="notice-title">
        <div class="site__section-head">
          <p class="site__eyebrow">公告</p>
          <h2 id="notice-title">系统通知与版本动态</h2>
          <p class="site__section-desc">功能更新、使用提示与维护安排统一在此发布。</p>
        </div>
        <ul class="site__notices">
          <li v-for="n in notices" :key="n.date + n.title">
            <time :datetime="n.date">{{ n.date }}</time>
            <span class="site__notice-tag">{{ n.tag }}</span>
            <div>
              <h3>{{ n.title }}</h3>
              <p>{{ n.desc }}</p>
            </div>
          </li>
        </ul>
      </section>

      <section id="about" class="site__about" aria-labelledby="about-title">
        <div>
          <p class="site__eyebrow">关于我们</p>
          <h2 id="about-title">让业务数据回到可核对的事实</h2>
          <p>宏智制造业务智能工作台面向制造企业的日常经营场景，把分散在采购、库存、生产与销售环节的数据连成可追问、可追溯的线索。</p>
          <p>我们相信，一个有用的答案不只是数字，还应当说明它来自哪里、谁可以看、做过什么处理。因此每一条查询结果都附依据来源，每一次写入都留有记录。</p>
        </div>
        <dl class="site__about-facts">
          <div><dt>业务覆盖</dt><dd>采购 · 库存 · 生产 · 销售</dd></div>
          <div><dt>结果可溯</dt><dd>每条结果可回到原始单据</dd></div>
          <div><dt>权限可控</dt><dd>按角色与范围自动过滤</dd></div>
          <div><dt>操作留痕</dt><dd>写入先确认，全过程可核对</dd></div>
        </dl>
      </section>
    </main>

    <footer class="site__footer">
      <div class="site__footer-row">
        <span>宏智制造 · 业务智能工作台</span>
        <span>© 2026 宏智制造　保留所有权利</span>
      </div>
      <p class="site__footer-note">采购协同　/　库存追溯　/　生产洞察　/　单据溯源</p>
    </footer>
  </div>
</template>

<style scoped>
.site { min-height: 100vh; display: flex; flex-direction: column; background: var(--bg-raised); }

.site__header {
  border-top: 3px solid var(--accent);
  background: var(--bg-raised);
  position: sticky;
  top: 0;
  z-index: 5;
}
.site__bar {
  max-width: 1200px;
  margin: 0 auto;
  min-height: 68px;
  padding: var(--space-1) var(--space-3);
  display: flex;
  align-items: center;
  gap: var(--space-3);
}
.site__brand { display: inline-flex; align-items: center; gap: var(--space-1); color: var(--accent); text-decoration: none; }
.site__logo { width: 32px; height: 32px; flex: 0 0 auto; }
.site__brand-text { display: flex; flex-direction: column; line-height: 1.15; }
.site__brand-text strong { font-size: 17px; color: var(--fg-primary); }
.site__brand-text small { font-size: 9px; letter-spacing: 0.12em; color: var(--fg-muted); }
.site__nav { margin-left: auto; display: flex; gap: var(--space-3); }
.site__nav a { font-size: 14px; color: var(--fg-secondary); text-decoration: none; padding: 6px 0; }
.site__nav a:hover { color: var(--accent); }
.site__enter {
  border: 1px solid var(--accent);
  border-radius: 999px;
  background: var(--accent);
  color: var(--fg-on-accent);
  font-size: 13px;
  font-weight: 600;
  padding: 10px 18px;
  cursor: pointer;
  box-shadow: var(--shadow-panel);
  white-space: nowrap;
}
.site__enter:hover { background: var(--accent-hover); border-color: var(--accent-hover); }

.site__main { flex: 1; }

.hero {
  background: var(--bg-hero);
  padding: clamp(64px, 11vw, 132px) var(--space-3) clamp(72px, 10vw, 120px);
  text-align: center;
}
.hero__pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 7px 16px;
  border: 1px solid var(--border-subtle);
  border-radius: 999px;
  background: var(--bg-raised);
  color: var(--fg-secondary);
  font-size: 13px;
  box-shadow: var(--shadow-panel);
}
.hero__dot { width: 8px; height: 8px; border-radius: 50%; background: var(--status-success); }
.hero__title {
  margin: var(--space-3) 0 var(--space-2);
  font-size: clamp(34px, 6.4vw, 64px);
  line-height: 1.18;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--fg-primary);
  text-wrap: balance;
}
.hero__title span { color: var(--accent); }
.hero__sub { font-size: clamp(15px, 2vw, 18px); color: var(--fg-secondary); margin: 0; }
.hero__tags { margin: var(--space-2) 0 0; font-size: 13px; color: var(--fg-muted); letter-spacing: 0.04em; }
.hero__tags span { color: var(--border-default); margin: 0 6px; }
.hero__actions { margin-top: var(--space-4); display: flex; justify-content: center; gap: var(--space-1); flex-wrap: wrap; }
.hero__actions .btn { min-width: 148px; }

.site__section { max-width: 1100px; margin: 0 auto; padding: clamp(56px, 8vw, 88px) var(--space-3); }
.site__section-head { max-width: 620px; }
.site__eyebrow { margin: 0 0 var(--space-1); font-size: 12px; font-weight: 700; letter-spacing: 0.1em; color: var(--accent); }
.site__section h2 { margin: 0; font-size: clamp(24px, 3.4vw, 34px); line-height: 1.3; color: var(--fg-primary); }
.site__section-desc { margin: var(--space-1) 0 0; color: var(--fg-muted); line-height: 1.7; }
.site__cards { margin-top: var(--space-4); display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-2); }
.site__card {
  border: 1px solid var(--border-subtle);
  border-top: 2px solid var(--accent);
  border-radius: var(--radius-panel);
  background: var(--bg-surface);
  padding: var(--space-3);
  box-shadow: var(--shadow-panel);
}
.site__card-no { font-family: var(--font-mono); font-size: 12px; color: var(--accent); }
.site__card h3 { margin: var(--space-2) 0 var(--space-1); font-size: 18px; color: var(--fg-primary); }
.site__card p { margin: 0; font-size: 14px; line-height: 1.7; color: var(--fg-secondary); }

.site__band {
  background: var(--bg-canvas);
  border-top: 1px solid var(--border-subtle);
  padding: clamp(48px, 7vw, 76px) var(--space-3);
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: var(--space-4);
  max-width: none;
}
.site__band > div { max-width: 520px; margin-left: auto; }
.site__band h2 { margin: 0; font-size: clamp(22px, 3vw, 30px); color: var(--fg-primary); }
.site__list { list-style: none; margin: 0; padding: 0; max-width: 520px; }
.site__list li { padding: var(--space-1) 0 var(--space-1) var(--space-2); border-bottom: 1px solid var(--border-subtle); color: var(--fg-secondary); font-size: 14px; }
.site__list li::before { content: '—'; color: var(--accent); margin-right: var(--space-1); }

.site__section--tint { max-width: none; background: var(--bg-canvas); border-top: 1px solid var(--border-subtle); border-bottom: 1px solid var(--border-subtle); }
.site__section--tint > * { max-width: 1100px; margin-left: auto; margin-right: auto; }

.site__support {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-2);
  margin: var(--space-4) auto 0;
  padding: var(--space-2) 0 0;
  border-top: 1px solid var(--border-default);
}
.site__support dt { font-size: 12px; color: var(--fg-muted); margin-bottom: 6px; }
.site__support dd { margin: 0; font-size: 14px; color: var(--fg-primary); font-weight: 600; }

.site__notices { list-style: none; margin: var(--space-4) 0 0; padding: 0; border-top: 1px solid var(--border-subtle); }
.site__notices li {
  display: grid;
  grid-template-columns: 110px 92px minmax(0, 1fr);
  align-items: start;
  gap: var(--space-2);
  padding: var(--space-2) 0;
  border-bottom: 1px solid var(--border-subtle);
}
.site__notices time { font-family: var(--font-mono); font-size: 13px; color: var(--fg-muted); padding-top: 2px; }
.site__notice-tag {
  display: inline-block;
  justify-self: start;
  padding: 3px 10px;
  border-radius: var(--radius-button);
  background: var(--bg-accent-soft);
  color: var(--accent);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}
.site__notices h3 { margin: 0 0 4px; font-size: 16px; color: var(--fg-primary); }
.site__notices p { margin: 0; font-size: 14px; line-height: 1.7; color: var(--fg-secondary); }

.site__about {
  display: grid;
  grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
  gap: var(--space-4);
  max-width: 1100px;
  margin: 0 auto;
  padding: clamp(56px, 8vw, 88px) var(--space-3);
}
.site__about h2 { margin: 0 0 var(--space-2); font-size: clamp(24px, 3.4vw, 34px); line-height: 1.3; color: var(--fg-primary); }
.site__about p:not(.site__eyebrow) { margin: 0 0 var(--space-2); line-height: 1.9; color: var(--fg-secondary); font-size: 15px; }
.site__about-facts { margin: 0; padding: var(--space-2); border: 1px solid var(--border-subtle); border-radius: var(--radius-panel); background: var(--bg-surface); align-self: start; }
.site__about-facts div { padding: var(--space-1) 0; border-bottom: 1px solid var(--border-subtle); }
.site__about-facts div:last-child { border-bottom: 0; }
.site__about-facts dt { font-size: 12px; color: var(--fg-muted); margin-bottom: 4px; }
.site__about-facts dd { margin: 0; font-size: 14px; color: var(--fg-primary); font-weight: 600; }

.site__footer { border-top: 1px solid var(--border-subtle); background: var(--bg-raised); padding: var(--space-3); }
.site__footer-row { max-width: 1100px; margin: 0 auto; display: flex; justify-content: space-between; gap: var(--space-2); font-size: 13px; color: var(--fg-secondary); }
.site__footer-note { max-width: 1100px; margin: var(--space-1) auto 0; font-size: 12px; color: var(--fg-muted); }

@media (max-width: 960px) {
  .site__nav { display: none; }
  .site__cards { grid-template-columns: minmax(0, 1fr); }
  .site__band { grid-template-columns: minmax(0, 1fr); }
  .site__band > div { margin-left: 0; }
  .site__about { grid-template-columns: minmax(0, 1fr); }
  .site__support { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 560px) {
  .site__bar { padding: var(--space-1) var(--space-2); min-height: 60px; }
  .site__enter { padding: 8px 12px; font-size: 12px; }
  .hero__actions .btn { min-width: 0; width: 100%; }
  .site__footer-row { flex-direction: column; }
  .site__notices li { grid-template-columns: minmax(0, 1fr); gap: 6px; }
  .site__notice-tag { justify-self: start; }
}
</style>
