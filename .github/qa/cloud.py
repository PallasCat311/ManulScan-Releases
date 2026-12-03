"""Check a signed upgrade and render a known on-disk color cloud and its surface.
The fixture is installed only on a disposable Google APIs userdebug emulator.
"""
import os
import io
import math
import re
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from PIL import Image

from upgrade import ADB, PACKAGE, AnonymousLimit, adb, element, launch, screen

previous, current, expected = sys.argv[1:]
print(adb("install", "-g", previous), flush=True)
adb("shell", "wm", "size", "600x1338")
adb("shell", "wm", "density", "230")
adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
adb("shell", "wm", "dismiss-keyguard")
adb("shell", "appops", "set", PACKAGE, "REQUEST_INSTALL_PACKAGES", "allow")
launch()
element("Создать проект", tap=True)
element("android.widget.EditText", tap=True)
adb("shell", "input", "text", "DepthQA")
element("Создать", tap=True)
element("Открыть камеру")
def reopen():
    adb("shell", "am", "force-stop", PACKAGE)
    for attempt in range(3):
        launch()
        try:
            element("DepthQA", tap=True, timeout=12)
            return
        except RuntimeError:
            if attempt == 2:
                raise
            time.sleep(1)

# Seed a known asymmetric colored surface, equivalent to a completed depth sweep.
points = [(x/100, y/100, .02*math.sin(x/6), 220, 32, 192)
          for x in range(-20,21) for y in range(-10,11) if x < 3 or y < 0]
header = ["ply", "format binary_little_endian 1.0", "comment units meters", "comment frames 7",
          "comment voxel_m 0.004", f"element vertex {len(points)}", "property float x",
          "property float y", "property float z", "property uchar red", "property uchar green",
          "property uchar blue", "end_header"]
with tempfile.TemporaryDirectory() as temp:
    file = Path(temp, "45bc49fc-7d39-461b-ab09-00461c6d00c2.ply")
    file.write_bytes(("\n".join(header)+"\n").encode() + b"".join(struct.pack("<fffBBB", *p) for p in points))
    adb("root")
    adb("wait-for-device")
    root = "/data/user/0/" + PACKAGE + "/files/projects"
    project, = adb("shell", "ls", "-1", root).strip().splitlines()
    assert re.fullmatch(r"[a-f0-9-]{36}", project)
    base = f"{root}/{project}"
    uid = adb("shell", "stat", "-c", "%u", base).strip()
    assert uid.isdigit()
    adb("shell", "mkdir", "-p", base+"/clouds")
    adb("push", str(file), base+"/clouds/"+file.name)
    adb("shell", "chown", "-R", uid+":"+uid, base+"/clouds")
    adb("shell", "restorecon", "-RF", base+"/clouds")
    adb("unroot")
    adb("wait-for-device")

reopen()
if tuple(map(int, expected.split("."))) >= (0, 5, 0):
    element("Облако точек")
adb("shell", "input", "keyevent", "KEYCODE_BACK")
if os.getenv("CANDIDATE") == "true":
    print(adb("install", "-r", current), flush=True)
    method = "candidate adb"
else:
    element("Обновления", tap=True)
    element("Проверить обновления", tap=True, scroll=True)
    try:
        element("Скачать обновление", tap=True, scroll=True)
        element("Установить обновление", tap=True, scroll=True, timeout=220)
        element(("Update", "Install", "Обновить", "Установить"), tap=True)
        element(("Done", "Готово", "Open", "Открыть"), tap=True)
        method = "in-app"
    except AnonymousLimit:
        print("GitHub rate limit on emulator; verifying signed replacement separately", flush=True)
        print(adb("install", "-r", current), flush=True)
        method = "adb"
info = adb("shell", "dumpsys", "package", PACKAGE)
assert re.search(r"versionName=" + re.escape(expected) + r"\s", info)
print("Installed", expected, "via", method, flush=True)


reopen()
element("Снимки · 0")
element("Съёмка с AR", tap=True)
element("Собирать облако точек")
element("25 см", tap=True)
element("50 см")
element("1 м")
adb("shell", "am", "force-stop", PACKAGE)
print("Legacy project and capture options verified", flush=True)


