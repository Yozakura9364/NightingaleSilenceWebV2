// Real Content Studio browser acceptance. Requires an explicitly isolated
// helper + Vite environment; never runs against the owner's real drafts.
import { describe, it, expect, beforeAll, afterAll } from 'vitest'
import { createRequire } from 'node:module'

const require = createRequire(import.meta.url)
const RUN = process.env.CONTENT_STUDIO_E2E === '1' && process.env.CONTENT_STUDIO_ISOLATED === '1'
const BASE = process.env.CONTENT_STUDIO_URL
const RUN_ID = Date.now()
const suite = RUN && BASE ? describe : describe.skip
let browser

beforeAll(async () => {
  if (!RUN || !BASE) return
  const { chromium } = require('playwright')
  browser = await chromium.launch({ channel: 'chrome', headless: true })
}, 30000)

afterAll(async () => {
  if (browser) await browser.close()
})

async function newPage() {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
  await page.goto(`${BASE}/#/content-studio`)
  await page.getByRole('button', { name: '+ 新建文章', exact: true }).waitFor()
  return page
}

async function createDraft(page, title) {
  await page.getByRole('button', { name: '+ 新建文章', exact: true }).click()
  const input = page.getByRole('textbox', { name: '标题', exact: true })
  await input.waitFor()
  await input.fill(title)
}

async function openDraft(page, title) {
  await page.getByText(title, { exact: true }).click()
  await page.getByRole('textbox', { name: '标题', exact: true }).waitFor()
}

async function confirmOperation(page, buttonName) {
  await page.getByRole('button', { name: buttonName, exact: true }).click()
  await page.getByRole('button', { name: '确定', exact: true }).click()
  const updated = page.getByText('本地公开博客文件已更新。', { exact: true })
  const retry = page.getByRole('button', { name: '重试更新公开文件', exact: true })
  const outcome = await Promise.race([
    updated.waitFor({ timeout: 15000 }).then(() => 'updated'),
    retry.waitFor({ timeout: 15000 }).then(() => 'retry'),
  ])
  if (outcome === 'retry') {
    await retry.click()
    await updated.waitFor({ timeout: 15000 })
  }
}

suite('Content Studio isolated browser acceptance', () => {
  it('creates, recovers, publishes, republishes and withdraws a draft', async () => {
    const page = await newPage()
    const title = `自动化隔离：完整发布生命周期 ${RUN_ID}`
    await createDraft(page, title)
    await page.getByRole('textbox', { name: '摘要', exact: true }).fill('自动化公开版本验证。')
    await page.getByRole('textbox', { name: '标签', exact: true }).fill('博客, 自动化')
    await page.locator('.ProseMirror').fill('自动保存的原始正文。')
    await page.waitForTimeout(2400)

    await page.reload()
    await openDraft(page, title)
    await expect(page.locator('.ProseMirror').textContent()).resolves.toContain('自动保存的原始正文。')
    await confirmOperation(page, '发布')

    await page.locator('.ProseMirror').fill('重新发布后的正文，摘要和标签保留。')
    await page.waitForTimeout(2400)
    await confirmOperation(page, '重新发布')

    await page.goto(`${BASE}/#/blog`)
    const article = page.getByRole('link', { name: new RegExp(title) })
    await article.waitFor()
    await expect(article.textContent()).resolves.toContain('自动化公开版本验证。')
    await expect(article.textContent()).resolves.toContain('博客')
    await article.click()
    await expect(page.locator('.ns-content').textContent()).resolves.toContain('重新发布后的正文，摘要和标签保留。')

    await page.goto(`${BASE}/#/content-studio`)
    await openDraft(page, title)
    await confirmOperation(page, '撤回')
    await page.goto(`${BASE}/#/blog`)
    await page.getByRole('searchbox', { name: '搜索标题或摘要' }).fill(title)
    await page.getByText('没有匹配的文章', { exact: true }).waitFor()
    await page.close()
  }, 120000)

  it('uploads a pasted image, restores it and renders the internal preview', async () => {
    const page = await newPage()
    const title = `自动化隔离：剪贴板图片 ${RUN_ID}`
    await createDraft(page, title)
    await page.locator('.ProseMirror').fill('图片之前的正文。')
    await page.locator('.ProseMirror').evaluate((editor) => {
      const base64 = 'iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGM8IRfAwMDAxMDAwMDAAAAPKgE66XdrdQAAAABJRU5ErkJggg=='
      const bytes = Uint8Array.from(atob(base64), (char) => char.charCodeAt(0))
      const file = new File([bytes], 'clipboard-valid.png', { type: 'image/png' })
      const transfer = new DataTransfer()
      transfer.items.add(file)
      const event = new Event('paste', { bubbles: true, cancelable: true })
      Object.defineProperty(event, 'clipboardData', { value: transfer })
      editor.dispatchEvent(event)
    })
    await page.waitForFunction(() => document.querySelector('.ProseMirror img')?.src.startsWith('blob:'))
    await page.waitForTimeout(2400)

    await page.reload()
    await openDraft(page, title)
    await page.waitForFunction(() => document.querySelector('.ProseMirror img')?.src.startsWith('blob:'))
    await expect(page.locator('.ProseMirror').textContent()).resolves.toContain('图片之前的正文。')
    await page.getByRole('button', { name: '预览', exact: true }).click()
    await page.getByRole('dialog', { name: '发布预览' }).locator('figure img').waitFor()
    await page.close()
  }, 60000)
})
