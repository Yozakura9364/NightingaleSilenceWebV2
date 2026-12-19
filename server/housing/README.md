# 国服房屋历史采集器（housing history worker）

用现成的公开 API 建立**自己的国服历史数据库**：不需要任何用户安装插件，也不需要第三方站点的页面保持可用。

- 数据源：艾欧泽亚售楼中心 `https://house.ffxiv.cyou/api`（镜像 `househelper.ffxiv.cyou`），其数据由玩家 HousingCheckXP 插件上报。
- 仅 Python 标准库（`sqlite3` / `urllib` / `http.server`），无新增依赖。
- 采集端 User-Agent 带产品名与站点地址，遵循对方 API 规范（标注来源、勿高频）；轮询间隔 120 秒，与对方 Cloudflare 边缘缓存（`cache-control: max-age=120`）对齐。

## V2 国服空地页

普通房屋入口只读 SelkenBox 的公开按服查询：GET https://ffxiv-housing.pages.dev/api/vacancies?worldId=<游戏世界 ID>。
24 小时覆盖数仅计算已扫 60 块的小区；未扫全不等于无空地。接口的状态 0/2 表示先到先得／抽签，不推算报名阶段、人数或截止时间。
普通房屋页显示完整覆盖和扫描时间，不显示提供方名称。空地只能来自上面的 SelkenBox 查询，不以历史地块填补缺区。
同源 GET /api/housing/placard-details?worldId=<游戏世界 ID> 只返回白名单门牌字段。已有的本服、同区同地块新鲜自采详情优先，备选仅补相符且未过期的门牌观察，不推断轮次、不把未记录的人数当作零。前台首屏不等待详情接口；失败时空地照常可用。
下面的历史 worker 及其数据库继续独立保留；此改动未启用新调度。若部署，只开放详情 GET 路由，不公开返回原始记录的历史接口。

## 运行

```bash
# 采集一轮并退出（验证用）
python server/housing/run.py --once

# 常驻：后台采集线程 + API（默认 127.0.0.1:8790）
python server/housing/run.py

# 启动本地 API，不轮询上游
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

标准库本地测试使用临时数据库和回环地址：

```bash
python -B server/housing/test_observations.py -v
```

## 服务器 ID

与前端 `src/lib/housing/regions.ts` 同步：API 的 `server` 参数是游戏内服务器 ID（1042–1201），不是下拉索引。
