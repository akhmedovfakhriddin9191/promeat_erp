import os
import shutil
import zipfile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD_DIR = os.path.join(BASE_DIR, "windows", "build_dir")
DIST_DIR = os.path.join(BASE_DIR, "windows", "dist")

if os.path.exists(BUILD_DIR):
    shutil.rmtree(BUILD_DIR)
os.makedirs(BUILD_DIR, exist_ok=True)

print("1. Python Embeddable runtime tayyorlanmoqda...")
runtime_dir = os.path.join(BUILD_DIR, "runtime")
os.makedirs(runtime_dir, exist_ok=True)

# Unzip python embed
with zipfile.ZipFile("/tmp/python-3.11.8-embed-amd64.zip", "r") as z:
    z.extractall(runtime_dir)

# Site packages
site_packages = os.path.join(runtime_dir, "Lib", "site-packages")
os.makedirs(site_packages, exist_ok=True)

# Unzip tornado wheel
with zipfile.ZipFile("/tmp/wheels/tornado-6.5.8-cp39-abi3-win_amd64.whl", "r") as z:
    z.extractall(site_packages)

# Modify ._pth file to enable site-packages
pth_file = os.path.join(runtime_dir, "python311._pth")
if os.path.exists(pth_file):
    with open(pth_file, "r") as f:
        pth_content = f.read()
    if "Lib/site-packages" not in pth_content:
        with open(pth_file, "a") as f:
            f.write("\nLib/site-packages\n.\n")

print("2. Ilova kodlari va ma'lumotlar bazasi ko'chirilmoqda...")
app_dir = os.path.join(BUILD_DIR, "app")
os.makedirs(app_dir, exist_ok=True)

shutil.copytree(os.path.join(BASE_DIR, "backend"), os.path.join(app_dir, "backend"), ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
shutil.copytree(os.path.join(BASE_DIR, "frontend"), os.path.join(app_dir, "frontend"))
shutil.copytree(os.path.join(BASE_DIR, "data"), os.path.join(app_dir, "data"))

os.makedirs(os.path.join(app_dir, "imports"), exist_ok=True)
os.makedirs(os.path.join(app_dir, "exports"), exist_ok=True)
shutil.copy(os.path.join(BASE_DIR, "requirements.txt"), os.path.join(app_dir, "requirements.txt"))

print("3. Binar fayllar va konfiguratsiyalar ko'chirilmoqda...")
shutil.copy(os.path.join(DIST_DIR, "PromeatERP.exe"), os.path.join(BUILD_DIR, "PromeatERP.exe"))
shutil.copy(os.path.join(DIST_DIR, "PromeatERP_Stop.exe"), os.path.join(BUILD_DIR, "PromeatERP_Stop.exe"))
shutil.copy(os.path.join(DIST_DIR, "Uninstall.exe"), os.path.join(BUILD_DIR, "Uninstall.exe"))

res_dir = os.path.join(BUILD_DIR, "resources")
os.makedirs(res_dir, exist_ok=True)
shutil.copy(os.path.join(BASE_DIR, "windows", "resources", "promeat.ico"), os.path.join(res_dir, "promeat.ico"))

# config.ini
config_content = """[Server]
URL=http://localhost:8080
AutoStartLocalServer=1
AppMode=1
Port=8080
"""
with open(os.path.join(BUILD_DIR, "config.ini"), "w") as f:
    f.write(config_content)

# run_debug.bat
with open(os.path.join(BUILD_DIR, "run_debug.bat"), "w", encoding="cp1251") as f:
    f.write("""@echo off
title PROMEAT ERP - Konsol
echo PROMEAT ERP tizimi ishga tushirilmoqda...
cd /d "%~dp0app"
"..\\runtime\\python.exe" backend\\server.py --port 8080
pause
""")

# stop_promeat.bat
with open(os.path.join(BUILD_DIR, "stop_promeat.bat"), "w", encoding="cp1251") as f:
    f.write("""@echo off
echo PROMEAT ERP tizimi to'xtatilmoqda...
cd /d "%~dp0"
PromeatERP_Stop.exe
""")

print("4. Yakuniy package.zip va Portable ZIP yaratilmoqda...")
package_zip = os.path.join(DIST_DIR, "package.zip")
portable_zip = os.path.join(DIST_DIR, "PromeatERP_v2.0_Windows_Portable.zip")

for zip_target, base_folder_name in [(package_zip, ""), (portable_zip, "PromeatERP")]:
    if os.path.exists(zip_target):
        os.remove(zip_target)
    with zipfile.ZipFile(zip_target, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(BUILD_DIR):
            for file in files:
                abs_path = os.path.join(root, file)
                rel_path = os.path.relpath(abs_path, BUILD_DIR)
                arc_name = os.path.join(base_folder_name, rel_path) if base_folder_name else rel_path
                z.write(abs_path, arc_name)

print("Muvaffaqiyatli yakunlandi!")
print("package.zip hajmi:", os.path.getsize(package_zip) // 1024, "KB")
print("PromeatERP_v2.0_Windows_Portable.zip hajmi:", os.path.getsize(portable_zip) // 1024, "KB")
