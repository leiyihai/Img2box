"""
按 4×3 网格裁剪烘焙贴图，保留十字形 6 个天空盒面。

4×3 编号（从左到右，从上到下）：
    1  2  3  4
    5  6  7  8
    9 10 11 12

删除 1,3,4,9,11,12 → 保留 2,5,6,7,8,10
对应命名：top, left, right, front, back, bottom

用法：
    python split_skybox.py                        # 裁剪 output/ 所有 PNG
    python split_skybox.py output/xxx.png          # 裁剪指定文件
"""

import argparse
from pathlib import Path
from PIL import Image

OUTPUT_DIR = Path(__file__).resolve().parent / "output"
SKYBOX_DIR = Path(__file__).resolve().parent / "skybox"

# 4×3 网格中保留的格子编号（从 1 开始）→ 对应面名
KEEP = {
    2: "top",
    5: "left",
    6: "right",
    7: "front",
    8: "back",
    10: "bottom",
}

COLS, ROWS = 4, 3


def process_one(input_path: Path, out_dir: Path):
    print(f"\n--- {input_path.name} ---")
    img = Image.open(input_path).convert("RGB")
    w, h = img.size

    cw = w // COLS  # 每格宽
    ch = h // ROWS  # 每格高
    print(f"  图片: {w}x{h} → 每格 {cw}x{ch}")

    out_dir.mkdir(parents=True, exist_ok=True)

    for num, face_name in sorted(KEEP.items()):
        col = (num - 1) % COLS
        row = (num - 1) // COLS
        left = col * cw
        upper = row * ch
        box = (left, upper, left + cw, upper + ch)

        face_img = img.crop(box)
        out_path = out_dir / f"{face_name}.png"
        face_img.save(out_path)
        kb = out_path.stat().st_size / 1024
        print(f"  格{num:2d} ({col+1},{row+1}) → {face_name}.png  ({kb:.0f} KB)")

    print(f"  -> {out_dir}/")


def main():
    parser = argparse.ArgumentParser(description="裁剪烘焙贴图为 6 个天空盒面")
    parser.add_argument("input", nargs="?",
                        help="输入 PNG (默认: 处理 output/ 所有 PNG)")
    parser.add_argument("-o", "--output",
                        help="输出目录 (默认: ./skybox/<文件名>/)")
    args = parser.parse_args()

    if args.input:
        p = Path(args.input).resolve()
        if not p.exists():
            print(f"错误: 文件不存在: {p}")
            return 1
        out_dir = Path(args.output).resolve() if args.output else SKYBOX_DIR / p.stem
        process_one(p, out_dir)
    else:
        if not OUTPUT_DIR.exists():
            print("错误: output 目录不存在")
            return 1
        pngs = sorted(OUTPUT_DIR.glob("*.png"))
        if not pngs:
            print("output 中没有 PNG")
            return 1
        print(f"找到 {len(pngs)} 个文件")
        for p in pngs:
            process_one(p, SKYBOX_DIR / p.stem)

    return 0


if __name__ == "__main__":
    exit(main())
