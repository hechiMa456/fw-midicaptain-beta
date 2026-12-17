import os
import glob
import subprocess
import shutil

# このスクリプトが存在するフォルダ（ASSHUKUフォルダ）の絶対パスを取得
script_dir = os.path.dirname(os.path.abspath(__file__))

# 1つ上の親フォルダ（beta_midicaptain）の絶対パスを取得
parent_dir = os.path.dirname(script_dir)

# 同じフォルダ内にある mpy-cross.exe のパスを設定
mpy_cross_bin = os.path.join(script_dir, "mpy-cross.exe")
if not os.path.exists(mpy_cross_bin):
    mpy_cross_bin = "mpy-cross"

# ソースフォルダ（ASSHUKU内）から出力先フォルダ（親ディレクトリ内）へのマッピング
folders_map = {
    os.path.join(script_dir, "core"): os.path.join(parent_dir, "core"),
    os.path.join(script_dir, "devices"): os.path.join(parent_dir, "devices")
}

for src_dir, dest_dir in folders_map.items():
    if not os.path.exists(src_dir):
        print(f"Skipping source directory: {src_dir} (not found)")
        continue

    # 出力先のフォルダが存在しない場合は作成
    os.makedirs(dest_dir, exist_ok=True)

    # フォルダ内のすべての .py ファイルを探索
    py_files = glob.glob(os.path.join(src_dir, "*.py"))
    for py_file in py_files:
        base_name = os.path.basename(py_file)
        
        if base_name == "__init__.py":
            # __init__.py はコンパイルせず、そのまま親フォルダへコピーする
            dest_init = os.path.join(dest_dir, base_name)
            shutil.copy2(py_file, dest_init)
            print(f"Copied: {py_file} -> {dest_init}")
            continue
            
        mpy_name = base_name.replace(".py", ".mpy")
        mpy_file = os.path.join(dest_dir, mpy_name)
        
        print(f"Compiling: {py_file} -> {mpy_file}")
        
        # コンパイル実行（元の.pyは削除せず、親フォルダのcore/devicesへ出力）
        result = subprocess.run([mpy_cross_bin, py_file, "-o", mpy_file])
        
        if result.returncode == 0:
            print(f"  Successfully compiled: {mpy_name}")
        else:
            print(f"  [ERROR] Failed to compile: {py_file}")
