---
summary: 'Content Studio 本机 helper 的草稿、媒体、发布与公开文件重建 API 契约。'
status: 'active'
scope: '/api/content-studio、server/content 路由、token/origin 边界和公开静态 JSON。'
source_of_truth: 'server/content/app.py、publishing.py、public_build.py、src/services/contentStudio。'
read_when: '修改写作 API、发布流程、媒体上传、公开构建或鉴权时。'
update_when: 'endpoint、参数、revision、错误码、公开文件结构或鉴权边界变化时。'
verify: '运行 test:content-api，并请求成功、校验失败、冲突和公开重建失败分支。'
---

# Content Studio API

## 边界

- helper 仅绑定 `127.0.0.1:8770`（可用 `CONTENT_STUDIO_PORT` 调整）。
- 除 health 外均要求 `X-Content-Studio-Token`；state-changing 请求还要求允许的 Origin（5175/4178）。Host、方法、路径、URL/请求体大小均有限制。
- 这是单作者本机 API，不是公网博客 API。公开访客只读取 `/data/content/index.json` 与 `/data/content/entries/<id>.json`。

## 草稿

| 方法/路径 | 用途 | 关键契约 |
| --- | --- | --- |
| `GET /api/content-studio/drafts` | 草稿列表 | `page>=1`、`1<=pageSize<=100`；可选 `keyword`（标题、最多 200 字符）和 `status=DRAFT/PUBLISHED/ARCHIVED`，非法状态 422。返回 data + pagination。 |
| `POST /api/content-studio/drafts` | 新建 | metadata + content.document.v1；服务端分配 UUID、递增 publicId、revision 1。 |
| `GET /api/content-studio/drafts/<id>` | 读取 | 返回当前元数据、状态和最新 revision 文档。 |
| `PATCH /api/content-studio/drafts/<id>` | 自动保存 | metadata + expectedRevision + document；revision 不匹配返回 409，保存不覆盖其他草稿。 |
| `DELETE /api/content-studio/drafts/<id>` | 删除草稿 | 已发布条目必须先撤回或归档。 |

## 发布状态

| 方法/路径 | 用途 | 关键契约 |
| --- | --- | --- |
| `POST /api/content-studio/drafts/<id>/publications` | 发布或重新发布 | body 为 expectedRevision。成功 201，快照 revision 对应正文版本，响应 revision 为发布后的 entry 当前 revision，可直接继续编辑。 |
| `DELETE /api/content-studio/drafts/<id>/publication` | 撤回 | 成功 204；移除公开快照，草稿回到 DRAFT。 |
| `POST /api/content-studio/drafts/<id>/archive` | 归档 | 同时撤回公开版本，revision 必须匹配。 |
| `POST /api/content-studio/drafts/<id>/restore` | 恢复为草稿 | 不自动重新发布。 |

公开快照采用备份/回滚与 per-draft lock；重新发布成功前保留旧公开版本。

## 媒体

| 方法/路径 | 用途 |
| --- | --- |
| `POST /api/content-studio/media` | `application/octet-stream` 上传图片到 staging；Pillow 解码、尺寸/像素/大小校验，UUID 文件名。 |
| `POST /api/content-studio/media/upload-pending` | 将待验证媒体上传 COS 并做 CDN HEAD 验证。 |
| `POST /api/content-studio/media/<id>/upload` | 上传单个媒体并验证。 |
| `GET /api/content-studio/media/<id>/raw` | 仅内部编辑器使用的 raw 图片预览，不作为公开媒体 URL。 |

发布引用媒体必须为 `REMOTE_VERIFIED`、匿名可读且 URL 稳定；未验证媒体会在发布时尝试上传并复查。

## 本地公开文件重建

`POST /api/content-studio/public-content/build`

- 依次执行 `scripts/content/build-public-content.mjs` 与 `check-public-content.mjs`，保留各 90 秒超时和脱敏错误输出。
- 成功：`200 {"ok":true}`。
- 失败：`500 {"error":{"code":"PUBLIC_BUILD_FAILED","message":"..."}}`。发布快照操作与重建结果分别处理，调用方不能把该失败误报成发布快照失败。
- 测试环境（`app.config.TESTING`）返回 `{"ok":true,"skipped":true}`，避免写真实公开目录。
- 前端在发布、重新发布、撤回、归档成功后调用；失败展示重试按钮，不自动部署服务器。
