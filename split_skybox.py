"""
拆分 HDRI 输入 → 6 个天空盒面 (right/left/top/bottom/front/back)

从 input/ 目录的 HDRI PNG 直接计算 6 个天空盒面，
与 hdr2skybox.py 算法一致（球面映射 + 双线性插值）。

用法：
    python split_skybox.py                          # 处理 input/ 里所有 PNG
    python split_skybox.py input/xxx.png             # 处理指定文件
    python split_skybox.py -s 512                   # 指定面尺寸
"""

import argparse
import math
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

INPUT_DIR = Path(__file__).resolve().parent / "input"
OUTPUT_BASE = Path(__file__).resolve().parent / "skybox"

FACE_NAMES = ["right", "left", "top", "bottom", "front", "back"]


def get_direction(face: int, x: int, y: int, size: int):
    """获取像素对应的世界空间归一化方向向量"""
    u = (2.0 * x + 1.0) / size - 1.0
    v = (2.0 * y + 1.0) / size - 1.0
    if face == 0:   d = np.array([1.0, -v, -u])  # right  +X
    elif face == 1: d = np.array([-1.0, -v, u])   # left   -X
    elif face == 2: d = np.array([u, 1.0, v])     # top    +Y
    elif face == 3: d = np.array([u, -1.0, -v])   # bottom -Y
    elif face == 4: d = np.array([u, -v, 1.0])    # front  +Z
    elif face == 5: d = np.array([-u, -v, -1.0])  # back   -Z
    return d / np.linalg.norm(d)


def sample(img: np.ndarray, w: int, h: int, d: np.ndarray):
    """从等距柱状投影图采样（双线性插值）"""
    x, y, z = d
    phi = math.atan2(z, x)
    if phi < 0: phi += 2.0 * math.pi
    theta = math.acos(max(-1.0, min(1.0, y)))
    u = phi / (2.0 * math.pi) * (w - 1)
    v = theta / math.pi * (h - 1)
    x0, y0 = int(u), int(v)
    x1, y1 = min(x0+1, w-1), min(y0+1, h-1)
    dx, dy = u - x0, v - y0
    c = (img[y0, x0] * (1-dx) + img[y0, x1] * dx) * (1-dy) \
      + (img[y1, x0] * (1-dx) + img[y1, x1] * dx) * dy
    return c


def process_one(input_path: Path, out_dir: Path, face_size: int, exposure: float):
    """处理单张 HDRI → 6 个天空盒面"""
    print(f"\n--- {input_path.name} ---")

    img_pil = Image.open(input_path).convert("RGB")
    img = np.array(img_pil, dtype=np.float32) / 255.0
    h, w = img.shape[:2]
    print(f"  尺寸: {w}x{h} 面尺寸: {face_size}")

    out_dir.mkdir(parents=True, exist_ok=True)

    for fi, name in enumerate(FACE_NAMES):
        face = np.zeros((face_size, face_size, 3), dtype=np.uint8)
        for y in range(face_size):
            for x in range(face_size):
                d = get_direction(fi, x, y, face_size)
                c = sample(img, w, h, d)

                # Reinhard 色调映射 + Gamma 2.2
                c = c * exposure
                c = c / (1.0 + c)
                c = np.maximum(c, 0.0) ** (1.0 / 2.2)

                r = int(min(c[0] * 255.0 + 0.5, 255.0))
                g = int(min(c[1] * 255.0 + 0.5, 255.0))
                b = int(min(c[2] * 255.0 + 0.5, 255.0))
                face[y, x] = [r, g, b]

        out_path = out_dir / f"{name}.png"
        Image.fromarray(face, mode="RGB").save(out_path)
        kb = out_path.stat().st_size / 1024
        print(f"  {name}.png ({face_size}x{face_size} {kb:.0f} KB)")

    print(f"  -> {out_dir}/")
    return True


def main():
    parser = argparse.ArgumentParser(description="从 HDRI 生成 6 个天空盒面")
    parser.add_argument("input", nargs="?",
                        help="输入 HDRI PNG (默认: 处理 input/ 所有 PNG)")
    parser.add_argument("-o", "--output",
                        help="输出目录 (默认: ./skybox/<文件名>/)")
    parser.add_argument("-s", "--size", type=int, default=1024,
                        help="面尺寸 (默认: 1024)")
    parser.add_argument("--exposure", type=float, default=1.0,
                        help="曝光 (默认: 1.0)")
    args = parser.parse_args()

    if args.input:
        p = Path(args.input).resolve()
        if not p.exists(): print(f"错误: 文件不存在: {p}"); sys.exit(1)
        out_dir = Path(args.output).resolve() if args.output else (OUTPUT_BASE / p.stem)
        ok = process_one(p, out_dir, args.size, args.exposure)
        sys.exit(0 if ok else 1)
    else:
        if not INPUT_DIR.exists(): print("错误: input 目录不存在"); sys.exit(1)
        pngs = sorted(INPUT_DIR.glob("*.png"))
        if not pngs: print("input 中没有 PNG"); sys.exit(1)
        print(f"找到 {len(pngs)} 个文件")
        ok = 0
        for p in pngs:
            out_dir = OUTPUT_BASE / p.stem
            if process_one(p, out_dir, args.size, args.exposure): ok += 1
        print(f"\n完成: {ok}/{len(pngs)} 成功")


if __name__ == "__main__":
    main()
