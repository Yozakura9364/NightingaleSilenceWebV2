"""三卷《艾欧泽亚百科全书》低内存 OCR，按轮保存并支持续跑。

在 V2 根目录运行 tools/atlas-ocr/ocr.cmd 8 3 或 tools/atlas-ocr/ocr.cmd all 3。
用 ATLAS_PDF_DIR、ATLAS_MODELS、ATLAS_CACHE 覆盖输入、模型或缓存目录。
纯 CPU 模式设 CPU=1。默认按设备分开缓存。
"""
from __future__ import annotations

import argparse
from functools import lru_cache
import gc
import gzip
import json
import os
from pathlib import Path
import sys
import tempfile
from time import perf_counter as T

HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parents[1] / "local-assets" / "atlas-ocr"
MODELS = Path(os.getenv("ATLAS_MODELS", RUNTIME / "models"))
PDF_DIR = Path(os.getenv("ATLAS_PDF_DIR", Path.home() / "Downloads"))
CPU_ONLY = os.getenv("CPU") == "1"
CACHE = Path(os.getenv("ATLAS_CACHE", RUNTIME / "cache" / ("cpu" if CPU_ONLY else "gpu")))


class AtlasOCR:
    """保持原脚本的读页、裁剪、推理和字符表规则。一个进程只加载当前轮的两个模型。"""

    def __init__(self):
        import cv2
        import numpy as np
        import onnxruntime as ort
        from pypdf import PdfReader
        from rapidocr.ch_ppocr_det.utils import DBPostProcess

        self.cv2, self.np, self.ort = cv2, np, ort
        self.PdfReader = PdfReader
        self.DBPostProcess = DBPostProcess
        cv2.setNumThreads(4)
        self.GPU = not CPU_ONLY
        if self.GPU and "CUDAExecutionProvider" not in ort.get_available_providers():
            raise RuntimeError("CUDA 不可用。可设置 CPU=1 使用独立的 CPU 缓存")
        self.providers = ["CPUExecutionProvider"]
        if self.GPU:
            bins = list((Path(sys.prefix) / "Lib/site-packages/nvidia").glob("*/bin"))
            if sys.platform == "win32":
                self._dll_dirs = [os.add_dll_directory(str(p)) for p in bins]
                os.environ["PATH"] = os.pathsep.join([*map(str, bins), os.environ.get("PATH", "")])
                ort.preload_dlls(directory="")
            self.providers.insert(0, ("CUDAExecutionProvider", {
                "arena_extend_strategy": "kSameAsRequested",
                "cudnn_conv_algo_search": "HEURISTIC",
                "cudnn_conv_use_max_workspace": "0",
                "do_copy_in_default_stream": "1",
            }))
        print("Using", "GPU" if self.GPU else "CPU", ort.__version__, flush=True)
        self.opts = ort.SessionOptions()
        self.opts.intra_op_num_threads = 2 if self.GPU else 9
        self.opts.inter_op_num_threads = 1
        self.opts.log_severity_level = 3
        self.opts.enable_cpu_mem_arena = False
        self.opts.enable_mem_pattern = False
        self.model = lru_cache(maxsize=2)(self._model)
        self.chars = lru_cache(maxsize=2)(self._chars)
        self._sources = {}

    def _model(self, kind, version):
        base = f"PP-OCRv6_{kind}_medium" if version == 6 else f"ch_PP-OCRv5_{kind}_server"
        filename = MODELS / (base + (".fast" if kind == "rec" else "") + ".onnx")
        if not filename.is_file():
            raise FileNotFoundError(f"未找到模型 {filename}，请检查 ATLAS_MODELS")
        sess = self.ort.InferenceSession(str(filename), self.opts, providers=self.providers)
        sess.disable_fallback()
        if self.GPU and sess.get_providers()[0] != "CUDAExecutionProvider":
            raise RuntimeError("CUDA 加载失败。需要 CPU 模式时可设置 CPU=1")
        return sess

    def _chars(self, version):
        mapping = self.model("rec", version).get_modelmeta().custom_metadata_map
        return [""] + mapping["character"].splitlines() + [" "]

    def page(self, v, n):
        if v not in (1, 2, 3) or not 1 <= n <= 310:
            raise ValueError(f"无效卷号或页码 {v}-{n}")
        if v not in self._sources:
            pattern = "*艾欧泽亚百科全书" + "I" * v + "_*.pdf"
            source = next(PDF_DIR.glob(pattern), None)
            if source is None:
                raise FileNotFoundError(f"{PDF_DIR} 中找不到第 {v} 卷 PDF")
            self._sources[v] = source
        cv2, np = self.cv2, self.np
        with self._sources[v].open("rb") as f:
            pdf = self.PdfReader(f)
            objects = pdf.pages[n - 1]["/Resources"]["/XObject"]
            data = next(iter(objects.values())).get_object().get_data()
        im = cv2.imdecode(np.frombuffer(data, np.uint8),
                          cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if im is None:
            raise ValueError(f"无法解码 {v}-{n:03d}")
        if (v, n) == (3, 1):
            im = cv2.rotate(im, cv2.ROTATE_180)
        return im

    def crop(self, im, b, extra, zoom, contrast):
        np, cv2 = self.np, self.cv2
        w, h, ww, hh, width = crop_shape(b, extra, zoom)
        if w < 2 or h < 2:
            return np.full((48, 48, 3), 255, np.uint8)
        center = (b[0] + b[2]) * .5
        d = (b[1] - b[0]) * .5 * ww / w
        e = (b[3] - b[0]) * .5 * hh / h
        mat = cv2.getAffineTransform(np.float32([center-d-e, center+d-e, center-d+e]),
                                     np.float32([[0, 0], [width, 0], [0, 48]]))
        a = cv2.warpAffine(im, mat, (width, 48), flags=cv2.INTER_CUBIC,
                           borderMode=cv2.BORDER_REPLICATE)
        if contrast:
            g = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY)
            low, high = np.percentile(g, [3, 80])
            if high > low + 35:
                g = np.clip((g.astype("float32") - low) * 235 / (high - low) + 10,
                            0, 255).astype("uint8")
            a = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
        return a


