// 先启动 Vite，再使用全局 Playwright + 系统 Chrome：
//   FURNITURE_E2E=1 NODE_PATH=$(npm root -g) npx vitest run --config vitest.config.ts tests/content/furniture/furniture-page.spec.mjs
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { createRequire } from 'node:module'
import { mkdir, rm, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const RUN_E2E = process.env.FURNITURE_E2E === '1'
const BASE_URL = process.env.FURNITURE_E2E_URL || 'http://127.0.0.1:5175'
const SAVE_SCREENSHOTS = process.env.FURNITURE_E2E_SHOTS === '1'
const require = createRequire(import.meta.url)
const ROOT = fileURLToPath(new URL('../../../', import.meta.url))
const SHOT_DIRECTORY = path.join(ROOT, 'local-assets', 'furniture')
// 2×2 测试图：只验证“目录里有图 → 卡片封面与详情显示实机图”的通路，不是展示素材。
const TEST_SHOT_PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAFElEQVR42mNkYGD4z8DAwMgABYwMDAAAGgAB9HFkpgAAAABJRU5ErkJggg==',
  'base64'
)
let browser

async function saveScreenshot(page, name) {
  if (!SAVE_SCREENSHOTS) return
  await expect
    .poll(() =>
      page.locator('.housing-page').evaluate((element) => getComputedStyle(element).opacity)
    )
    .toBe('1')
  await page.waitForLoadState('networkidle')
  await mkdir('tasks', { recursive: true })
  await page.screenshot({ path: `tasks/furniture-${name}.png`, fullPage: false })
}

// expect.poll 默认只等 1s；页面有入场动画且用例共享浏览器，统一放宽到 5s，
// 避免偶发超时（超时的轮询会在页面关闭后残留为未处理拒绝，盖住真实失败原因）。
const POLL = { timeout: 5000 }
// 真实图标来自外部 CDN，和本地 UI 挂载使用不同的超时。
const IMAGE_POLL = { timeout: 30000 }

async function expectVisible(locator) {
  await expect.poll(() => locator.isVisible(), POLL).toBe(true)
}

async function expectHidden(locator) {
  await expect
    .poll(async () => (await locator.count()) === 0 || !(await locator.isVisible()), POLL)
    .toBe(true)
}

async function expectFocused(locator) {
  await expect
    .poll(() => locator.evaluate((element) => element === document.activeElement), POLL)
    .toBe(true)
}

async function openCatalog(page) {
  const response = page.waitForResponse(
    (entry) => entry.url().endsWith('/data/ffxiv/furniture/catalog.json') && entry.ok()
  )
  await page.goto(`${BASE_URL}/#/ffxiv/housing/furniture`, { waitUntil: 'domcontentloaded' })
  await response
  await page.locator('.furniture-card').first().waitFor()
  await expect.poll(() => page.locator('.furniture-card').count()).toBe(24)
  await expect.poll(() => page.locator('.vite-error-overlay').count()).toBe(0)
  await expect
    .poll(
      () =>
        page
          .locator('.furniture-card img')
          .first()
          .evaluate((image) => image.naturalWidth),
      IMAGE_POLL
    )
    .toBeGreaterThan(0)
}

const suite = RUN_E2E ? describe : describe.skip

