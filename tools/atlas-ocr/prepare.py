"""项目本地 OCR 环境准备。已验证的推理模型可离线复用。"""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen

BASE = Path(__file__).resolve().parent
WORK = BASE.parents[1] / "local-assets" / "atlas-ocr"
MODELS = WORK / "models"
ENV = WORK / "env"
PYTHON = ENV / "Scripts" / "python.exe"
URL = "https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0/onnx/"
FILES = {
    "PP-OCRv5/det/ch_PP-OCRv5_det_server.onnx": "0f8846b1d4bba223a2a2f9d9b44022fbc22cc019051a602b41a7fda9667e4cad",
    "PP-OCRv5/rec/ch_PP-OCRv5_rec_server.onnx": "e09385400eaaaef34ceff54aeb7c4f0f1fe014c27fa8b9905d4709b65746562a",
    "PP-OCRv6/det/PP-OCRv6_det_medium.onnx": "92078b7355007ccfffcd4c8cd441a3afd4538904d06881b29a155e1e679907c2",
    "PP-OCRv6/rec/PP-OCRv6_rec_medium.onnx": "eef444829dbbe18d7fea59a3f6eb75647518d2b3a9568d27c92e42940204894b",
}
FASTER = {
    "ch_PP-OCRv5_rec_server.fast.onnx": "68f8b5abc195d360565cf57930183b6a5ba43878a91e09e1520fd4aba439684b",
    "PP-OCRv6_rec_medium.fast.onnx": "b7d0a35a73724cd0fda68d98302a9ceef35d40e4fa8071dc65891550b7f7ae59",
}


def verify(path, digest):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError(f"文件校验失败，请检查 {path}")


def ensure_model(name, digest, offline):
    dst = MODELS / Path(name).name
    if not dst.exists():
        if offline:
            raise FileNotFoundError(dst)
        print("下载并校验", dst.name, flush=True)
        with tempfile.NamedTemporaryFile(dir=MODELS, suffix=".part", delete=False) as tmp:
            part = Path(tmp.name)
        try:
            with urlopen(URL + name, timeout=120) as source, part.open("wb") as f:
                shutil.copyfileobj(source, f, length=1024*1024)
            verify(part, digest)
            part.rename(dst)
        finally:
            part.unlink(missing_ok=True)
    verify(dst, digest)


def finalize_graphs():
    import onnx
    from onnx import helper, TensorProto
    for name, digest in FASTER.items():
        out = MODELS / name
        if not out.exists():
            model = onnx.load(MODELS / name.replace(".fast.onnx", ".onnx"))
            graph = model.graph
            [output] = graph.output
            dims = [d.dim_value or d.dim_param for d in output.type.tensor_type.shape.dim][:2]
            graph.node.extend([
                helper.make_node("ArgMax", [output.name], ["indices"], axis=2, keepdims=0),
                helper.make_node("ReduceMax", [output.name], ["scores"], axes=[2], keepdims=0),
            ])
            del graph.output[:]
            graph.output.extend([
                helper.make_tensor_value_info("indices", TensorProto.INT64, dims),
                helper.make_tensor_value_info("scores", TensorProto.FLOAT, dims),
            ])
            onnx.checker.check_model(model)
            with tempfile.NamedTemporaryFile(dir=MODELS, suffix=".part", delete=False) as tmp:
                part = Path(tmp.name)
            try:
                onnx.save(model, part)
                verify(part, digest)
                part.rename(out)
            finally:
                part.unlink(missing_ok=True)
            del model, graph, output
        verify(out, digest)


def verify_or_prepare(offline):
    """存在校验通过的加速模型时，无需再下载用于转换的原始权重。"""
    for name, digest in FILES.items():
        fast = MODELS / Path(name).with_suffix(".fast.onnx").name
        if fast.name in FASTER and fast.is_file():
            verify(fast, FASTER[fast.name])
        else:
            ensure_model(name, digest, offline)


def setup(offline):
    if sys.platform != "win32" or sys.version_info[:2] != (3, 12) or sys.maxsize < 2**32:
        raise SystemExit("请用 Windows 64 位 Python 3.12 运行此工具")
    if not (BASE / "batch.py").is_file():
        raise SystemExit("请在仓库内使用完整的 tools/atlas-ocr 工具")
    MODELS.mkdir(parents=True, exist_ok=True)
    uv = shutil.which("uv") or str(Path.home() / ".local/bin/uv.exe")
    use_uv = Path(uv).is_file()
    args = ["--offline"] if offline else []
    requirements = BASE / "requirements.txt"
    if not ENV.exists():
        if use_uv:
            subprocess.run([uv, "venv", "--no-python-downloads", "--python", sys.executable,
                            *args, ENV], check=True)
        else:
            subprocess.run([sys.executable, "-m", "venv", ENV], check=True)
        (ENV / ".atlas-local").touch()
    if not (ENV / ".atlas-local").is_file():
        raise SystemExit("目标目录已有其他环境，请先核实该目录的归属")
    if use_uv:
        subprocess.run([uv, "pip", "install", "--no-build", *args, "--python", PYTHON,
                        "-r", requirements], check=True)
    else:
        flags = ["--no-index"] if offline else []
        subprocess.run([PYTHON, "-m", "pip", "install", "--only-binary=:all:", *flags,
                        "-r", requirements], check=True)
    verify_or_prepare(offline)
    subprocess.run([PYTHON, "-I", "-B", "-X", "utf8", __file__, "--graphs"], check=True)
    print("已准备好环境，可直接运行 tools/atlas-ocr/ocr.cmd")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="只使用本地缓存")
    parser.add_argument("--graphs", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.graphs:
        verify_or_prepare(offline=True)
        finalize_graphs()
    else:
        setup(args.offline)