@lru_cache(maxsize=1)
def engine():
    """没有待办页时，不导入 CUDA、模型和 PDF 库。"""
    return AtlasOCR()

PASSES = (
    (6, 2048, False, 1.58, 1, 0.12, False, 6),
    (5, 1920, False, 1.58, 1.03, 0.17, False, 5),
    (6, 2560, False, 1.57, 1.08, 0.22, True, 6),
)
BUCKETS = ((320, 16), (768, 8), (1344, 6), (1856, 4), (2752, 2), (3808, 1))
samples = [
    (2,12),(1,11),(3,107),(1,50),(2,5),(3,6),(3,1),(1,1),(2,1),(3,7),
    (2,307),(1,308),(2,309),(3,310),(3,304),(1,7),(1,107),(3,86),(3,153),
    (2,86),(1,224),(1,153),(2,11),(2,80),(3,15),(3,305),(1,6),(3,9),(2,8),(1,10),
]


def infer(kind, version, tensor):
    ocr = engine()
    options = ocr.ort.RunOptions()
    if ocr.GPU:
        options.add_run_config_entry("memory.enable_memory_arena_shrinkage", "gpu:0")
    return ocr.model(kind, version).run(None, {"x": tensor}, options)


def detect(im, version, side, dilate, unclip):
    # 保留原来的分辨率、缩放、浮点运算顺序和检测阈值。
    ocr = engine()
    h, w = im.shape[:2]
    width = round(side * 0.67 / 32) * 32
    small = ocr.cv2.resize(im, (width, side), interpolation=ocr.cv2.INTER_AREA)
    tensor = ocr.np.ascontiguousarray(small.transpose(2, 0, 1)[None], ocr.np.float32)
    del small
    tensor /= 127.5
    tensor -= 1.
    pred = infer("det", version, tensor)[0]
    del tensor
    post = ocr.DBPostProcess(thresh=.27, box_thresh=.282, unclip_ratio=unclip,
                             use_dilation=dilate, max_candidates=3000)
    boxes, confs = post(pred, (h, w))
    return [(box.astype(ocr.np.float32), float(c)) for box, c in zip(boxes, confs)]


def crop_shape(box, extra, zoom):
    # 先按宽度分组，之后才生成实际图像。
    np = engine().np
    w = np.linalg.norm(box[0] - box[1])
    h = np.linalg.norm(box[1] - box[2])
    ww, hh = w + 2 * extra * h, h * zoom
    width = 48 if w < 2 or h < 2 else max(8, min(round(48 * ww / hh), 3800))
    return w, h, ww, hh, width


