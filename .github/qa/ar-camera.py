"""Upgrade a project, start an ARCore session and verify a status produced by live frames."""
import os
import sys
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
for name in ("Track_vertical_plane", "Track_horizontal_plane"):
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
