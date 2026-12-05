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
      page.locator('.ffxiv-tool-workspace').evaluate((element) => getComputedStyle(element).opacity)
    )
    .toBe('1')
  await page.waitForLoadState('networkidle')
  await mkdir('tasks', { recursive: true })
  await page.screenshot({ path: `tasks/furniture-${name}.png`, fullPage: false })
}

async function expectVisible(locator) {
  await expect.poll(() => locator.isVisible()).toBe(true)
}

async function expectHidden(locator) {
  await expect
    .poll(async () => (await locator.count()) === 0 || !(await locator.isVisible()))
    .toBe(true)
}

async function expectFocused(locator) {
  await expect
    .poll(() => locator.evaluate((element) => element === document.activeElement))
    .toBe(true)
}

async function openCatalog(page) {
  const response = page.waitForResponse(
    (entry) => entry.url().endsWith('/data/ffxiv/furniture/catalog.json') && entry.ok()
  )
  await page.goto(`${BASE_URL}/#/ffxiv/furniture`, { waitUntil: 'domcontentloaded' })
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
      { timeout: 15000 }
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
      await expect.poll(() => detailIcon.evaluate((image) => image.naturalWidth)).toBeGreaterThan(0)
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
      const expectedBadges = [
        shotItem.dyeCount > 0,
        !shotItem.isUntradable,
        shotItem.acquisitionKinds.includes('craft'),
        shotItem.acquisitionKinds.some((kind) => kind === 'gil-shop' || kind === 'special-shop')
      ].filter(Boolean).length
      expect(await card.locator('.furniture-badge').count()).toBe(expectedBadges)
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

      // 没有实机图的条目仍回退为物品图标，且不显示任何属性角标。
      await page.goto(`${BASE_URL}/#/ffxiv/furniture?q=${plainItem.itemId}`, {
        waitUntil: 'domcontentloaded'
      })
      const plainCard = page.locator(`[data-item-id="${plainItem.itemId}"]`)
      await plainCard.waitFor()
      expect(await plainCard.locator('.furniture-card__shot').count()).toBe(0)
      expect(await plainCard.locator('.furniture-badge').count()).toBe(0)
      await expect
        .poll(() =>
          plainCard.locator('.furniture-card__fallback img').evaluate((image) => image.naturalWidth)
        )
        .toBeGreaterThan(0)
      await saveScreenshot(page, 'desktop-icon-fallback')
      expect(problems).toEqual([])
    } finally {
      await page.close()
      await rm(shotFile, { force: true })
    }
  }, 45000)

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
      // 四枚角标在窄屏也要完整落在卡片内。
      const fits = await card.evaluate((element) => {
        const cardBox = element.getBoundingClientRect()
        const badgeBox = element.querySelector('.furniture-card__badges').getBoundingClientRect()
        return badgeBox.left >= cardBox.left && badgeBox.right <= cardBox.right
      })
      expect(fits).toBe(true)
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

      await page.locator('[data-filter-toggle]').click()
      const filterPanel = page.locator('#furniture-filter-panel')
      await expectVisible(filterPanel)
      await expectFocused(page.getByRole('searchbox', { name: '搜索', exact: true }))
      await filterPanel.getByRole('button', { name: '内装', exact: true }).click()
      await expectHidden(filterPanel)
      await expect.poll(() => page.url()).toContain('category=interior')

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

  it('keeps furniture off the home desktop while the direct route and housing stay available', async () => {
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

      await openCatalog(page)
      await page.goto(`${BASE_URL}/#/ffxiv/housing`, { waitUntil: 'domcontentloaded' })
      await expectVisible(page.getByRole('heading', { name: '房屋', exact: true }))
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
      await expectVisible(page.getByRole('heading', { name: 'Furniture', exact: true }))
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