def recognize(im, boxes, reader, extra, zoom, contrast):
    ocr = engine()
    widths = [crop_shape(b, extra, zoom)[-1] for b, _ in boxes]
    ids = sorted(range(len(boxes)), key=widths.__getitem__)
    lines = [None] * len(ids)
    start = 0
    while start < len(ids):
        padded, n = next((width, n) for width, n in BUCKETS if widths[ids[start]] <= width)
        group = [i for i in ids[start:start+n] if widths[i] <= padded]
        start += len(group)
        # 保留原始批次形状和末批的零填充，避免改变浮点推理结果。
        batch = ocr.np.zeros((n, 3, 48, padded), ocr.np.float32)
        for row, i in enumerate(group):
            crop = ocr.crop(im, boxes[i][0], extra=extra, zoom=zoom, contrast=contrast)
            target = batch[row, :, :, :widths[i]]
            target[:] = crop.transpose(2, 0, 1)
            target /= 127.5
            target -= 1.
            del crop, target
        alphabet = ocr.chars(reader)
        indices, probs = infer("rec", reader, batch)
        del batch
        for i, idx, prob in zip(group, indices, probs):
            good = idx != 0
            good[1:] &= idx[1:] != idx[:-1]
            text = "".join(alphabet[k] for k in idx[good])
            scores = [round(float(s), 4) for s in prob[good]]
            lines[i] = [text, round(sum(scores) / max(1, len(scores)), 4), scores]
    return lines


def analyze(im, passid):
    alg, side, dilate, unclip, zoom, ext, contrast, reader = PASSES[passid]
    boxes = detect(im, alg, side, dilate, unclip)
    lines = recognize(im, boxes, reader, ext, zoom, contrast)
    return [[b.astype(int).ravel().tolist(), round(c, 4), *r]
            for (b, c), r in zip(boxes, lines, strict=True)]


def path(v, n):
    return CACHE / f"{v}-{n:03d}.json.gz"


def save(v, n, data):
    p = path(v, n)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(dir=p.parent, prefix=p.name + ".", suffix=".part", delete=False)
    try:
        with tmp:
            with gzip.open(tmp, "wt", encoding="utf8", compresslevel=2) as stream:
                json.dump(data, stream, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp.name, p)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def read(v, n):
    with gzip.open(path(v, n), "rt", encoding="utf8") as f:
        return json.load(f)


def process(v, n, passid, previous):
    if previous is not None:
        if (previous["v"], previous["n"]) != (v, n):
            raise ValueError(f"缓存页码不一致 {v}-{n:03d}")
        if len(previous["passes"]) > passid:
            return False
    if (len(previous["passes"]) if previous else 0) != passid:
        raise ValueError(f"缺少较早轮次 {v}-{n:03d}")
    im = engine().page(v, n)
    size = [im.shape[1], im.shape[0]]
    if previous is None:
        previous = {"v": v, "n": n, "size": size, "passes": []}
    elif previous["size"] != size:
        raise ValueError(f"缓存尺寸不一致 {v}-{n:03d}")
    lines = analyze(im, passid)
    del im
    previous["passes"].append(lines)
    save(v, n, previous)
    return True


def run(pages, count=3):
    """每轮只保留一套模型和当前页。每页每轮原子保存，重跑可从断点继续。"""
    if not 1 <= count <= len(PASSES):
        raise ValueError("轮数应为 1 至 3")
    todo = dict.fromkeys((v, n) for v, n in pages)
    start = T()
    done = 0
    for passid in range(count):
        try:
            for v, n in todo:
                if todo[v, n] is not None and todo[v, n] > passid:
                    continue
                t = T()
                previous = read(v, n) if path(v, n).exists() else None
                if process(v, n, passid, previous):
                    done += 1
                    print(f"{v}-{n:03d} pass={passid+1}/{count} done={done} "
                          f"page={T()-t:.2f}s elapsed={T()-start:.1f}s", flush=True)
                    if done % 10 == 0:
                        gc.collect()
                todo[v, n] = len(previous["passes"]) if previous is not None else passid + 1
                del previous
        finally:
            if engine.cache_info().currsize:
                engine().model.cache_clear()
                gc.collect()
    print(f"DONE processed={done} skipped={len(todo)*count-done} seconds={T()-start:.2f}", flush=True)


def select_pages(spec):
    """保留原来的样本数和 all，也支持点选，例如 1-050,2-012。"""
    if spec == "all":
        return [(v, n) for v in (1, 2, 3) for n in range(1, 311)]
    if spec.isdecimal() and 1 <= int(spec) <= len(samples):
        return samples[:int(spec)]
    selected = []
    for part in spec.split(","):
        volume, _, page = part.strip().partition("-")
        if volume not in ("1", "2", "3") or not page.isdecimal() or not 1 <= int(page) <= 310:
            raise argparse.ArgumentTypeError("请用 1 至 30 的样本数、all 或卷号-页码，例如 1-050,2-012")
        selected.append((int(volume), int(page)))
    return list(dict.fromkeys(selected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages", type=select_pages, help="样本数、all 或卷号-页码列表")
    parser.add_argument("count", nargs="?", type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()
    run(args.pages, args.count)


if __name__ == "__main__":
    main()
