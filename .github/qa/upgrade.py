"""Install the previous signed APK and update it entirely through its own UI."""
import os
import re
import subprocess
import struct
import tempfile
import zlib
import sys
import time
from pathlib import Path
import xml.etree.ElementTree as ET

ADB = ["adb", "-s", os.environ["ANDROID_SERIAL"]]
PACKAGE = "com.pallas.scan"


def adb(*args, timeout=60):
    return subprocess.check_output(ADB + list(args), timeout=timeout, text=True)


def screen():
    path = "/data/local/tmp/upgrade-window.xml"
    adb("shell", "uiautomator", "dump", path, timeout=22)
    return ET.fromstring(adb("exec-out", "cat", path))


class AnonymousLimit(Exception):
    pass


def element(labels, tap=False, scroll=False, timeout=70, file_row=False):
    if isinstance(labels, str):
        labels = (labels,)
    last = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            root = screen()
        except (ET.ParseError, subprocess.SubprocessError):
            continue
        last = []
        parents = {child: parent for parent in root.iter() for child in parent}
        for node in root.iter("node"):
            fields = [node.get(k, "") for k in ("text", "content-desc", "resource-id", "class")]
            last.extend(x for x in fields[:2] if x)
            matched = any(s.casefold() == label.casefold() for s in fields for label in labels)
            if file_row:
                matched = matched or any(field.casefold().startswith(label.casefold() + ",")
                                         for field in fields[:2] for label in labels)
            if not matched:
                continue
            if tap:
                target = node
                while not file_row and target is not None and target.get("clickable") != "true":
                    target = parents.get(target)
                if target is None or target.get("enabled") != "true":
                    continue
                x1, y1, x2, y2 = map(int, re.findall(r'\d+', node.get("bounds")))
                if x2 <= x1 or y2 <= y1:
                    continue
                adb("shell", "input", "tap", str((x1+x2)//2), str((y1+y2)//2))
            print("Verified", labels[0], flush=True)
            return True
        if labels == ("Скачать обновление",) and any("HTTP 403" in text for text in last):
            raise AnonymousLimit("The installed client received HTTP 403")
        if scroll:
            adb("shell", "input", "swipe", "320", "1050", "320", "430", "320")
        time.sleep(0.3)
    raise RuntimeError(f"Missing {labels}: visible labels {last}")


def launch():
    adb("shell", "am", "start", "-W", "-n", PACKAGE+"/.MainActivity")


def import_sample():
    # Build a small PNG locally so the picker test has a deterministic original.
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    pixels = b"".join(b"\x00" + bytes(range(64)) for _ in range(48))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 48, 8, 0, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))
    path = "/sdcard/Download/manul-qa.png"
    with tempfile.NamedTemporaryFile() as temp:
        temp.write(png)
        temp.flush()
        adb("push", temp.name, path)
    adb("shell", "am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE",
        "-d", "file://" + path)
    for expected in ("Добавлено: 1 · Дубликатов: 0 · Ошибок: 0", "Добавлено: 0 · Дубликатов: 1 · Ошибок: 0"):
        element("Импорт фото", tap=True)
        try:
            element(("manul-qa.png", "manul-qa"), tap=True, file_row=True, timeout=12)
        except RuntimeError:
            element(("Show roots", "Open navigation drawer", "Показать корневые папки"), tap=True)
            element(("Downloads", "Загрузки"), tap=True)
            element(("manul-qa.png", "manul-qa"), tap=True, file_row=True)
        element(expected)
        element("Снимки · 1")


def main():
    old_apk, expected = sys.argv[1:]
    print(adb("install", "-g", old_apk), flush=True)
    adb("shell", "wm", "size", "600x1338")
    adb("shell", "wm", "density", "230")
    adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
    adb("shell", "wm", "dismiss-keyguard")
    # Equivalent to allowing this application as an install source on the test phone.
    adb("shell", "appops", "set", PACKAGE, "REQUEST_INSTALL_PACKAGES", "allow")
    launch()
    element("Создать проект", tap=True)
    element("android.widget.EditText", tap=True)
    name = "Upgrade"+str(int(time.time()))
    adb("shell", "input", "text", name)
    element("Создать", tap=True)
    element("Открыть камеру")
    adb("shell", "input", "keyevent", "KEYCODE_BACK")
    element("Обновления", tap=True)
    element("Проверить обновления", tap=True, scroll=True)
    through_app = True
    try:
        element("Скачать обновление", tap=True, scroll=True)
        element("Установить обновление", tap=True, scroll=True, timeout=180)
        element(("Update", "Install", "Обновить", "Установить"), tap=True)
    except AnonymousLimit:
        through_app = False
        print("Anonymous GitHub request returned HTTP 403 in the emulator. "
              "Separately testing package replacement and project persistence with adb.", flush=True)
        apk, = Path("current").glob("*.apk")
        print(adb("install", "-r", str(apk)), flush=True)
    deadline = time.monotonic() + 70
    while time.monotonic() < deadline:
        info = adb("shell", "dumpsys", "package", PACKAGE)
        if re.search(r"versionName="+re.escape(expected)+r"\s", info):
            break
        time.sleep(1)
    else:
        raise RuntimeError("PackageManager did not report the expected installed version")
    print("Update method:", "in-app" if through_app else "adb", "; installed version:", expected, flush=True)
    if through_app:
        element(("Done", "Готово", "Open", "Открыть"), tap=True)
    adb("shell", "am", "force-stop", PACKAGE)
    launch()
    element(name, tap=True)
    element("Импорт фото")
    element("Снимки · 0")
    print("Legacy project reopened in the new version", flush=True)
    import_sample()
    element("Открыть камеру", tap=True)
    element("Автосъёмка", tap=True)
    element("Автосъёмка", tap=True)
    print("Import, repeat filtering and automatic capture controls verified", flush=True)
    if not through_app:
        raise RuntimeError("Storage and APK replacement passed; in-app check blocked by the test network HTTP 403")


if __name__ == "__main__":
    main()
