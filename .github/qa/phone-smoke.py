"""Drive the disposable Android emulator with adb and check visible UI."""
import os
import re
import subprocess
import sys
import time
from xml.etree import ElementTree as ET

adb = ["adb", "-s", os.environ["ANDROID_SERIAL"]]
pkg = "com.pallas.scan"
def run(*args, deadline=75):
    return subprocess.check_output(adb + list(args), timeout=deadline, text=True)
def hierarchy():
    path = "/data/local/tmp/pallasscan-ui.xml"
    run("shell", "uiautomator", "dump", path, deadline=35)
    result = run("exec-out", "cat", path)
    start = result.find("<?xml")
    end = result.rfind("</hierarchy>") + len("</hierarchy>")
    if start < 0: raise ValueError(result[:400])
    return ET.fromstring(result[start:end])
def visible(label, tap=False, partial=False):
    end = time.monotonic() + 120
    while time.monotonic() < end:
        try:
            root = hierarchy()
        except (ValueError, ET.ParseError, subprocess.SubprocessError):
            continue
        for node in root.iter("node"):
            fields = [node.get(k,"") for k in ("text","content-desc","class")]
            match = any(label in field if partial else label == field for field in fields)
            if match and (not tap or node.get("enabled") == "true"):
                if tap:
                    x1,y1,x2,y2 = map(int,re.findall(r'\d+',node.attrib["bounds"]))
                    run("shell","input","tap",str((x1+x2)//2),str((y1+y2)//2))
                print("Verified",label,flush=True)
                return
    print(run("shell", "dumpsys", "activity", "top")[-3000:], flush=True)
    print(run("exec-out", "cat", "/data/local/tmp/pallasscan-ui.xml")[:14000], flush=True)
    raise RuntimeError(f"Missing UI: {label}")
apk=sys.argv[1]
print(run("install","-r","-g",apk,deadline=180),flush=True)
run("shell","wm","size","600x1338")
run("shell","wm","density","230")
run("shell","input","keyevent","KEYCODE_WAKEUP")
run("shell","wm","dismiss-keyguard")
for setting in ("window_animation_scale","transition_animation_scale","animator_duration_scale"):
    run("shell","settings","put","global",setting,"0")
run("shell","am","start","-n",pkg+"/.MainActivity")
visible("Создать проект",True)
visible("android.widget.EditText",True)
name="TestPixel"+str(int(time.time()))
run("shell","input","text",name)
visible("Создать", True)
visible("Открыть камеру",True)
visible("Сделать снимок",True)
visible("1 фото",partial=True)
run("shell","am","force-stop",pkg)
run("shell","am","start","-n",pkg+"/.MainActivity")
visible(name,True,partial=True)
visible("Снимки · 1")
visible("Открыть снимок",True,True)
visible("Поделиться оригиналом")
run("shell","input","keyevent","KEYCODE_BACK")
run("shell","input","keyevent","KEYCODE_BACK")
visible("Обновления",True)
visible("Проверить обновления",True)
visible("Установлена актуальная версия")
print("Device flow passed",flush=True)