suite('furniture catalog browser workflow', () => {
  beforeAll(async () => {
    const { chromium } = require('playwright')
    browser = await chromium.launch({ channel: 'chrome', headless: true })
  })

  afterAll(async () => {
    await browser?.close()
  })

  it('loads, searches, loads more, and restores a sourced detail deep link', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 1280, height: 720 } })
    const problems = []
    page.on('pageerror', (error) => problems.push(`pageerror: ${error.message}`))
    page.on('console', (message) => {
      if (message.type() === 'error') problems.push(`console: ${message.text()}`)
    })
    page.on('requestfailed', (request) => {
      if (request.url().startsWith(BASE_URL)) {
        problems.push(`requestfailed: ${request.url()} ${request.failure()?.errorText}`)
      }
    })

    try {
      await openCatalog(page)
      const catalogResponse = await page.request.get(
        `${BASE_URL}/data/ffxiv/furniture/catalog.json`
      )
      const catalog = await catalogResponse.json()
      const craftItem = catalog.items.find((item) => item.acquisitionKinds.includes('craft'))
      expect(craftItem).toBeTruthy()
      // 外层间距由房屋页统一提供，首张卡片与筛选栏顶端对齐，不再叠加工具栏或内边距。
      expect(
        await page.evaluate(() => {
          const results = document.querySelector('.furniture-browser__results')
          const firstCard = document.querySelector('.furniture-card')
          const filterButton = document.querySelector('[data-filter-toggle]')
          const heading = document.querySelector('.furniture-filters__heading')
          const count = document.querySelector('.furniture-browser__count')
          return {
            toolbarCount: document.querySelectorAll('.furniture-browser__toolbar').length,
            filterButtonTakesSpace: filterButton ? filterButton.getClientRects().length > 0 : false,
            cardTopOffset: Math.round(
              firstCard.getBoundingClientRect().top - results.getBoundingClientRect().top
            ),
            resultsPaddingTop: parseFloat(getComputedStyle(results).paddingTop),
            aligned:
              firstCard.getBoundingClientRect().top ===
              document.querySelector('.furniture-browser__sidebar').getBoundingClientRect().top,
            countInsideHeading: heading.contains(count),
            countText: count.textContent.replace(/\s+/g, ''),
            headingCount: heading.querySelectorAll('.furniture-browser__count').length
          }
        })
      ).toEqual({
        toolbarCount: 0,
        filterButtonTakesSpace: false,
        cardTopOffset: 0,
        resultsPaddingTop: 0,
        aligned: true,
        countInsideHeading: true,
        countText: `${catalog.items.length}件结果`,
        headingCount: 1
      })
      await saveScreenshot(page, 'desktop')

      await page.getByRole('searchbox', { name: '搜索', exact: true }).fill(craftItem.names.zh)
      await expect.poll(() => page.url()).toMatch(/[?&]q=/)
      await page.locator(`[data-item-id="${craftItem.itemId}"]`).waitFor()
      const sourcesResponse = page.waitForResponse(
        (entry) => entry.url().endsWith('/data/ffxiv/furniture/acquisitions.json') && entry.ok()
      )
      await page.locator(`[data-item-id="${craftItem.itemId}"]`).click()
      await sourcesResponse
      const dialog = page.getByRole('dialog')
      await expectVisible(dialog)
      await expectVisible(dialog.getByRole('heading', { name: craftItem.names.zh, exact: true }))
      await expectVisible(page.locator('.acquisition-card').first())
      await expect
        .poll(() => page.locator('.acquisition-card').first().textContent())
        .toContain('Recipe')
      expect(page.url()).toContain(`item=${craftItem.itemId}`)
      const detailIcon = dialog.locator('.furniture-detail__media img')
      await expectVisible(detailIcon)
      await expect
        .poll(() => detailIcon.evaluate((image) => image.naturalWidth), IMAGE_POLL)
        .toBeGreaterThan(0)
      await saveScreenshot(page, 'detail')

      await page.reload({ waitUntil: 'domcontentloaded' })
      await expectVisible(dialog)
      await expectVisible(dialog.getByRole('heading', { name: craftItem.names.zh, exact: true }))
      await page.keyboard.press('Escape')
      await expect.poll(() => page.getByRole('dialog').count()).toBe(0)
      expect(page.url()).not.toContain('item=')

      await page
        .locator('.furniture-filters')
        .getByRole('button', { name: '重置筛选', exact: true })
        .click()
      await expect.poll(() => page.locator('.furniture-card').count()).toBe(24)
      await page.locator('.furniture-card').first().click()
      await expectVisible(dialog)
      const beforeNext = page.url()
      await page.getByRole('button', { name: '下一件家具', exact: true }).click()
      await expect.poll(() => page.url()).not.toBe(beforeNext)
      await page.keyboard.press('Escape')
      await expect.poll(() => page.getByRole('dialog').count()).toBe(0)

      const initialCount = await page.locator('.furniture-card').count()
      await page.getByRole('button', { name: '加载更多', exact: true }).click()
      await expect.poll(() => page.locator('.furniture-card').count()).toBeGreaterThan(initialCount)
      expect(page.url()).toMatch(/[?&]page=[2-9]/)
      expect(problems).toEqual([])
    } finally {
      await page.close()
    }
  }, 45000)

  it('filters CN store furniture and follows a set member without losing the search or focus', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 1280, height: 800 } })
    const catalog = page.waitForResponse((response) => response.url().endsWith('/furniture/catalog.json'))
    try {
      await page.goto(`${BASE_URL}/#/ffxiv/housing/furniture`, { waitUntil: 'domcontentloaded' })
      const { items } = await (await catalog).json()
      const count = items.filter((item) => item.acquisitionKinds.includes('store')).length
      expect(count).toBeGreaterThan(0)
      const source = page.locator('#furniture-source')
      await source.selectOption({ label: '商城' })
      await expect.poll(() => page.url()).toContain('source=store')
      await expect.poll(() => page.locator('.furniture-browser__count').innerText()).toContain(String(count))
      await page.getByRole('searchbox', { name: '搜索', exact: true }).fill('28501')
      const card = page.locator('[data-item-id="28501"]')
      await card.click()
      const offers = page.locator('.store-offer')
      await expect.poll(() => offers.count()).toBe(2)
      expect(await offers.locator('.store-offer__source').allInnerTexts()).toEqual(['商城', '商城'])
      expect(await offers.locator('.store-offer__status').allTextContents()).toEqual(['在售', '在售'])
      expect(await offers.locator('.store-offer__type').allTextContents()).toEqual(['单品', '套装'])
      expect(await offers.locator('.store-offer__price strong').allTextContents()).toEqual(['7,000', '17,500'])
      const links = offers.getByRole('link', { name: /前往商城/ })
      expect(await links.evaluateAll((nodes) => nodes.map((node) => [node.href, node.target, node.rel]))).toEqual([
        ['https://qu.sdo.com/product-detail/2969e3b96c874f7837b7', '_blank', 'noopener noreferrer'],
        ['https://qu.sdo.com/product-detail/1729035160180195328', '_blank', 'noopener noreferrer'],
      ])
      const members = offers.locator('.store-offer__members button')
      expect(await members.count()).toBe(5)
      await members.nth(1).focus()
      await page.keyboard.press('Enter')
      await expect.poll(() => page.url()).toContain('item=28502')
      await expectVisible(page.getByRole('heading', { name: '复制原画«红莲群像»', exact: true }))
      await expectFocused(page.locator('[data-dialog-close]'))
      expect(await members.nth(1).getAttribute('aria-current')).toBe('true')
      await page.keyboard.press('Escape')
      await expectHidden(page.getByRole('dialog'))
      expect(await source.inputValue()).toBe('store')
      expect(page.url()).toContain('q=28501')
      await expectFocused(card)
    } finally {
      await page.close()
    }
  }, 30000)

  it('distinguishes set-only items and whole-pack prices on a narrow screen', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 360, height: 780 }, hasTouch: true })
    try {
      const url = `${BASE_URL}/#/ffxiv/housing/furniture?source=store&item=`
      await page.goto(url + '31707', { waitUntil: 'domcontentloaded' })
      const offers = page.locator('.store-offer')
      await expectVisible(offers)
      expect(await offers.locator('h4').innerText()).toBe('红莲之狂潮系列主题海报套装')
      expect(await offers.locator('a').getAttribute('href')).toBe('https://qu.sdo.com/product-detail/2080510846021390336')
      expect(await offers.locator('.store-offer__price strong').innerText()).toBe('9,800')
      expect(await offers.locator('.store-offer__members button').count()).toBe(5)
      expect(await page.locator('.furniture-detail__content').evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true)
      await page.goto(url + '20719', { waitUntil: 'domcontentloaded' })
      await expect.poll(() => offers.count()).toBe(2)
      expect(await offers.locator('h4').allTextContents()).toEqual(['贴金地板', '贴金地板*3'])
      expect(await offers.locator('.store-offer__type').allTextContents()).toEqual(['单品', '多件装'])
      expect(await offers.locator('.store-offer__price strong').allTextContents()).toEqual(['3,500', '7,000'])
      expect(await offers.locator('.store-offer__members').count()).toBe(0)
      expect(await page.locator('.furniture-detail__content').evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true)
    } finally {
      await page.close()
    }
  }, 30000)

  it('uses a local hand-taken shot as the card cover and in the detail, with icon fallback elsewhere', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 1280, height: 720 } })
    const problems = []
    page.on('pageerror', (error) => problems.push(`pageerror: ${error.message}`))
    page.on('console', (message) => {
      if (message.type() === 'error') problems.push(`console: ${message.text()}`)
    })
    page.on('requestfailed', (request) => {
      if (request.url().startsWith(BASE_URL)) {
        problems.push(`requestfailed: ${request.url()} ${request.failure()?.errorText}`)
      }
    })

    const catalog = await (
      await page.request.get(`${BASE_URL}/data/ffxiv/furniture/catalog.json`)
    ).json()
    const listShots = async () => {
      const response = await page.request.get(`${BASE_URL}/local-assets/furniture/`)
      expect(response.ok()).toBe(true)
      return response.json()
    }
    // 已有真实手拍图的条目不碰：挑一个当前没有任何图片文件的物品放临时测试图。
    const existing = new Set(await listShots())
    const shotItem = catalog.items.find(
      (item) =>
        !['webp', 'png', 'jpg'].some((extension) => existing.has(`${item.itemId}.${extension}`))
    )
    const plainItem = catalog.items.find(
      (item) =>
        item.itemId !== shotItem.itemId &&
        item.dyeCount === 0 &&
        item.isUntradable &&
        item.acquisitionKinds.length === 0
    )
    const shotFile = path.join(SHOT_DIRECTORY, `${shotItem.itemId}.png`)

    try {
      await mkdir(SHOT_DIRECTORY, { recursive: true })
      await writeFile(shotFile, TEST_SHOT_PNG)
      expect(await listShots()).toContain(`${shotItem.itemId}.png`)

      await page.goto(`${BASE_URL}/#/ffxiv/furniture?q=${shotItem.itemId}`, {
        waitUntil: 'domcontentloaded'
      })
      const card = page.locator(`[data-item-id="${shotItem.itemId}"]`)
      await card.waitFor()
      const cover = card.locator('img.furniture-card__shot')
      await expectVisible(cover)
      await expect.poll(() => cover.evaluate((image) => image.naturalWidth)).toBeGreaterThan(0)
      // 封面是装饰图：alt 留空，卡片的可访问名称仍来自物品名称文字。
      expect(await cover.getAttribute('alt')).toBe('')
      // 卡片本身只有图片和名称：不再渲染分类/版本文字或属性角标。
      expect(await card.locator('.furniture-badge, .furniture-card__footer').count()).toBe(0)
      const coverSource = await cover.getAttribute('src')
      await saveScreenshot(page, 'desktop-shot')

      await card.click()
      const dialog = page.getByRole('dialog')
      await expectVisible(dialog)
      const preview = dialog.locator('img.furniture-detail__preview')
      await expect.poll(() => preview.evaluate((image) => image.naturalWidth)).toBeGreaterThan(0)
      expect(await preview.getAttribute('src')).toBe(coverSource)
      await page.keyboard.press('Escape')
      await expect.poll(() => page.getByRole('dialog').count()).toBe(0)

      // 没有实机图的条目仍回退为物品图标。
      await page.goto(`${BASE_URL}/#/ffxiv/furniture?q=${plainItem.itemId}`, {
        waitUntil: 'domcontentloaded'
      })
      const plainCard = page.locator(`[data-item-id="${plainItem.itemId}"]`)
      await plainCard.waitFor()
      expect(await plainCard.locator('.furniture-card__shot').count()).toBe(0)
      await expect
        .poll(
          () =>
            plainCard
              .locator('.furniture-card__fallback img')
              .evaluate((image) => image.naturalWidth),
          IMAGE_POLL
        )
        .toBeGreaterThan(0)
      await saveScreenshot(page, 'desktop-icon-fallback')
      expect(problems).toEqual([])
    } finally {
      await page.close()
      await rm(shotFile, { force: true })
    }
  }, 45000)

  it('moves the item details into a hover/focus tooltip and keeps the card to image + name', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 1280, height: 720 } })
    const problems = []
    page.on('pageerror', (error) => problems.push(`pageerror: ${error.message}`))
    try {
      await openCatalog(page)
      const catalog = await (
        await page.request.get(`${BASE_URL}/data/ffxiv/furniture/catalog.json`)
      ).json()
      // 挑一件来源齐全的家具，确认提示里把来源按既有顺序全部列出。
      const rich = catalog.items.find(
        (item) =>
          item.dyeCount > 0 &&
          !item.isUntradable &&
          item.acquisitionKinds.includes('craft') &&
          item.acquisitionKinds.some((kind) => kind === 'gil-shop' || kind === 'special-shop')
      )
      await page.getByRole('searchbox', { name: '搜索', exact: true }).fill(rich.names.zh)
      const card = page.locator(`[data-item-id="${rich.itemId}"]`)
      await card.waitFor()
      const tooltip = page.getByRole('tooltip')
      const facts = () => tooltip.locator('.furniture-facts__row')

      // 未悬停时不渲染提示层。
      expect(await tooltip.count()).toBe(0)
      // 卡片只有封面和名称：没有已移除的底部信息行、属性角标，也没有裸露的分类/版本文字。
      expect(
        await card
          .locator('.furniture-card__footer, .furniture-badge, .furniture-card__meta')
          .count()
      ).toBe(0)
      const cardText = await card.textContent()
      expect(cardText).toBe(rich.names.zh)
      // 卡片里的图片都是装饰性的：名称只以文字形式出现一次。
      expect(
        await card
          .locator('img')
          .evaluateAll((images) => images.map((image) => image.getAttribute('alt')))
      ).toStrictEqual([''])

      // 悬停：显示提示，并通过 aria-describedby 关联到卡片。
      await card.hover()
      await expectVisible(tooltip)
      expect(await card.getAttribute('aria-describedby')).toBe('furniture-card-facts')
      const labels = await facts().evaluateAll((rows) =>
        rows.map((row) => [
          row.querySelector('dt').textContent,
          row.querySelector('dd').textContent
        ])
      )
      const categoryNames = {
        furniture: '室内家具',
        yard: '庭具',
        interior: '内装',
        exterior: '外装'
      }
      expect(labels).toEqual([
        ['主分类', expect.stringContaining(categoryNames[rich.category])],
        ['物品 ID', String(rich.itemId)],
        ['版本', expect.stringMatching(/^(数据版本|实装版本) /)],
        ['染色', '是'],
        ['市场交易', '是'],
        ['获取来源', expect.stringContaining('制作')]
      ])
      await saveScreenshot(page, 'desktop-tooltip')

      // 移开：提示消失，关联解除。
      await page.mouse.move(4, 4)
      await expectHidden(tooltip)
      expect(await card.getAttribute('aria-describedby')).toBeNull()

      // 键盘聚焦：同样显示；Esc 收起但焦点留在卡片上。
      await card.focus()
      await expectVisible(tooltip)
      await page.keyboard.press('Escape')
      await expectHidden(tooltip)
      await expectFocused(card)
      // 聚焦期间移走焦点：提示消失。
      await page.keyboard.press('Shift+Tab')
      await expectHidden(tooltip)

      // 打开详情时不残留提示。
      await card.focus()
      await expectVisible(tooltip)
      await page.keyboard.press('Enter')
      const dialog = page.getByRole('dialog')
      await expectVisible(dialog)
      expect(await tooltip.count()).toBe(0)
      await page.keyboard.press('Escape')
      await expect.poll(() => page.getByRole('dialog').count()).toBe(0)
      expect(problems).toEqual([])
    } finally {
      await page.close()
    }
  }, 45000)

  it('dismisses the tooltip when the results scroll', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 1280, height: 720 } })
    try {
      await openCatalog(page)
      const tooltip = page.getByRole('tooltip')
      const card = page.locator('.furniture-card').first()
      // 入场动画期间 hover 可能被布局位移吃掉，先等动画结束。
      await expect
        .poll(() =>
          page.locator('.housing-page').evaluate((element) => getComputedStyle(element).opacity)
        )
        .toBe('1')
      await card.hover()
      await expectVisible(tooltip)
      await page.locator('.furniture-browser__results').evaluate((element) => {
        element.scrollTop += 200
      })
      await expectHidden(tooltip)
    } finally {
      await page.close()
    }
  }, 30000)

  it('does not pop the tooltip for touch pointers on mobile and still opens the detail', async () => {
    const context = await browser.newContext({
      locale: 'zh-CN',
      viewport: { width: 390, height: 844 },
      hasTouch: true,
      isMobile: true
    })
    const page = await context.newPage()
    try {
      await openCatalog(page)
      const tooltip = page.getByRole('tooltip')
      const card = page.locator('.furniture-card').first()
      // 用真实的触控点按：pointer/触摸事件 pointerType 为 touch。
      await card.tap()
      const dialog = page.getByRole('dialog')
      await expectVisible(dialog)
      expect(await tooltip.count()).toBe(0)
      await page.getByRole('button', { name: '关闭详情', exact: true }).tap()
      await expect.poll(() => page.getByRole('dialog').count()).toBe(0)
      expect(await tooltip.count()).toBe(0)
    } finally {
      await context.close()
    }
  }, 30000)

  it('keeps the shot cards in two columns without horizontal overflow on mobile', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 390, height: 844 } })
    const existing = new Set(
      await (await page.request.get(`${BASE_URL}/local-assets/furniture/`)).json()
    )
    const catalog = await (
      await page.request.get(`${BASE_URL}/data/ffxiv/furniture/catalog.json`)
    ).json()
    const shotItem = catalog.items.find(
      (item) =>
        !['webp', 'png', 'jpg'].some((extension) => existing.has(`${item.itemId}.${extension}`)) &&
        item.dyeCount > 0 &&
        !item.isUntradable &&
        item.acquisitionKinds.includes('craft') &&
        item.acquisitionKinds.some((kind) => kind === 'gil-shop' || kind === 'special-shop')
    )
    const shotFile = path.join(SHOT_DIRECTORY, `${shotItem.itemId}.png`)

    try {
      await mkdir(SHOT_DIRECTORY, { recursive: true })
      await writeFile(shotFile, TEST_SHOT_PNG)
      // 移动端搜索框在收起的筛选抽屉内，这里直接按物品 ID 深链接定位单张卡片。
      await page.goto(`${BASE_URL}/#/ffxiv/furniture?q=${shotItem.itemId}`, {
        waitUntil: 'domcontentloaded'
      })
      const card = page.locator(`[data-item-id="${shotItem.itemId}"]`)
      await card.waitFor()
      await expectVisible(card.locator('img.furniture-card__shot'))
      await expect
        .poll(() =>
          page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)
        )
        .toBe(true)
      await saveScreenshot(page, 'mobile-shot')
    } finally {
      await page.close()
      await rm(shotFile, { force: true })
    }
  }, 45000)

  it('closes the mobile drawer on category selection and Escape, then opens a full-screen detail', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 390, height: 844 } })
    try {
      await openCatalog(page)
      await expect
        .poll(() =>
          page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)
        )
        .toBe(true)
      await saveScreenshot(page, 'mobile')

      // 页面没有自己的标题栏；滚动后工具条吸顶，「筛选」按钮必须完整停在系统标题栏下方，
      // 不能被标题栏盖住（标题栏自身 sticky 且层级更高）。
      await page.evaluate(() => window.scrollTo(0, 600))
      await expect
        .poll(
          () =>
            page.evaluate(() => {
              const button = document.querySelector('[data-filter-toggle]')
              const titleBar = document.querySelector('.app-os-title-bar')
              if (!button || !titleBar) return null
              const buttonBox = button.getBoundingClientRect()
              const titleBox = titleBar.getBoundingClientRect()
              return {
                scrolled: window.scrollY > 0,
                belowTitleBar: buttonBox.top >= titleBox.bottom - 0.5,
                fullyVisible:
                  buttonBox.top >= 0 &&
                  buttonBox.bottom <= window.innerHeight &&
                  buttonBox.left >= 0 &&
                  buttonBox.right <= window.innerWidth
              }
            }),
          POLL
        )
        .toEqual({ scrolled: true, belowTitleBar: true, fullyVisible: true })

      // 手机端筛选面板收在抽屉里，结果数并进筛选按钮：关着抽屉也能看到当前结果数，
      // 并且随筛选实时更新。
      const filterButton = page.locator('[data-filter-toggle]')
      const countOnButton = async () =>
        (await filterButton.textContent()).replace(/\s+/g, '').match(/筛选·(\d+)件/)?.[1]
      const initialCount = await countOnButton()
      expect(initialCount, '筛选按钮文案应为「筛选 · N 件」').toMatch(/^\d+$/)
      await filterButton.click()
      const filterPanel = page.locator('#furniture-filter-panel')
      await expectVisible(filterPanel)
      await expectFocused(page.getByRole('searchbox', { name: '搜索', exact: true }))
      // 抽屉标题行：「筛选」标题、结果数、关闭按钮同在标题行内，互不重叠。
      const headingLayout = () =>
        filterPanel.evaluate((panel) => {
          const heading = panel.querySelector('.furniture-filters__heading')
          const count = panel.querySelector('.furniture-browser__count')
          const close = panel.querySelector('[data-filter-close]')
          if (!heading || !count || !close) return null
          const title = heading.querySelector('strong').getBoundingClientRect()
          const countBox = count.getBoundingClientRect()
          const closeBox = close.getBoundingClientRect()
          return {
            sameLine: Math.abs(countBox.top - title.top) < 8,
            countBeforeClose: countBox.right <= closeBox.left,
            closeInsidePanel: closeBox.right <= panel.getBoundingClientRect().right,
            headingCount: count.textContent.replace(/\s+/g, '').match(/\d+/)?.[0]
          }
        })
      expect(await headingLayout()).toEqual({
        sameLine: true,
        countBeforeClose: true,
        closeInsidePanel: true,
        headingCount: initialCount
      })
      await filterPanel.getByRole('button', { name: '内装', exact: true }).click()
      await expectHidden(filterPanel)
      await expect.poll(() => page.url()).toContain('category=interior')
      // 选了分类后按钮上的结果数随之变化，且与抽屉标题行里的结果数一致（不写死具体数值）。
      await expect.poll(countOnButton).not.toBe(initialCount)
      await filterButton.click()
      await expectVisible(filterPanel)
      expect(await headingLayout()).toMatchObject({ headingCount: await countOnButton() })
      await page.keyboard.press('Escape')
      await expectHidden(filterPanel)

      await page.locator('[data-filter-toggle]').click()
      await expectVisible(filterPanel)
      await page.keyboard.press('Escape')
      await expectHidden(filterPanel)
      await expectFocused(page.locator('[data-filter-toggle]'))

      await page.locator('.furniture-card').first().click()
      const dialog = page.getByRole('dialog')
      await expectVisible(dialog)
      await expect
        .poll(() => dialog.evaluate((element) => Math.round(element.getBoundingClientRect().width)))
        .toBe(390)
      await expect
        .poll(() =>
          page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)
        )
        .toBe(true)
      await page.getByRole('button', { name: '关闭详情', exact: true }).click()
      await expect.poll(() => page.getByRole('dialog').count()).toBe(0)
    } finally {
      await page.close()
    }
  }, 30000)

  it('preserves an old furniture link and keeps its filters separate from housing', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 1280, height: 800 } })
    const housingRequests = []
    const files = []
    page.on('request', (request) => {
      const path = new URL(request.url()).pathname
      if (path.startsWith('/data/ffxiv/furniture/')) files.push(path.split('/').pop())
    })
    await page.route(
      /house(helper)?\.ffxiv\.cyou\/api\/|paissadb\.zhu\.codes\/worlds|\/api\/housing\//,
      (route) => {
        housingRequests.push(route.request().url())
        return route.fulfill({ json: [] })
      }
    )
    try {
      const query = 'q=6513&category=furniture&source=craft&dye=yes&market=yes&sort=id&page=2'
      const housing = `${BASE_URL}/#/ffxiv/housing`
      const catalog = `${housing}/furniture?${query}`
      await page.goto(`${BASE_URL}/#/ffxiv/furniture?${query}&item=6513`, {
        waitUntil: 'domcontentloaded'
      })
      await expectVisible(page.getByRole('dialog', { name: '海滨座椅' }))
      expect(page.url()).toBe(`${catalog}&item=6513`)
      await expectVisible(page.locator('.acquisition-card').first())
      const recipe = page.locator('.acquisition-card').first()
      expect(await recipe.locator('.acquisition-items li').count()).toBeGreaterThan(0)
      expect((await recipe.textContent()).match(/Recipe #/g)).toHaveLength(1)
      await page.keyboard.press('Escape')
      await expect.poll(() => page.url(), POLL).toBe(catalog)
      const tabs = page.locator('.housing-tabs [role="tab"]')
      expect(await tabs.allTextContents()).toEqual(['空地查询', '住宅区介绍', '家具一览'])
      const activeTab = page.locator('.housing-tabs [aria-selected="true"]')
      expect(await activeTab.textContent()).toBe('家具一览')
      await page.getByRole('tab', { name: '住宅区介绍' }).click()
      await expect.poll(() => page.url(), POLL).toBe(`${housing}/districts`)
      await expectHidden(page.locator('.furniture-browser'))
      expect(housingRequests).toEqual([])
      await page.goBack()
      await expectVisible(page.locator('[data-item-id="6513"]'))
      expect(page.url()).toBe(catalog)
      await page.getByRole('tab', { name: '空地查询' }).click()
      await expectVisible(page.locator('.housing-workspace'))
      expect(page.url()).toBe(housing)
      await expect.poll(() => housingRequests.length, POLL).toBeGreaterThan(0)
      await page.getByRole('tab', { name: '家具一览' }).click()
      await expectVisible(page.locator('[data-item-id="6513"]'))
      expect(page.url()).toBe(catalog)
      expect(await page.locator('#furniture-search').inputValue()).toBe('6513')
      expect(await page.locator('#furniture-source').inputValue()).toBe('craft')
      expect(await page.getByRole('dialog').count()).toBe(0)
      expect(files.sort()).toEqual(['acquisitions.json', 'catalog.json'])
    } finally {
      await page.close()
    }
  }, 30000)

  it('restores the loaded grid and its scroll position until the user changes filters', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 1280, height: 720 } })
    try {
      await page.goto(`${BASE_URL}/#/ffxiv/housing/furniture?source=craft&page=3`, {
        waitUntil: 'domcontentloaded'
      })
      const cards = page.locator('.furniture-card')
      const results = page.locator('.furniture-browser__results')
      const scrollTop = () => results.evaluate((panel) => panel.scrollTop)
      await expect.poll(() => cards.count(), POLL).toBe(72)
      await results.evaluate((panel) => {
        panel.scrollTop = 450
      })
      expect(await scrollTop()).toBe(450)
      await page.getByRole('tab', { name: '住宅区介绍' }).click()
      await expectHidden(results)
      await page.getByRole('tab', { name: '家具一览' }).click()
      await expectVisible(results)
      expect(await cards.count()).toBe(72)
      expect(await scrollTop()).toBe(450)
      await page.locator('#furniture-sort').selectOption('id')
      await expect.poll(() => cards.count(), POLL).toBe(24)
      expect(await scrollTop()).toBe(0)
      expect(page.url()).toMatch(/source=craft&sort=id$/)
    } finally {
      await page.close()
    }
  }, 30000)

  it('lets users open the correct detail even if both icon resolutions fail', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 390, height: 844 } })
    try {
      await page.route('https://img.nightingalesilence.com/**', (route) => route.abort())
      await page.route('**/local-assets/furniture/', (route) => route.fulfill({ json: [] }))
      await page.goto(`${BASE_URL}/#/ffxiv/housing/furniture?q=6513`, {
        waitUntil: 'domcontentloaded'
      })
      const card = page.locator('[data-item-id="6513"]')
      await expectVisible(card.locator('.furniture-item-icon__fallback'))
      await expect.poll(() => card.locator('img').count(), POLL).toBe(0)
      await card.click()
      const detail = page.getByRole('dialog', { name: '海滨座椅' })
      await expectVisible(detail)
      await expectVisible(detail.locator('.furniture-detail__media .furniture-item-icon__fallback'))
      await expectVisible(detail.locator('.acquisition-card').first())
    } finally {
      await page.close()
    }
  }, 30000)

  it('opens the catalog from the housing launcher without a duplicate desktop icon', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 1280, height: 800 } })
    try {
      await page.goto(`${BASE_URL}/#/`, { waitUntil: 'domcontentloaded' })
      const launcher = page.locator('.os-shell-launcher')
      await expectVisible(launcher)
      await expectVisible(launcher.getByRole('link', { name: '房屋', exact: true }))
      await expect.poll(() => launcher.getByRole('link', { name: /家具/ }).count()).toBe(0)
      expect(await page.locator('a[href="#/ffxiv/furniture"]').count()).toBe(0)
      expect(
        await page.evaluate(() =>
          [...document.querySelectorAll('a[href]')].some((anchor) =>
            (anchor.getAttribute('href') ?? '').includes('/ffxiv/furniture')
          )
        )
      ).toBe(false)

      await page.route(/house(helper)?\.ffxiv\.cyou\/api\//, (route) => route.fulfill({ json: [] }))
      await launcher.getByRole('link', { name: '房屋', exact: true }).click()
      await expectVisible(page.locator('.housing-workspace'))
      expect(await page.locator('.furniture-browser').count()).toBe(0)
      await page.getByRole('tab', { name: '家具一览' }).click()
      await expectVisible(page.locator('.furniture-card').first())
      expect(page.url()).toBe(`${BASE_URL}/#/ffxiv/housing/furniture`)
      await expect.poll(() => page.locator('.vite-error-overlay').count()).toBe(0)
    } finally {
      await page.close()
    }
  }, 30000)

  it('applies night theme and English data when returning from settings', async () => {
    const page = await browser.newPage({ locale: 'zh-CN', viewport: { width: 1280, height: 720 } })
    try {
      await openCatalog(page)
      const dayBackground = await page
        .locator('.furniture-browser')
        .evaluate((element) => getComputedStyle(element).backgroundColor)
      await page.goto(`${BASE_URL}/#/settings`, { waitUntil: 'domcontentloaded' })
      await page.getByRole('button', { name: /黑夜/ }).click()
      await expect
        .poll(() => page.evaluate(() => document.documentElement.dataset.theme))
        .toBe('night')
      const languageGroup = page.getByRole('group', { name: '语言', exact: true })
      await languageGroup.getByRole('button', { name: /^英/ }).click()
      await expect.poll(() => page.evaluate(() => document.documentElement.lang)).toBe('en')
      await openCatalog(page)
      // 页面不再自带标题栏：标题由系统标题栏承担，页面内没有自己的 heading。
      expect(await page.locator('.furniture-browser h1, .furniture-browser__header').count()).toBe(
        0
      )
      // 切到英文后，页面文案跟着变：用筛选面板的地标名称验证（中文「筛选」→ Filters）。
      await expectVisible(page.getByRole('complementary', { name: 'Filters', exact: true }))
      const nightBackground = await page
        .locator('.furniture-browser')
        .evaluate((element) => getComputedStyle(element).backgroundColor)
      expect(nightBackground).not.toBe(dayBackground)
    } finally {
      await page.close()
    }
  }, 30000)
})

if (!RUN_E2E) {
  describe.skip('furniture browser E2E (set FURNITURE_E2E=1)', () => {
    it('is skipped by default', () => {})
  })
}
