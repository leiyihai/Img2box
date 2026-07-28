"""
一键烘焙 → 切图 → 输出到 resource/

用法：
    pip install -r requirements.txt
    python run_all.py

流程：
    1. 检查环境（Blender + Python 依赖）
    2. 检查 input/ 中有且只有 1 张 PNG
    3. 调用 Blender 烘焙 → _internal/output/xxx.png
    4. 裁剪 4×3 网格 → _internal/skybox/{right,left,top,bottom,front,back}.png
    5. 复制结果到 resource/（烘焙图 + 6 个面）
    6. 打开 _internal/preview_box.blend 即可预览
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
INPUT_DIR = ROOT_DIR / "input"
RESOURCE_DIR = ROOT_DIR / "resource"
INTERNAL_DIR = ROOT_DIR / "_internal"
OUTPUT_DIR = INTERNAL_DIR / "output"
SKYBOX_DIR = INTERNAL_DIR / "skybox"
BLENDER_DIR = INTERNAL_DIR / "blender-5.1.2-windows-x64"
BLENDER_EXE = BLENDER_DIR / "blender.exe"
BLEND_FILE = INTERNAL_DIR / "hdri2box.blend"
BAKE_SCRIPT = INTERNAL_DIR / "bake_skybox.py"
SPLIT_SCRIPT = INTERNAL_DIR / "split_skybox.py"


def step(msg: str):
    print(f"\n{'='*50}")
    print(f"  {msg}")
    print(f"{'='*50}")


def check_env() -> bool:
    """检查运行环境，返回是否通过"""
    ok = True

    # 检查 Blender
    if not BLENDER_EXE.exists():
        print("!! 缺少 Blender 便携包")
        print(f"   期待路径: {BLENDER_DIR}")
        print(f"   请从 https://www.blender.org/download/ 下载")
        print(f"   Blender 5.1.2 或更新版本")
        print(f"   下载后解压到: {BLENDER_DIR}")
        print()
        ok = False
    else:
        print(f"  [OK] Blender: {BLENDER_DIR.name}/")

    # 检查 Python 依赖
    deps = {
        "imageio": "pip install imageio",
        "PIL": "pip install Pillow",
        "numpy": "pip install numpy",
    }
    for mod_name, install_cmd in deps.items():
        try:
            __import__(mod_name)
            print(f"  [OK] {mod_name}")
        except ImportError:
            print(f"  [!!] {mod_name} 未安装，请运行: {install_cmd}")
            ok = False

    return ok


def main():
    # ── 0. 环境检查 ──
    step("0/5  检查运行环境")
    if not check_env():
        print(f"\n环境不满足，请先安装依赖")
        print(f"  pip install -r requirements.txt")
        return 1

    # ── 1. 检查 input ──
    step("1/5  检查输入")
    if not INPUT_DIR.exists():
        print(f"错误: {INPUT_DIR} 不存在"); return 1
    pngs = sorted(INPUT_DIR.glob("*.png"))
    if len(pngs) == 0:
        print(f"错误: {INPUT_DIR} 中没有 PNG 文件"); return 1
    if len(pngs) > 1:
        print(f"错误: {INPUT_DIR} 中有 {len(pngs)} 张图，只能放 1 张")
        for p in pngs:
            print(f"  {p.name}")
        return 1
    input_file = pngs[0]
    print(f"  输入: {input_file.name}")

    # ── 2. 清空中间目录 ──
    step("2/5  清空中间目录")
    for d in [OUTPUT_DIR, SKYBOX_DIR]:
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
        print(f"  {d.relative_to(ROOT_DIR)}/ 已清空")

    # ── 3. 烘焙 ──
    step("3/5  Blender 烘焙")
    if not BLENDER_EXE.exists():
        print(f"错误: 找不到 {BLENDER_EXE}"); return 1

    env = {"BLENDER_USER_CONFIG": str(INTERNAL_DIR / ".blender_config_tmp"),
           "BLENDER_USER_SCRIPTS": str(INTERNAL_DIR / ".blender_config_tmp")}
    full_env = {**{k: v for k, v in __import__('os').environ.items()
                   if k not in env}, **env}

    output_png = OUTPUT_DIR / f"{input_file.stem}.png"
    cmd = [
        str(BLENDER_EXE), str(BLEND_FILE), "--background",
        "--python", str(BAKE_SCRIPT), "--",
        str(input_file.resolve()), str(output_png.resolve()),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True,
                            encoding="utf-8", errors="replace",
                            timeout=600, env=full_env)
    for line in (result.stdout or "").split("\n"):
        if line.strip():
            print(f"  {line.strip()}")
    if result.returncode != 0:
        print(f"烘焙失败 (返回码: {result.returncode})"); return 1
    print(f"  烘焙完成: {output_png}")

    # ── 4. 切图 ──
    step("4/5  裁剪天空盒面")
    sys.path.insert(0, str(INTERNAL_DIR))
    from split_skybox import process_one
    process_one(output_png)
    print(f"  切图完成: {SKYBOX_DIR}/")

    # ── 5. 复制到 resource ──
    step("5/5  复制到 resource")

    def clear_dir(d: Path):
        """清空目录内容（绕过文件锁问题）"""
        if d.exists():
            for f in d.iterdir():
                try:
                    if f.is_file():
                        f.unlink()
                    else:
                        shutil.rmtree(f)
                except OSError:
                    pass
        else:
            d.mkdir(parents=True, exist_ok=True)

    clear_dir(RESOURCE_DIR)

    # 复制烘焙图
    if output_png.exists():
        dst = RESOURCE_DIR / output_png.name
        shutil.copy2(output_png, dst)
        print(f"  {output_png.name} → resource/")

    # 复制 6 个面
    face_names = ["right", "left", "top", "bottom", "front", "back"]
    for name in face_names:
        src = SKYBOX_DIR / f"{name}.png"
        if src.exists():
            dst = RESOURCE_DIR / f"{name}.png"
            shutil.copy2(src, dst)
            kb = dst.stat().st_size / 1024
            print(f"  {name}.png → resource/  ({kb:.0f} KB)")

    # ── 6. 额外复制 resource_bedwars（front/back 互换）──
    BEDWARS_DIR = ROOT_DIR / "resource_bedwars"
    clear_dir(BEDWARS_DIR)

    bedwars_map = {
        "top": "top",
        "left": "left",
        "front": "back",    # 格06 → back
        "right": "right",
        "back": "front",    # 格08 → front
        "bottom": "bottom",
    }
    for src_name, dst_name in bedwars_map.items():
        src = SKYBOX_DIR / f"{src_name}.png"
        if src.exists():
            dst = BEDWARS_DIR / f"{dst_name}.png"
            shutil.copy2(src, dst)
            kb = dst.stat().st_size / 1024
            print(f"  {src_name}.png → resource_bedwars/{dst_name}.png  ({kb:.0f} KB)")

    print(f"\n{'='*50}")
    print(f"  全部完成！")
    print(f"  input : {input_file.name}")
    print(f"  resource      : 烘焙图 + 6 个天空盒面（标准版）")
    print(f"  resource_bedwars: 6 个天空盒面（front/back 互换版）")
    print(f"  预览  : 打开 _internal/preview_box.blend")
    print(f"{'='*50}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
