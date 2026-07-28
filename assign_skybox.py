"""
将拆分好的 6 张天空盒面贴图赋给 preview_box.blend 中 Cube 的 6 个面。

匹配逻辑：按 polygon 法线方向判断对应哪个面。
材质：Principled BSDF (Roughness=1, Metallic=0) + 贴图连自发光 (强度=1)

用法：
    python assign_skybox.py                      # 从 skybox/ 取最近一组贴图
    python assign_skybox.py skybox/xxx/           # 指定贴图目录
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
BLENDER_EXE = ROOT_DIR / "blender-5.1.2-windows-x64" / "blender.exe"
BLEND_FILE = ROOT_DIR / "preview_box.blend"
SKYBOX_DIR = ROOT_DIR / "skybox"

ASSIGN_SCRIPT = r'''
import bpy
import os
import sys
from mathutils import Vector

# 法线方向 → 面名
NORMAL_MAP = {
    ( 1,  0,  0): "right",
    (-1,  0,  0): "left",
    ( 0,  1,  0): "top",
    ( 0, -1,  0): "bottom",
    ( 0,  0,  1): "front",
    ( 0,  0, -1): "back",
}

def main():
    argv = sys.argv
    if "--" in argv:
        args = argv[argv.index("--") + 1:]
    else:
        return

    tex_dir = os.path.abspath(args[0])
    cube = bpy.data.objects["Cube"]
    mesh = cube.data

    # 清除旧材质
    mesh.materials.clear()

    # 按法线分组 polygon
    face_groups = {}  # face_name -> [polygon_indices]
    for poly in mesh.polygons:
        n = poly.normal
        key = (round(n.x), round(n.y), round(n.z))
        name = NORMAL_MAP.get(key)
        if name:
            face_groups.setdefault(name, []).append(poly.index)
        else:
            print(f"警告: polygon {poly.index} 法线 ({n.x:.2f},{n.y:.2f},{n.z:.2f}) 无法匹配")

    print(f"找到 {len(face_groups)} 个方向的面")
    for name, idxs in sorted(face_groups.items()):
        print(f"  {name}: {len(idxs)} 个 polygon")

    # 为每个方向创建材质并指定贴图
    for face_name in ["right", "left", "top", "bottom", "front", "back"]:
        tex_path = os.path.join(tex_dir, f"{face_name}.png")
        if not os.path.isfile(tex_path):
            print(f"  跳过 {face_name}: 找不到 {tex_path}")
            continue

        # 创建材质
        mat = bpy.data.materials.new(f"mat_{face_name}")
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        nodes.clear()

        # 加载贴图
        img = bpy.data.images.load(tex_path, check_existing=True)

        # Image Texture 节点
        tex_node = nodes.new(type='ShaderNodeTexImage')
        tex_node.image = img
        tex_node.interpolation = 'Linear'

        # Emission 节点 (强度=1)
        emit = nodes.new(type='ShaderNodeEmission')
        emit.inputs['Strength'].default_value = 1.0
        links.new(tex_node.outputs['Color'], emit.inputs['Color'])

        # Principled BSDF (Roughness=1, Metallic=0)
        bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
        bsdf.inputs['Roughness'].default_value = 1.0
        bsdf.inputs['Metallic'].default_value = 0.0

        # Mix Shader: Emission + BSDF
        mix = nodes.new(type='ShaderNodeMixShader')
        links.new(emit.outputs['Emission'], mix.inputs[1])  # 第一个着色器
        links.new(bsdf.outputs['BSDF'], mix.inputs[2])      # 第二个着色器

        out = nodes.new(type='ShaderNodeOutputMaterial')
        links.new(mix.outputs['Shader'], out.inputs['Surface'])

        # 赋材质到材质槽（每个方向一个材质槽）
        idx = ["right","left","top","bottom","front","back"].index(face_name)
        if idx < len(mesh.materials):
            mesh.materials[idx] = mat
        else:
            mesh.materials.append(mat)

        # 给对应 polygon 指定材质槽索引
        for pi in face_groups.get(face_name, []):
            mesh.polygons[pi].material_index = idx

        print(f"  {face_name}: {tex_path}")

    print(f"\n完成! 已将贴图分配给 Cube 的 6 个面")

main()
'''


def assign(skybox_dir: Path):
    skybox_abs = str(skybox_dir.resolve())
    print(f"贴图目录: {skybox_abs}")

    # 检查贴图是否存在
    for name in ["right","left","top","bottom","front","back"]:
        p = skybox_dir / f"{name}.png"
        if not p.exists():
            print(f"错误: 找不到 {p}")
            return False

    script_path = ROOT_DIR / "._assign_worker.py"
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(ASSIGN_SCRIPT)

    cmd = [
        str(BLENDER_EXE), str(BLEND_FILE),
        "--background", "--python", str(script_path),
        "--", skybox_abs,
    ]

    env = os.environ.copy()
    tc = ROOT_DIR / ".blender_config_tmp"
    tc.mkdir(exist_ok=True)
    env["BLENDER_USER_CONFIG"] = str(tc)
    env["BLENDER_USER_SCRIPTS"] = str(tc)

    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=60, env=env,
        )
        for line in (result.stdout or "").split("\n"):
            s = line.strip()
            if s:
                print(f"  {s}")

        if result.returncode != 0:
            for line in (result.stderr or "").split("\n"):
                s = line.strip()
                if s and ("Error" in s or "Traceback" in s):
                    print(f"  !! {s}")
            return False

        # 保存 .blend 文件
        bpy_save = '''
import bpy
bpy.ops.wm.save_mainfile()
'''
        sp2 = ROOT_DIR / "._save_blend.py"
        with open(sp2, "w", encoding="utf-8") as f:
            f.write(bpy_save)

        subprocess.run(
            [str(BLENDER_EXE), str(BLEND_FILE), "--background", "--python", str(sp2)],
            capture_output=True, env=env, timeout=30,
        )
        if sp2.exists(): sp2.unlink()
        print(f"  已保存: {BLEND_FILE.name}")
        return True

    except Exception as e:
        print(f"  !! 错误: {e}")
        return False
    finally:
        if script_path.exists(): script_path.unlink()


def main():
    if not BLENDER_EXE.exists():
        print(f"错误: 找不到 Blender: {BLENDER_EXE}")
        sys.exit(1)

    # 找最近的 skybox 目录
    if not SKYBOX_DIR.exists():
        print(f"错误: {SKYBOX_DIR} 不存在，请先运行 split_skybox.py")
        sys.exit(1)

    # 取最新生成的 skybox 子目录
    subs = sorted(SKYBOX_DIR.iterdir())
    if not subs:
        print(f"错误: {SKYBOX_DIR} 为空")
        sys.exit(1)

    latest = subs[-1]
    print(f"使用贴图: {latest}/")
    success = assign(latest)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