reopen()
element("Облако точек", tap=True)
element(f"Точек · {len(points)}     Кадров глубины · 7")
element("Поделиться PLY")
def colored_pixels():
    raw = subprocess.check_output(ADB + ["exec-out", "screencap", "-p"], timeout=25)
    screen = Image.open(io.BytesIO(raw)).convert("RGB")
    pixels = screen.crop((0, screen.height//5, screen.width, screen.height*3//4)).getdata()
    return {i for i, (r,g,b) in enumerate(pixels) if r > 165 and g < 95 and b > 140}

first = colored_pixels()
assert len(first) > 100, f"Colored cloud points missing from screen: {len(first)} pixels"
adb("shell", "input", "swipe", "180", "600", "380", "550", "400")
time.sleep(.8)
rotated = colored_pixels()
assert len(rotated) > 100 and len(first ^ rotated) > 80, "Cloud did not rotate"
element("Сбросить вид", tap=True)
element("Поделиться PLY", tap=True)
print("Confirmed cloud gallery, colored GPU rendering, drag rotation, reset and PLY share action", flush=True)

if tuple(map(int, expected.split("."))) >= (0, 5, 0):
    # Wait for the sharing activity to finish opening before dismissing it.
    element("45bc49fc-7d39-461b-ab09-00461c6d00c2.ply")
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    element(f"Точек · {len(points)}     Кадров глубины · 7")
    if tuple(map(int, expected.split("."))) >= (0, 8, 0):
        element("Сбросить вид", tap=True)
        element("Измерения", tap=True)
        element("Размер X · 400 мм")
        time.sleep(1)
        raw = subprocess.check_output(ADB + ["exec-out", "screencap", "-p"], timeout=25)
        image = Image.open(io.BytesIO(raw)).convert("RGB")
        pixels = [(i % image.width, i // image.width) for i,(r,g,b) in enumerate(image.getdata())
                  if r > 165 and g < 95 and b > 140]
        assert len(pixels) > 100
        # Opposite X extremes are separated even when the panel size changes.
        for x,y in (min(pixels),max(pixels)):
            adb("shell","input","tap",str(x),str(y))
            time.sleep(.8)
        element("Задать масштаб",tap=True,scroll=True)
        element("android.widget.EditText",tap=True)
        adb("shell","input","text","250")
        element("Применить масштаб",tap=True)
        element("AB · 250 мм")
        element("Сохранить CSV",tap=True,scroll=True)
        element(("Save","Сохранить"))
        directories = ("Downloads", "Загрузки")
        if not any(node.get("text") in directories for node in screen().iter("node")):
            element(("Show roots", "Open navigation drawer", "Показать корневые папки"),tap=True)
            element(directories,tap=True)
        element(("Save","Сохранить"),tap=True)
        element("AB · 250 мм")
        csv = subprocess.check_output(ADB + ["exec-out","cat","/sdcard/Download/PallasScan-45bc49fc.csv"],timeout=30).decode("utf-8-sig")
        rows = {k: (v,u) for k,v,u in (line.split(",") for line in csv.splitlines()[1:])}
        assert abs(float(rows["AB"][0])-250)<.001 and rows["AB"][1]=="мм"
        assert float(rows["Размер X"][0])<300 and "A.X" in rows
        element("Готово",tap=True)
        reopen()
        element("Облако точек",tap=True)
        element("Редактор",tap=True)
        element("Отменить",tap=True)
        element("Готово",tap=True)
        element("Измерения",tap=True)
        element("Размер X · 400 мм")
        print("Verified 3D picking, calibration, CSV values and persistent undo",flush=True)
        element("Готово",tap=True)
    element("Построить сетку", tap=True)
    element("Сохранить STL")
    filled = colored_pixels()
    assert len(filled) > len(first) * 1.8, (len(filled), len(first))
    adb("shell", "input", "swipe", "180", "600", "380", "550", "400")
    time.sleep(.8)
    assert len(filled ^ colored_pixels()) > 300, "Surface did not rotate"
    element("Сбросить вид", tap=True)

    editor = tuple(map(int,expected.split("."))) >= (0,7,0)
    if editor:
        def triangles():
            counts = [int(node.get("text").split("·")[1]) for node in screen().iter("node")
                      if node.get("text","").startswith("Треугольников · ")]
            assert len(counts)==1, counts
            return counts[0]
        original_faces = triangles()
        element("Редактор",tap=True)
        element("Повернуть 90°",tap=True)
        element("Отмена",tap=True)
        element("Упростить",tap=True,scroll=True)
        element("Применить")
        print("Preview", [n.get("text") for n in screen().iter("node") if n.get("text")],flush=True)
        element("Применить",tap=True)
        element("Сохранено в проекте")
        print("Saved", [n.get("text") for n in screen().iter("node") if n.get("text")],flush=True)
        element("Готово",tap=True)
        element("Сохранить STL")
        reduced = triangles()
        assert 0 < reduced < original_faces, (original_faces,reduced)
        print("Preview cancelled and simplification saved",original_faces,reduced,flush=True)

    def save(extension):
        element("Сохранить " + extension.upper(), tap=True)
        element(("Save", "Сохранить"))
        directories = ("Downloads", "Загрузки")
        if not any(node.get("text") in directories for node in screen().iter("node")):
            element(("Show roots", "Open navigation drawer", "Показать корневые папки"), tap=True)
            element(directories, tap=True)
        element(("Save", "Сохранить"), tap=True)
        element("Сохранить STL")
        path = "/sdcard/Download/PallasScan-45bc49fc." + extension
        return subprocess.check_output(ADB + ["exec-out", "cat", path], timeout=30)

    stl = save("stl")
    ply = save("ply")
    header, body = ply.split(b"end_header\n", 1)
    nv = int(re.search(rb"element vertex (\d+)", header)[1])
    nf = int(re.search(rb"element face (\d+)", header)[1])
    assert nf > 200 and nv > 100 and len(body) == 15*nv+13*nf
    assert len(stl) == 84+50*nf and struct.unpack_from("<I", stl, 80)[0] == nf
    vertices = list(struct.iter_unpack("<fffBBB", body[:nv*15]))
    assert all(v[3:] == (220,32,192) for v in vertices)
    for i, (n, a, b, c) in enumerate(struct.iter_unpack("<Biii", body[nv*15:])):
        assert n == 3 and all(0 <= j < nv for j in (a,b,c))
        values = struct.unpack_from("<12fH", stl, 84+50*i)
        assert abs(sum(k*k for k in values[:3])-1) < .001
        for j, k in enumerate((a,b,c)):
            for axis in range(3):
                assert abs(vertices[k][axis]*1000-values[3+3*j+axis]) < .001
    reopen()
    element("Облако точек", tap=True)
    element("Построить сетку", tap=True)
    element(f"Треугольников · {nf}")
    if editor:
        assert nf == reduced
        element("Редактор",tap=True)
        element("Отменить",tap=True)
        element(f"Треугольников · {original_faces}")
        element("Повторить",tap=True)
        element(f"Треугольников · {reduced}")
        element("Готово",tap=True)
        print("Confirmed edited exports and undo/redo after restarting Android app",flush=True)
    element("К точкам", tap=True)
    element(f"Точек · {len(points)}     Кадров глубины · 7")
    print(f"Verified persistent surface, GPU rendering, rotation, document picker and two exported files: {nv} vertices, {nf} triangles", flush=True)

    if editor:
        element("Редактор",tap=True)
        element("Повернуть 90°",tap=True)
        element("Применить",tap=True)
        element("Сохранено в проекте")
        print("Saved", [n.get("text") for n in screen().iter("node") if n.get("text")],flush=True)
        element("Вернуть исходник",tap=True,scroll=True)
        element("Отменить")
        element("Готово",tap=True)
        element(f"Точек · {len(points)}     Кадров глубины · 7")
        print("Verified cloud rotation and restoring original",flush=True)
