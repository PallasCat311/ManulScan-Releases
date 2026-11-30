"""Upgrade a project, start an ARCore session and verify a status produced by live frames."""
import os
import sys
import random
import struct
import zlib
from pathlib import Path

from upgrade import adb, element, launch

previous, current = sys.argv[1:]
print(adb("install", "-g", previous), flush=True)
adb("shell", "wm", "size", "600x1338")
adb("shell", "wm", "density", "230")
adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
adb("shell", "wm", "dismiss-keyguard")
launch()
element("Создать проект", tap=True)
element("android.widget.EditText", tap=True)
adb("shell", "input", "text", "ARupgrade")
element("Создать", tap=True)
element("Открыть камеру")
print(adb("install", "-r", current), flush=True)
launch()
element("ARupgrade", tap=True)
element("Съёмка с AR", tap=True)
element("Начать обход", tap=True)
element(("Ищем ориентиры. Медленно перемещайте телефон в сторону.",
         "Наведите камеру на контрастные детали объекта и стола",
         "Наведите прицел на деталь объекта и немного сместитесь в сторону",
         "Центр найден. Закрепите его, чтобы начать обход.",
         "Добавьте света и плавно переместите телефон",
         "Двигайте телефон медленнее"), timeout=90)
print("ARCore delivered camera frames after package upgrade", flush=True)
adb("shell", "input", "keyevent", "KEYCODE_SLEEP")
adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
adb("shell", "wm", "dismiss-keyguard")
element("Закрепить центр")
macro_dir = Path(os.environ["ANDROID_HOME"]) / "emulator/resources/macros"
# Give the virtual room distinct landmarks in both the wall and tabletop views.
rng = random.Random(37)
tiles = [[rng.randrange(10, 245) for _ in range(64)] for _ in range(64)]
raw = b"".join(b"\0" + bytes(tiles[y // 8][x // 8] for x in range(512)) for y in range(512))
def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
poster = Path("ar-wall.png").resolve()
poster.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 512, 512, 8, 0, 0, 0, 0))
                   + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
for surface in ("wall", "table"):
    print(adb("emu", "virtualscene-image", surface, str(poster)), flush=True)
for name in ("Walk_to_image_room", "Track_vertical_plane", "Track_horizontal_plane"):
    trace = adb("emu", "automation", "play", str(macro_dir / name))
    print("Emulator motion:", name, trace.strip(), flush=True)
    try:
        element("Закрепить центр", tap=True, timeout=32)
        element("Сделать AR-снимок", tap=True, timeout=25)
        break
    except RuntimeError:
        if name == "Track_horizontal_plane":
            raise
element("Снято 1 из 36 секторов")
adb("shell", "input", "keyevent", "KEYCODE_BACK")
element("Карта ракурсов", tap=True)
element("Снято 1 из 36 секторов")
adb("shell", "input", "keyevent", "KEYCODE_BACK")
element("Открыть камеру", tap=True)
element("Сделать снимок", tap=True)
element("ARupgrade · 2 фото")
print("Standard camera acquired the device after leaving AR", flush=True)
