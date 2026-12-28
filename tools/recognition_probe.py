"""离线对单张 1280x720 截图跑真 MaaFW 识别：不用模拟器、不连 Adb。

用法（以下示例在仓库根目录执行；工具也可从其他目录用绝对路径调用）：

    python tools/recognition_probe.py 截图.png 密盟兑换/数量减号.png --roi 425,220,770,395
    python tools/recognition_probe.py 截图.png --ocr "获得物资" --roi 0,0,1280,720
    python tools/recognition_probe.py 截图.png 密盟兑换/数量减号.png --overlay global

模板路径相对 image/；--overlay 会把 bilibili/ 或 global/ 依次叠在 base 上。
资源默认定位到本脚本所在仓库，也可用 --resource-root 指定另一份 resource/。

开发依赖：pip install -r requirements-dev.txt；已有 opencv-python 时也可用它读图。
--json 输出完整识别结果。退出码 0 表示识别已完成（含未命中），1 表示运行错误，2 表示参数错误。
模板在识别前会做解码与尺寸预检：不可解码/无可用模板返回 1，模板大于 ROI 返回 2；
--json 模式下框架日志出现 ERR 也返回 1（日志兜底）。
目录模板里混入非图像文件时预检直接判 1 并点名该文件，文本与 --json 模式一致。
截图与模板不自动缩放；1280x720 为项目识别基准。此工具不连接设备、不执行游戏动作。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from maa.controller import CustomController
from maa.library import Library
from maa.pipeline import JOCR, JTemplateMatch
from maa.resource import Resource
from maa.tasker import LoggingLevelEnum, Tasker

REPOSITORY = Path(__file__).resolve().parent.parent

# OpenCV imread 能解码的静态图像格式（按 Pillow 的真实格式名，不看扩展名）。
# ICO 不在其中：logo.ico 这类多帧图标 TemplateMatch 用不了，预检时明确拒绝。
TEMPLATE_FORMATS = {"PNG", "JPEG", "BMP", "WEBP", "TIFF"}

# 框架在模板异常时只写日志、不让 job 失败的已知错误文本；--json 日志兜底按此扫描。
FRAMEWORK_LOG_ERROR_PATTERNS = ("templates or threshold is empty", "templ size is too large")

# 常见图像文件头签名。Pillow 认不出格式时靠它区分「损坏的图像」与「根本不是图像」：
# 前者（如截断的 PNG）必须报错，后者（目录里的 .txt 等杂文件）由预检直接报错。
_IMAGE_SIGNATURES = (
    b"\x89PNG\r\n\x1a\n",  # PNG
    b"\xff\xd8\xff",  # JPEG
    b"GIF8",  # GIF
    b"BM",  # BMP
    b"II\x2a\x00",  # TIFF 小端
    b"MM\x00\x2a",  # TIFF 大端
    b"RIFF",  # WebP 容器头
)


def _has_image_signature(path: Path) -> bool:
    try:
        head = path.read_bytes()[:16]
    except OSError:
        return False
    if head[:4] in (b"\x00\x00\x01\x00", b"\x00\x00\x02\x00"):
        return True  # ICO / CUR
    return any(head.startswith(signature) for signature in _IMAGE_SIGNATURES)


def load_image(path: str) -> np.ndarray:
    try:
        from PIL import Image
    except ImportError:
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("需要读图依赖：python -m pip install -r requirements-dev.txt") from exc
        image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError(f"读不到截图：{path}")
        return image
    else:
        # MaaFW 的图像缓冲按 BGR 解释；PIL 读出来是 RGB，转一下。
        with Image.open(path) as image:
            return np.ascontiguousarray(np.asarray(image.convert("RGB"))[:, :, ::-1])


def _decode_template_size_cv2(path: Path) -> tuple[int, int]:
    """无 Pillow 时用 cv2 解码模板；cv2 区分不了非图像与损坏图像，一律从严报错。"""
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("需要读图依赖：python -m pip install -r requirements-dev.txt") from exc
    if path.read_bytes()[:4] in (b"\x00\x00\x01\x00", b"\x00\x00\x02\x00"):
        raise ValueError(f"模板格式不受支持：{path}（ICO 多帧图标，TemplateMatch 无法使用）")
    image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"模板无法解码：{path}")
    return image.shape[1], image.shape[0]


def _cross_check_with_cv2(path: Path) -> None:
    """环境里有 cv2 时，按框架的原生解码器（OpenCV）口径再复核一次。"""
    try:
        import cv2
    except ImportError:
        return
    if cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR) is None:
        raise ValueError(f"模板无法被 OpenCV 解码：{path}")


def _decode_template_size(path: Path) -> tuple[int, int] | None:
    """完整解码一张模板并返回 (宽, 高)。

    非图像文件返回 None（调用方 validate_templates 直接报错）；
    格式不支持或内容损坏抛 ValueError（退出码 1）。
    """
    try:
        from PIL import Image, UnidentifiedImageError
    except ImportError:
        return _decode_template_size_cv2(path)
    try:
        image = Image.open(path)
    except UnidentifiedImageError:
        if _has_image_signature(path):
            raise ValueError(f"模板无法解码：{path}（图像文件头已损坏）")
        return None
    except (OSError, SyntaxError, ValueError) as exc:
        raise ValueError(f"模板无法解码：{path}（{exc}）") from exc
    with image:
        if image.format == "ICO":
            raise ValueError(f"模板格式不受支持：{path}（ICO 多帧图标，TemplateMatch 无法使用）")
        if image.format not in TEMPLATE_FORMATS:
            raise ValueError(f"模板格式不受支持：{path}（真实格式 {image.format or '未知'}）")
        try:
            image.load()  # Image.open 是懒加载，必须强制完整解码才测得出损坏
        except (OSError, SyntaxError, ValueError) as exc:
            raise ValueError(f"模板无法完整解码：{path}（{exc}）") from exc
        size = image.size
    _cross_check_with_cv2(path)
    return size


def _template_files(resource_root: Path, bundles: list[str], template: Path) -> list[Path]:
    """展开模板集合：文件直接收，目录递归收；base + overlay 的同名副本全部纳入。"""
    files: list[Path] = []
    for bundle in bundles:
        candidate = resource_root / bundle / "image" / template
        if candidate.is_file():
            files.append(candidate)
        elif candidate.is_dir():
            files.extend(sorted(p for p in candidate.rglob("*") if p.is_file()))
    return files


def validate_templates(
    resource_root: Path,
    bundles: list[str],
    template_arg: str,
    roi: list[int],
    image_size: tuple[int, int],
) -> None:
    """识别前预检全部模板副本：格式/解码错误、无可用模板、目录模板混入非图像文件
    抛 ValueError（1，目录混非图像文件不再跳过，预检直接判 1），
    模板大于有效 ROI 抛 argparse.ArgumentTypeError（2）。正常模板不抛。"""
    roi_w, roi_h = image_size if roi == [0, 0, 0, 0] else (roi[2], roi[3])
    decodable = 0
    for path in _template_files(resource_root, bundles, Path(template_arg)):
        size = _decode_template_size(path)
        if size is None:
            # 此前是跳过，导致文本模式返回 0、--json 模式被日志兜底判 1，两模式不一致。
            raise ValueError(f"模板包含非图像文件：{path}（预检直接判 1）")
        decodable += 1
        if size[0] > roi_w or size[1] > roi_h:
            raise argparse.ArgumentTypeError(
                f"模板大于识别范围：{path} 是 {size[0]}x{size[1]}，有效 ROI 是 {roi_w}x{roi_h}"
            )
    if decodable == 0:
        raise ValueError(f"模板没有可解码的图像：{template_arg}（文件损坏、目录为空或只含非图像文件）")


def _snapshot_log_dir(log_dir: Path) -> dict[Path, int]:
    if not log_dir.is_dir():
        return {}
    return {p: p.stat().st_size for p in log_dir.rglob("*") if p.is_file()}


def _framework_log_error(log_dir: Path, before: dict[Path, int]) -> str | None:
    """--json 日志兜底：只扫本次运行新增的框架日志，命中 ERR 行返回该行。

    JSON 模式把框架 stdout 日志关到 Off 以免污染结果输出，错误只剩日志文件可查；
    前置校验漏网的框架级错误（如模板/阈值为空）在日志里以 ERR 出现，这里捞出来。
    """
    if not log_dir.is_dir():
        return None
    for path in sorted(p for p in log_dir.rglob("*") if p.is_file()):
        try:
            start = before.get(path, 0)
            if path.stat().st_size < start:
                start = 0  # 日志被轮转或截断，从头读
            with path.open("rb") as handle:
                handle.seek(start)
                text = handle.read().decode("utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            if "[ERR]" in line or any(pattern in line for pattern in FRAMEWORK_LOG_ERROR_PATTERNS):
                return line.strip()
    return None


class StubController(CustomController):
    """仅向框架提供静态图；不创建 Adb 控制器，输入回调显式拒绝动作。"""

    def __init__(self, image: np.ndarray) -> None:
        super().__init__()
        self._image = image

    def connect(self) -> bool:
        return True

    def request_uuid(self) -> str:
        return "recognition-probe"

    def get_features(self) -> int:
        return 0

    def screencap(self) -> np.ndarray:
        return self._image

    def start_app(self, intent):
        raise RuntimeError("离线工具禁止启动应用")

    def stop_app(self, intent):
        raise RuntimeError("离线工具禁止停止应用")

    def click(self, x, y):
        raise RuntimeError("离线工具禁止点击")

    def swipe(self, x1, y1, x2, y2, duration):
        raise RuntimeError("离线工具禁止滑动")


def parse_roi(text: str) -> list[int]:
    try:
        parts = [int(v) for v in text.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("--roi 需要 4 个整数：x,y,w,h") from exc
    if len(parts) != 4 or any(value < 0 for value in parts):
        raise argparse.ArgumentTypeError("--roi 需要 4 个非负整数：x,y,w,h")
    if parts != [0, 0, 0, 0] and (parts[2] == 0 or parts[3] == 0):
        raise argparse.ArgumentTypeError("--roi 的宽高必须大于 0；全屏请用 0,0,0,0")
    return parts


def parse_threshold(text: str) -> float:
    try:
        value = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("--threshold 必须为 0 到 1 之间的数值") from exc
    if not 0 <= value <= 1:
        raise argparse.ArgumentTypeError("--threshold 必须为 0 到 1 之间的数值")
    return value


def run_recognition(args) -> int:
    image = load_image(args.image)
    if image.shape[:2] != (720, 1280):
        print(f"警告：截图是 {image.shape[1]}x{image.shape[0]}，本项目基准是 1280x720；未自动缩放", file=sys.stderr)

    roi = args.roi
    if roi != [0, 0, 0, 0] and (roi[0] + roi[2] > image.shape[1] or roi[1] + roi[3] > image.shape[0]):
        raise argparse.ArgumentTypeError("--roi 超出截图范围")
    bundles = ["base"] + ([args.overlay] if args.overlay else [])
    resource_root = args.resource_root.resolve()
    if args.template:
        template = Path(args.template)
        if template.is_absolute() or ".." in template.parts:
            raise ValueError("模板路径必须相对资源包的 image/ 目录")
        if not any((resource_root / bundle / "image" / template).exists() for bundle in bundles):
            raise ValueError(f"找不到模板：{args.template}；请核对 image/ 下的路径")
        # 框架对坏模板只写日志、仍报未命中，这里在跑识别前先把模板全部验一遍。
        validate_templates(resource_root, bundles, args.template, roi, (image.shape[1], image.shape[0]))

    # 日志留在被忽略的本地目录；JSON 模式的标准输出只包含结果。
    log_dir = REPOSITORY / ".scratch/recognition-probe"
    log_snapshot = _snapshot_log_dir(log_dir) if args.json else {}
    Tasker.set_stdout_level(LoggingLevelEnum.Off if args.json else LoggingLevelEnum.Error)
    Tasker.set_log_dir(log_dir)

    resource = Resource()
    for bundle in bundles:
        if not resource.post_bundle(resource_root / bundle).wait().succeeded:
            raise RuntimeError(f"资源加载失败：{resource_root / bundle}")

    controller = StubController(image)
    if not controller.post_connection().wait().succeeded:
        raise RuntimeError("无法初始化静态图控制器")
    tasker = Tasker()
    if not tasker.bind(resource, controller):
        raise RuntimeError("无法绑定离线识别资源")

    if args.ocr:
        param = JOCR(expected=[args.ocr], roi=roi)
        detail = tasker.post_recognition("OCR", param, image)
    else:
        param = JTemplateMatch(template=[args.template], threshold=[args.threshold], roi=roi)
        detail = tasker.post_recognition("TemplateMatch", param, image)

    result = detail.wait().get()
    recognitions = [node.recognition for node in result.nodes if node.recognition] if result else []
    if not detail.succeeded or not recognitions:
        raise RuntimeError("框架识别执行失败，未返回有效结果；请检查 .scratch/recognition-probe 中的日志")
    if args.json:
        # 兜底：框架报了成功但日志里有 ERR（如模板/阈值为空）时，不能假装识别完成。
        log_error = _framework_log_error(log_dir, log_snapshot)
        if log_error is not None:
            raise RuntimeError(f"框架日志报告错误：{log_error}")
    recognition = recognitions[0]
    all_results = sorted(recognition.all_results, key=lambda item: -item.score)
    report = {
        "framework_version": Library.version(),
        "algorithm": "OCR" if args.ocr else "TemplateMatch",
        "bundles": bundles,
        "image_size": [image.shape[1], image.shape[0]],
        "roi": roi,
        "hit": recognition.hit,
        "box": list(recognition.box) if recognition.box else None,
        "results": [{"score": item.score, "box": list(item.box),
                     **({"text": item.text} if args.ocr else {})} for item in all_results],
        "device_connected": False,
        "actions_executed": False,
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
        return 0
    print("hit:", report["hit"], "box:", report["box"])
    if args.ocr:
        for result in all_results[:10]:
            print(f"  {result.score:.3f}  {result.box}  {result.text}")
    else:
        for result in all_results[:5]:
            print(f"  {result.score:.3f}  {result.box}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="离线跑一次 MaaFW 识别")
    parser.add_argument("image", help="1280x720 截图路径")
    parser.add_argument("template", nargs="?", help="模板路径，相对资源包的 image/ 目录")
    parser.add_argument("--ocr", metavar="REGEX", help="改为跑 OCR，值为 expected 正则")
    parser.add_argument("--roi", type=parse_roi, default="0,0,0,0", help="识别范围 x,y,w,h（默认全屏）")
    parser.add_argument("--threshold", type=parse_threshold, default=0.7, help="模板阈值（默认 0.7）")
    parser.add_argument("--overlay", choices=["bilibili", "global"], help="叠加差异包")
    parser.add_argument("--resource-root", type=Path, default=REPOSITORY / "resource", help="指定 resource/ 目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON 结果；未命中仍返回 0，请读取 hit 字段")
    args = parser.parse_args()

    if bool(args.template) == bool(args.ocr):
        parser.error("模板路径和 --ocr 必须且只能给一个")
    try:
        return run_recognition(args)
    except argparse.ArgumentTypeError as exc:
        parser.error(str(exc))
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"离线识别失败：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
