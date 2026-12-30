import { spawnSync } from 'node:child_process'
import { cpSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'

const REPO = process.cwd()
const CATALOG = 'server/glamour/data/item_catalog.sqlite3'
const BUILD_CATALOG = `
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from item_catalog import write_item_catalog
item = lambda i, **extra: {"item_id": i, "icon": i, "names": {"zh": f"物品{i}"}, **extra}
write_item_catalog(Path(sys.argv[2]), [item(2), item(9, is_furniture=True)], {},
                   [{"mount_id": 1, "icon": 1, "names": {"zh": "陆行鸟"}}])
`

// 在临时目录里放一个最小仓库和组装好的 release，跑真实的发布包核对脚本。
describe('发布包核对', () => {
  let root
  let release

  beforeAll(() => {
    root = mkdtempSync(path.join(tmpdir(), 'ns-release-'))
    release = path.join(root, 'releases', 'new')
    for (const file of [
      'scripts/check-deploy-completeness.mjs',
      'scripts/lib/item-catalog.mjs',
      'server/glamour/item_catalog.py',
      'server/glamour/tools/check_item_catalog.py'
    ]) cpSync(path.join(REPO, file), path.join(root, file))
    for (const directory of [root, release]) {
      mkdirSync(path.join(directory, 'dist'), { recursive: true })
      writeFileSync(path.join(directory, 'dist/index.html'), '<!doctype html>')
    }
    mkdirSync(path.join(release, path.dirname(CATALOG)), { recursive: true })
  })
  afterAll(() => rmSync(root, { recursive: true, force: true }))

  const check = (target, env = process.env) => {
    const result = spawnSync(process.execPath, [path.join(root, 'scripts/check-deploy-completeness.mjs'), target], {
      encoding: 'utf8', env
    })
    return { status: result.status, output: result.stdout + result.stderr }
  }
  const buildCatalog = () => {
    const result = spawnSync('python', ['-X', 'utf8', '-c', BUILD_CATALOG, path.join(REPO, 'server/glamour'), path.join(release, CATALOG)], { encoding: 'utf8' })
    expect(result.stderr).toBe('')
  }

  it('发布包缺少数据库时失败', () => {
    const { status, output } = check(release)
    expect(status).toBe(1)
    expect(output).toContain(`${CATALOG}: file is missing`)
  })

  it('只有伪造文件头时失败', () => {
    writeFileSync(path.join(release, CATALOG), 'SQLite format 3\0')
    expect(check(release)).toMatchObject({ status: 1, output: expect.stringContaining('SQLite cannot read it') })
  })

  it('带有可用数据库时通过，传 release 根目录或 dist 都可以', () => {
    buildCatalog()
    expect(check(release)).toMatchObject({ status: 0 })
    expect(check(path.join(release, 'dist'))).toMatchObject({ status: 0 })
  })

  it('Python 不可用时按失败处理', () => {
    buildCatalog()
    const env = Object.fromEntries(Object.entries(process.env).filter(([name]) => name.toUpperCase() !== 'PATH'))
    expect(check(release, { ...env, PATH: root }).status).toBe(1)
  })
})
