"""
一键烘焙 + 切图：input → output + skybox

用法：
    python run_all.py

流程：
    1. 检查 input/ 中有且只有 1 张 PNG
    2. 清空 output/ 和 skybox/
    3. 调用 Blender 烘焙 → output/xxx.png
    4. 裁剪 4×3 网格 → skybox/{right,left,top,bottom,front,back}.png
    5. 打开 preview_box.blend 即可预览
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
INPUT_DIR = ROOT_DIR / "input"
OUTPUT_DIR = ROOT_DIR / "output"
SKYBOX_DIR = ROOT_DIR / "skybox"
BLENDER_EXE = ROOT_DIR / "blender-5.1.2-windows-x64" / "blender.exe"
BLEND_FILE = ROOT_DIR / "hdri2box.blend"
BAKE_SCRIPT = ROOT_DIR / "bake_skybox.py"
SPLIT_SCRIPT = ROOT_DIR / "split_skybox.py"


def step(msg: str):
    print(f"\n{'='*50}")
    print(f"  {msg}")
    print(f"{'='*50}")


def main():
    # ── 1. 检查 input ──
    step("1/4  检查输入")
    if not INPUT_DIR.exists():
        print(f"错误: {INPUT_DIR} 不存在"); return 1
    pngs = sorted(INPUT_DIR.glob("*.png"))
    if len(pngs) == 0:
        print(f"错误: {INPUT_DIR} 中没有 PNG 文件"); return 1
    if len(pngs) > 1:
        print(f"错误: {INPUT_DIR} 中有 {len(pngs)} 张图，只能放 1 张")
        print(f"文件列表:")
        for p in pngs:
            print(f"  {p.name}")
        return 1
    input_file = pngs[0]
    print(f"  输入: {input_file.name}")

    # ── 2. 清空输出目录 ──
    step("2/4  清空输出目录")
    for d in [OUTPUT_DIR, SKYBOX_DIR]:
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
        print(f"  {d.name}/ 已清空")

    # ── 3. 烘焙 ──
    step("3/4  Blender 烘焙")
    if not BLENDER_EXE.exists():
        print(f"错误: 找不到 {BLENDER_EXE}"); return 1

    env = {"BLENDER_USER_CONFIG": str(ROOT_DIR / ".blender_config_tmp"),
           "BLENDER_USER_SCRIPTS": str(ROOT_DIR / ".blender_config_tmp")}
    # 合并当前环境变量
    full_env = {**env, **{k: v for k, v in __import__('os').environ.items()
                          if k not in env}}

    cmd = [
        str(BLENDER_EXE), str(BLEND_FILE), "--background",
        "--python", str(BAKE_SCRIPT), "--",
        str(input_file.resolve()),
        str((OUTPUT_DIR / input_file.stem).with_suffix(".png").resolve()),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            timeout=600, env=full_env)
    for line in (result.stdout or "").split("\n"):
        if line.strip():
            print(f"  {line.strip()}")
    if result.returncode != 0:
        print(f"烘焙失败 (返回码: {result.returncode})"); return 1
    print(f"  烘焙完成: {OUTPUT_DIR}/{input_file.stem}.png")

    # ── 4. 切图 ──
    step("4/4  裁剪天空盒面")
    if not SPLIT_SCRIPT.exists():
        print(f"错误: 找不到 {SPLIT_SCRIPT}"); return 1

    # 直接用 Python 调用 split_skybox 的切片逻辑
    sys.path.insert(0, str(ROOT_DIR))
    from split_skybox import process_one
    process_one(OUTPUT_DIR / f"{input_file.stem}.png")
    print(f"  切图完成: {SKYBOX_DIR}/")

    print(f"\n{'='*50}")
    print(f"  全部完成！打开 preview_box.blend 预览效果")
    print(f"  input : {input_file.name}")
    print(f"  output: {OUTPUT_DIR / (input_file.stem + '.png')}")
    print(f"  skybox: {SKYBOX_DIR}/{{right,left,top,bottom,front,back}}.png")
    print(f"{'='*50}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
