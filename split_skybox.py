"""
按 4×3 网格裁剪烘焙贴图，保留十字形 6 个天空盒面。

4×3 编号（从左到右，从上到下）：
    1  2  3  4
    5  6  7  8
    9 10 11 12

删除 1,3,4,9,11,12 → 保留 2,5,6,7,8,10
对应命名：top, left, right, front, back, bottom

输出直接覆盖到 skybox/ 根目录（不带子文件夹），
方便 preview_box.blend 直接引用预览。

用法：
    python split_skybox.py           # 裁剪 output/ 所有 PNG（只保留最后一张的切图）
    python split_skybox.py file.png  # 裁剪指定文件
"""

import argparse
from pathlib import Path
from PIL import Image

OUTPUT_DIR = Path(__file__).resolve().parent / "output"
SKYBOX_DIR = Path(__file__).resolve().parent / "skybox"

# 4×3 网格 → 面名（与 preview_box.blend 中的材质命名一致）
KEEP = {
    2: "top",
    5: "left",
    6: "right",
    7: "front",
    8: "back",
    10: "bottom",
}

COLS, ROWS = 4, 3


def process_one(input_path: Path):
    """裁剪一张图，直接覆盖写入 skybox/"""
    print(f"\n--- {input_path.name} ---")
    img = Image.open(input_path).convert("RGB")
    w, h = img.size
    cw, ch = w // COLS, h // ROWS
    print(f"  图片: {w}x{h} → 每格 {cw}x{ch}")

    SKYBOX_DIR.mkdir(parents=True, exist_ok=True)

    for num, face_name in sorted(KEEP.items()):
        col = (num - 1) % COLS
        row = (num - 1) // COLS
        box = (col * cw, row * ch, (col + 1) * cw, (row + 1) * ch)
        out_path = SKYBOX_DIR / f"{face_name}.png"
        img.crop(box).save(out_path)
        kb = out_path.stat().st_size / 1024
        print(f"  格{num:2d} → {face_name}.png  ({kb:.0f} KB)")

    print(f"  -> {SKYBOX_DIR}/")


def main():
    parser = argparse.ArgumentParser(description="裁剪烘焙贴图为 6 个天空盒面")
    parser.add_argument("input", nargs="?", help="输入 PNG (默认: 处理 output/ 所有 PNG)")
    args = parser.parse_args()

    if args.input:
        p = Path(args.input).resolve()
        if not p.exists():
            print(f"错误: 文件不存在: {p}"); return 1
        process_one(p)
    else:
        if not OUTPUT_DIR.exists():
            print("错误: output 目录不存在"); return 1
        pngs = sorted(OUTPUT_DIR.glob("*.png"))
        if not pngs:
            print("output 中没有 PNG"); return 1
        print(f"找到 {len(pngs)} 个文件")
        # 逐个处理，最后一张会覆盖 skybox 中的文件
        for p in pngs:
            process_one(p)
        print(f"\n所有文件处理完毕，skybox/ 中为最后一张的切图")

    return 0


if __name__ == "__main__":
    exit(main())
