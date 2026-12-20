# 国服房屋历史采集器（housing history worker）

用现成的公开 API 建立**自己的国服历史数据库**：不需要任何用户安装插件，也不需要第三方站点的页面保持可用。

- 数据源：艾欧泽亚售楼中心 `https://house.ffxiv.cyou/api`（镜像 `househelper.ffxiv.cyou`），其数据由玩家 HousingCheckXP 插件上报。
- 仅 Python 标准库（`sqlite3` / `urllib` / `http.server`），无新增依赖。
- 采集端 User-Agent 带产品名与站点地址，遵循对方 API 规范（标注来源、勿高频）；轮询间隔 120 秒，与对方 Cloudflare 边缘缓存（`cache-control: max-age=120`）对齐。

## V2 国服空地页

**基础字段不依赖门牌、售楼中心或在线详情服务。** 修改本节时保留根目录 AGENTS.md 的数据铁律，运行 `npm run test:housing`。

- 固定价格和尺寸来自[国服客户端 HousingLandSet](https://github.com/InfSein/ffxiv-datamining-mixed/blob/master/chs/HousingLandSet.csv)。在 `src/lib/housing/selkenFeed.ts` 按 339、340、341、641、979 对应表行 0 至 4，取 InitialPrice。全表核对过 31 至 60 和 1 至 30 的价格及 PlotSize 一致。有效自采值优先，缺价、零价、缺尺寸均可查表。客户端变更时重核全部 300 个地块。
- [国服抽选小区划分](https://ff14.huijiwiki.com/wiki/房屋/购买或放弃土地)自 6.3 起为个人 1–16、25–27，部队 21–24、30，混合 17–20、28–29。有效详情优先，过期退回小区规则。不得把第三方缺省零直接解释成混合。国际服不套用此表。
- 内部 `lotteryRound` 区分本轮和下轮，不恢复轮次列。自家 `first_seen`（秒）或连续完整小区扫描发现的新增空地优先，匹配的有效备选 `firstSeenAt`（毫秒）仅补缺。已知首次发现时间不晚于本轮开始则估为本轮，之后估为下轮。有效本轮门牌优先。推算不生成资格、人数和截止时间。
- 每服只在本机保存最近一次各完整小区的空地记录（`ns-housing:vacancy-history:v1:`）。首次载入存量无首次发现依据时不一律判成下轮。缺失、部分或乱序扫描不清空历史。完整扫描确认消失后重置该地块。同一小区间隔达整轮不沿用旧推算。不从历史恢复名单，不增加定时请求。


普通房屋入口只读 SelkenBox 的公开按服查询：GET https://ffxiv-housing.pages.dev/api/vacancies?worldId=<游戏世界 ID>。
24 小时覆盖数仅计算已扫 60 块的小区；未扫全不等于无空地。接口的状态 0/2 表示先到先得／抽签，不推算报名阶段、人数或截止时间。
国服仅展示本轮空地，超过 24 小时仍保留。完整小区取 last_scan，部分小区取地块 updated_at。按国服日历自动清除跨阶段的旧报名信息，换轮移除旧记录。回归运行 `npm run test:housing`。
普通房屋页不显示提供方名称。空地只能来自上面的 SelkenBox 查询，不以历史地块填补缺区。
同源 GET /api/housing/placard-details?worldId=<游戏世界 ID> 只返回白名单门牌字段。已有的本服、同区同地块新鲜自采详情优先，备选仅补相符且未过期的门牌观察，不把推算作为确认信息、不把未记录的人数当作零。前台首屏不等待详情接口；失败时空地照常可用。
本地售楼中心缓存按 Server、Area 映射、Slot + 1、ID 匹配已有抽签地块，不新增名单或覆盖。无门牌的同阶段扫描使用 scanAt，可补有效价格、可购人群和非零 FirstSeen。人数与截止要求门牌 UpdateTime 属于当前阶段且 EndTime 匹配国服日历；第三方零人数未知，原生明确零保留。离线回放不启用采集。上线前需落实来源标注、产品 User-Agent 和请求频率要求。
本机可选 `--selken-cache` 只读国服卫月房屋缓存 v2。仅回环服务在处理本机详情 GET 时按服提取，不写入观测库、不转发缓存或开放跨域读取。门牌原始阶段与人数时间戳必须相同，整区重扫仍空置时保留这两个原始时间，不用整区扫描时间刷新人数。报名和公示均校验国服日历，公示详情最多保留 24 小时。人数保留实测的 0，阶段结束时间来自国服日历。初次发现时间推算的轮次不产生报名数。缓存缺失或不匹配时回退至现有路径。此选项不启动插件侧发送工具。

本地 `--live-details` 仅适用于回环地址的 `--api-only`。5175 的详情 GET 触发一次已校验服务器 ID 的售楼中心 sales 查询。复用采集器产品 UA，同服并发合并，成功、空响应和失败均缓存 120 秒。成功时优先新快照，失败时读取仍有效的本地历史。按需读取不写采集库，不发上报，不做全服轮询。
同服、同住宅区、同小区和地块在同一报名期持续空置时，保留自家有效报名人数的最高实测值及其原始时刻。它是已知下限，不能保证实时。较低值、空值、迟到的同轮上报和售楼中心缓存过期都不能让人数回退。有效报名数保留至报名截止，公示和新轮次不继承。本机直读只在服务内存中比较当前缓存仍有的记录，重启后从卫月缓存重建。接收服务在原有观测表中保留最高值，原始查询仍返回最新上报。

国服完整扫描在换轮前后都确认同一地块为空时，优先于售楼中心较晚的首次发现记录，推算为本轮。只见上轮旧记录时不补入本轮名单。中间完整扫描已不再空置时，新的空置重新计算。

国服人数由自家有效门牌观测提供，国际服 Paissa 不参与。国服售楼中心的普通房区扫描只用于首次发现等字段，不能保证有人数。缺少有效门牌时人数保持空白。自家上报须带同一条地块观测的 `coverage=plot`、`status=vacant`、`phase`、`phaseEndsAt`、`entries` 和 `observedAt`。同一空置期间再扫房区不覆盖门牌原始时刻，已占用、未知、先到先得观测会截断旧门牌。普通 observations GET 仍只返回最新观测。验收时仅用临时隔离数据库测试上报。
下面的历史 worker 及其数据库继续独立保留；此改动未启用新调度。若部署，只开放详情 GET 路由，不公开返回原始记录的历史接口。

## 运行

```bash
# 采集一轮并退出（验证用）
python server/housing/run.py --once

# 常驻：后台采集线程 + API（默认 127.0.0.1:8790）
python server/housing/run.py

# 5175 日用入口（PowerShell）。只按需读取选中服，不启动轮询
python -B server/housing/run.py --api-only --host 127.0.0.1 --port 8790 --live-details --selken-cache "$env:APPDATA/XIVLauncherCN/pluginConfigs/SelkenBox/modules/housing/housing-scan-cache.json"

# 离线模式，仅使用本地观测与历史缓存
python server/housing/run.py --api-only
```

数据库默认在 `server/housing/data/housing.db`（已 gitignore，不进仓库）。部署到长期在线的机器上即可持续积累历史。

## 写入内容

- `poll_runs`：每轮采集的时间、总地块数、失败服列表
- `server_snapshots`：每服每轮在售地块数、最新上报时间
- `current_plots`：每服当前在售地块全量（含原始 JSON payload）
- `plot_events`：相邻两轮之间的变化（出现 / 消失 / 价格 / 报名数 / 状态变化）
- `transfers`：`/api/change` 过户流水（原房主 → 新房主、时间），按主键去重

## 查询接口

| 路由 | 说明 |
| ---- | ---- |
| `GET /api/housing/health` | 最近一轮采集状态 |
| `GET /api/housing/servers` | 28 服列表与最新快照信息 |
| `GET /api/housing/current?server=1179` | 该服当前在售地块 |
| `GET /api/housing/history?server=1179&limit=50` | 该服逐轮在售数量历史 |
| `GET /api/housing/events?server=1179&limit=100` | 地块变化事件 |
| `GET /api/housing/transfers?server=1179&limit=100&offset=0` | 过户流水 |
| `GET /api/housing/polls?limit=20` | 采集轮次记录 |

以上历史接口均只读，响应带 `Access-Control-Allow-Origin: *`。

## 本地房屋观测接口

默认监听 `127.0.0.1:8790`。使用 `--api-only` 可单独运行 API。启动前在服务端环境中设置 `HOUSING_INGEST_TOKEN` 才能上报，查询无需令牌。

| 路由 | 说明 |
| ---- | ---- |
| `POST /api/housing/observations` | 需要 `Authorization: Bearer <token>` 和 `Content-Type: application/json`。成功返回已验证的输入批次，即使其中含有未覆盖当前数据的较旧记录。 |
| `GET /api/housing/observations?region=cn&worldId=123` | 按区、房区和地块编号返回该服最新观测。无记录时返回空数组。 |
| `GET /api/housing/observations?region=global` | 返回该区域已有观测的世界列表。响应保留 `schema` 和空的 `observations`，另含 `worlds` 数组，元素为 `{region, worldId, observedAt}`。世界按 ID 排序，时间为该服最新观测时间。可用现有世界选择器将 ID 映射为名称。 |

POST 和单服 GET 的数据外层为 `{"schema":"housing.observations.v1","observations":[...]}`。

- 必填字段为 `region`（`cn` / `global`）、正整数 `worldId`、`districtId`（户外地图编号 `339`、`340`、`341`、`641`、`979`）、`ward`（1–30）、`plot`（1–60）、`observedAt`（Unix 毫秒整数）、`status`（`vacant` / `occupied` / `unknown`）和 `coverage`（`plot` / `ward`）。
- `size`（`small` / `medium` / `large`）、`audience`（`individual` / `freeCompany` / `both`）、`purchase`（`lottery` / `firstCome`）、`phase`（`entry` / `results` / `upcoming`）、非负整数 `price`、非负整数 `entries` 和 Unix 毫秒整数 `phaseEndsAt` 均可省略或为 `null`。
- 每批最多 9,000 条、4 MiB。整批校验通过后才写入。无效令牌返回 `401`，未配置令牌返回 `503`。
- `housing_observations` 表以区域、世界、地图、房区和地块为联合主键。时间较新的记录优先。同毫秒时，`plot` 优先于 `ward`，相同覆盖范围保留先收到的记录。
- 新的空置房区扫描缺少尺寸时，可沿用已知的地块尺寸。价格、报名数和抽选阶段等详情以各自的观测时间独立保存在表内。单服 GET 仅返回当前记录携带的此类详情。

### 通过服务器本机导入卫月门牌

`import_placards.py` 只从标准输入接收卫月 `export-housing-placards.mjs` 输出的单服精简批次。默认只校验，不联网、不写库。拒绝完整缓存、重复地址、非当期记录、跨服或额外字段。开发机可以先验证本地导出。

```bash
node tools/export-housing-placards.mjs 1169 | python -B "$V2_ROOT/server/housing/import_placards.py" 1169
```

仅在已授权发布指定观测时，通过已有受控通道将精简批次送到网站服务器，在服务器上将批次传给 `python3 -B server/housing/import_placards.py 1169 --apply` 的标准输入。服务端环境需有与接收服务一致的 `HOUSING_INGEST_TOKEN`，不要把令牌发给玩家或写进命令。只连接服务器回环地址 8790，不新增公网写入路由。导入后自动回读同服 `placard-details`，逐块核对地址、阶段、截止和人数。回读失败或未全部确认时，先查详情与接收状态再决定是否补送，不能仅凭 POST 回显判定成功。该命令一次执行一批，不会自动同步后续新读数。

标准库本地测试使用临时数据库和回环地址：

```bash
python -B server/housing/test_observations.py -v
```

## 服务器 ID

与前端 `src/lib/housing/regions.ts` 同步：API 的 `server` 参数是游戏内服务器 ID（1042–1201），不是下拉索引。
