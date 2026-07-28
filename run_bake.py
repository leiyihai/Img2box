"""
HDR(HDRI) PNG → 天空盒纹理烘焙工具

通过 Blender 便携包将输入目录中的 HDRI 图片烘焙到 Cube 的 "box" 贴图。

用法:
    python run_bake.py                         # 处理 input/ 中的所有图片
    python run_bake.py input/xxx.png            # 处理指定文件
    python run_bake.py input/xxx.png -o out.png # 指定输出路径
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

# ── 路径配置 ──
ROOT_DIR = Path(__file__).resolve().parent
BLENDER_DIR = ROOT_DIR / "blender-5.1.2-windows-x64"
BLENDER_EXE = BLENDER_DIR / "blender.exe"
BLEND_FILE = ROOT_DIR / "hdri2box.blend"
BAKE_SCRIPT = ROOT_DIR / "bake_skybox.py"
INPUT_DIR = ROOT_DIR / "input"
OUTPUT_DIR = ROOT_DIR / "output"


def bake_single(input_path: Path, output_path: Path) -> bool:
    """调用 Blender 烘焙一张图片"""
    input_abs = str(input_path.resolve())
    output_abs = str(output_path.resolve())

    print(f"━━━ 烘焙: {input_path.name} ━━━")
    print(f"  输入: {input_abs}")
    print(f"  输出: {output_abs}")

    # 创建输出目录
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 使用临时配置目录，避免用户配置文件冲突
    env = os.environ.copy()
    temp_config = ROOT_DIR / ".blender_config_tmp"
    temp_config.mkdir(parents=True, exist_ok=True)
    env["BLENDER_USER_CONFIG"] = str(temp_config)
    env["BLENDER_USER_SCRIPTS"] = str(temp_config)

    cmd = [
        str(BLENDER_EXE),
        str(BLEND_FILE),
        "--background",
        "--python", str(BAKE_SCRIPT),
        "--",
        input_abs,
        output_abs,
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace',
            timeout=600,  # 10 分钟超时
            env=env,
        )

        # 打印 Blender 输出
        for line in result.stdout.split("\n"):
            if line.strip():
                print(f"  [Blender] {line}")

        if result.stderr:
            # Blender 的 stderr 中很多是警告，只打印错误
            for line in result.stderr.split("\n"):
                if line.strip() and "Error" in line:
                    print(f"  [错误] {line}")

        if result.returncode != 0:
            print(f"  !! 烘焙失败 (返回码: {result.returncode})")
            return False

        # 验证输出文件
        if output_path.exists() and output_path.stat().st_size > 0:
            print(f"  OK 成功: {output_path.name} ({output_path.stat().st_size / 1024:.0f} KB)")

            # 后处理：RGBA → RGB 去 alpha，避免某些引擎的接缝问题
            try:
                from PIL import Image as PILImage
                img = PILImage.open(str(output_path))
                if img.mode == 'RGBA':
                    rgb = img.convert('RGB')
                    rgb.save(str(output_path))
                    print(f"  -> 已转 RGB (去 alpha)")
            except Exception:
                pass  # 转换失败不影响整体结果

            return True
        else:
            print(f"  !! 输出文件不存在或为空")
            return False

    except subprocess.TimeoutExpired:
        print(f"  !! 烘焙超时 (超过 600 秒)")
        return False
    except FileNotFoundError as e:
        print(f"  !! 找不到 Blender: {e}")
        print(f"  请确保 Blender 便携包位于: {BLENDER_DIR}")
        return False
    except Exception as e:
        print(f"  !! 错误: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="HDRI PNG → 天空盒纹理烘焙工具",
    )
    parser.add_argument("input", nargs="?",
                        help="输入 PNG 文件路径 (默认: 处理 input/ 目录所有 PNG)")
    parser.add_argument("-o", "--output",
                        help="输出 PNG 文件路径 (默认: output/<同名>.png)")

    args = parser.parse_args()

    # 检查环境
    if not BLENDER_EXE.exists():
        print(f"错误: 找不到 Blender 可执行文件")
        print(f"  期望路径: {BLENDER_EXE}")
        sys.exit(1)

    if not BLEND_FILE.exists():
        print(f"错误: 找不到 .blend 文件")
        print(f"  期望路径: {BLEND_FILE}")
        sys.exit(1)

    if not BAKE_SCRIPT.exists():
        print(f"错误: 找不到烘焙脚本")
        print(f"  期望路径: {BAKE_SCRIPT}")
        sys.exit(1)

    print(f"Blender: {BLENDER_EXE}")
    print(f"场景文件: {BLEND_FILE}")
    print()

    # 确定输入文件
    if args.input:
        input_path = Path(args.input).resolve()
        if not input_path.exists():
            print(f"错误: 输入文件不存在: {input_path}")
            sys.exit(1)

        if args.output:
            output_path = Path(args.output).resolve()
        else:
            output_path = (OUTPUT_DIR / input_path.stem).with_suffix(".png")
            output_path = output_path.resolve()

        success = bake_single(input_path, output_path)
        sys.exit(0 if success else 1)

    else:
        # 处理 input/ 目录中所有 PNG
        if not INPUT_DIR.exists():
            print(f"错误: input 目录不存在: {INPUT_DIR}")
            sys.exit(1)

        png_files = sorted(INPUT_DIR.glob("*.png"))
        if not png_files:
            print(f"input 目录中没有 PNG 文件: {INPUT_DIR}")
            sys.exit(1)

        print(f"找到 {len(png_files)} 个 PNG 文件")
        print()

        successes = 0
        failures = 0

        for png_file in png_files:
            output_path = (OUTPUT_DIR / png_file.stem).with_suffix(".png")
            if bake_single(png_file, output_path):
                successes += 1
            else:
                failures += 1
            print()

        print(f"================================")
        print(f"处理完成: {successes} 成功, {failures} 失败")
        sys.exit(0 if failures == 0 else 1)


if __name__ == "__main__":
    main()
