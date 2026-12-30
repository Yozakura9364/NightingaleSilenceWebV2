# 三卷《艾欧泽亚百科全书》本地 OCR

从 V2 根目录调用 `tools\atlas-ocr\ocr.cmd`。此工具针对每卷 310 页、整页扫描图和第三卷首页方向编写。它只生成逐页识别缓存，不连接网站、上传 PDF 或改写原书。

## 直接运行

```powershell
# 第二卷第 12 页，完成前三轮
& .\tools\atlas-ocr\ocr.cmd 2-012 3
# 指定多页时用引号包住列表
& .\tools\atlas-ocr\ocr.cmd '2-012,1-050,3-107' 3
# 使用原有样本顺序的前 8 页
& .\tools\atlas-ocr\ocr.cmd 8 3
# 完整处理三卷，按需运行
& .\tools\atlas-ocr\ocr.cmd all 3
```

第一个参数为样本数（1 到 30）、`卷-页` 列表或 `all`。样本顺序见 [batch.py](batch.py) 的 `samples`，样本数与连续页码含义不同。第二个参数为目标轮数（1 到 3），省略时为 3。无参数双击时默认 8 页三轮。`--help` 显示用法。

输入默认为用户下载目录，文件名分别匹配 `*艾欧泽亚百科全书I_*.pdf`、`*艾欧泽亚百科全书II_*.pdf`、`*艾欧泽亚百科全书III_*.pdf`。每卷保留一个匹配文件。要改用其他目录，在当前 PowerShell 设置 `$env:ATLAS_PDF_DIR`。更换版本时，同时为 `$env:ATLAS_CACHE` 指定独立的本地目录，避免复用旧结果。

## 断点和资源占用

- `local-assets/atlas-ocr/` 已由项目忽略。`env/` 是工具专用 Python 环境，`models/` 是推理权重，`cache/gpu/` 与 `cache/cpu/` 存放各自的结果。模型位置可用 `ATLAS_MODELS` 指定。
- 默认使用 CUDA。若无合适的显卡或希望节省提交量，可在单独的 PowerShell 中设置 `$env:CPU = '1'`。纯 CPU 较慢，框和文字可能与 GPU 有差异。若已手动设置 `ATLAS_CACHE`，请自行按设备分目录。
- 每轮只加载对应模型，逐页处理，逐批生成裁剪图，单页单轮成功后原子保存。中断后直接重复原命令，`processed` 和 `skipped` 按页和轮次计数。已完成的轮次不会重算。不要并发写同一份缓存，也不应为提速并行启动多份模型。
- 每页为一个 `卷-三位页码.json.gz` 文件。解压后的 JSON 有 `v`、`n`、`size` 和 `passes`，每轮包含行列表，每行为四角坐标、检测分数、文字、识别分数和逐字符分数。缓存是中间结果，正文仍需校对。
- [peak.py](peak.py) 在退出时向标准错误流写入本次进程的峰值提交量、峰值工作集和用时。请勿将 PDF、模型、环境、缓存或识别内容放进 `public`、前端资源、Git 或发布包。

## 环境缺失时

已配置的工作区直接运行即可。在新的 Windows 工作区，使用 64 位 Python 3.12 和 [prepare.py](prepare.py) 重建环境。`prepare` 优先使用本机 Codex 的 Python，或使用 `py -3.12`。需要更换时将 `ATLAS_PYTHON` 设为解释器的完整路径。安装使用 `uv` 或 `pip`，依赖固定在 [requirements.txt](requirements.txt)，不会修改站点的 Node 依赖。

```powershell
# 首次恢复，可联网下载数 GB 的 Python 依赖和经校验的 RapidOCR 模型
& .\tools\atlas-ocr\ocr.cmd prepare
# 若依赖已缓存且 models 下已有四个有效模型，可改用离线恢复
& .\tools\atlas-ocr\ocr.cmd prepare --offline
```

初始化会校验四个模型的 SHA-256。缺少 `.fast.onnx` 时，从相应识别模型生成只返回类别与概率的计算图。校验失败时先检查文件来源，避免对不明环境执行覆盖操作。

## 回归检查

```powershell
& .\tools\atlas-ocr\ocr.cmd test
```

[测试](test_batch.py) 使用合成数据核对选页、去重、分轮、续跑、写入失败保护与缓存检查，无需原书或 GPU。改动识别逻辑后，在单独的 `ATLAS_CACHE` 下实测同一设备和同批页面，比较解压后的 JSON，再重复运行确认 `processed=0`。
