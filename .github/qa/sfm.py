"""Check the signed 0.5 upgrade, appearance, real TLS upload, COLMAP and offline PLY on Android."""
import hashlib
import io
import json
import re
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from PIL import Image
from upgrade import ADB, PACKAGE, AnonymousLimit, adb, element, launch, screen

old, current, expected = sys.argv[1:]
adb("install","-g",old)
adb("shell","wm","size","600x1338")
adb("shell","wm","density","230")
adb("shell","input","keyevent","KEYCODE_WAKEUP")
adb("shell","wm","dismiss-keyguard")
adb("shell","appops","set",PACKAGE,"REQUEST_INSTALL_PACKAGES","allow")
launch()
element("Создать проект",tap=True)
element("android.widget.EditText",tap=True)
adb("shell","input","text","CastleQA")
element("Создать",tap=True)
element("Открыть камеру")
adb("shell","am","force-stop",PACKAGE)
adb("root"); adb("wait-for-device")
root = "/data/user/0/"+PACKAGE+"/files/projects"
uid_folder, = adb("shell","ls","-1",root).split()
assert re.fullmatch(r"[a-f0-9-]{36}",uid_folder)
photos = root+"/"+uid_folder+"/photos"
owner = adb("shell","stat","-c","%u",photos).strip()
assert owner.isdigit()
with tempfile.TemporaryDirectory() as temp:
    for source in sorted(Path("castle/images").glob("*.JPG")):
        fn = Path(temp,source.stem+".jpg")
        with Image.open(source) as im:
            im.thumbnail((1000,1000))
            im.save(fn,quality=91)
        adb("push",str(fn),photos+"/"+fn.name)
adb("shell","chown","-R",owner+":"+owner,photos)
adb("shell","restorecon","-RF",photos)
adb("unroot"); adb("wait-for-device")
launch()
element("CastleQA",tap=True)
element("Снимки · 11")
adb("shell","input","keyevent","KEYCODE_BACK")
element("Обновления",tap=True)
element("Проверить обновления",tap=True,scroll=True)
try:
    element("Скачать обновление",tap=True,scroll=True)
    element("Установить обновление",tap=True,scroll=True,timeout=220)
    element(("Update","Install","Обновить","Установить"),tap=True)
    element(("Done","Готово","Open","Открыть"),tap=True)
    method="in-app"
except AnonymousLimit:
    adb("install","-r",current)
    method="adb after anonymous GitHub rate limit"
assert re.search(r"versionName="+re.escape(expected)+r"\s",adb("shell","dumpsys","package",PACKAGE))
print("Installed",expected,"via",method,flush=True)

def home():
    adb("shell","am","force-stop",PACKAGE)
    for attempt in range(3):
        launch()
        try:
            element("CastleQA", timeout=12)
            return
        except RuntimeError:
            crashes = adb("logcat", "-d", "-b", "crash")
            if "Process: "+PACKAGE in crashes or attempt == 2:
                raise
            time.sleep(2)

def color(rgb):
    for _ in range(12):
        raw = subprocess.check_output(ADB+["exec-out","screencap","-p"])
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        hist = dict((c,n) for n,c in im.getcolors(im.width*im.height))
        if hist.get(rgb,0)>im.width*im.height*.2:
            return
        time.sleep(.5)
    raise AssertionError(f"Missing theme background {rgb}")

def theme(label):
    element("Оформление",tap=True)
    element(label,tap=True)
    element("Проекты")

dark = (26,36,32); light = (250,251,248)
home(); color(dark)
theme("Светлая"); color(light)
home(); color(light)
adb("shell","cmd","uimode","night","yes")
theme("Как в системе"); color(dark)
adb("shell","cmd","uimode","night","no")
element("Проекты"); color(light)
theme("Тёмная"); color(dark)
print("Verified exact PallasCAD colors, persistence and following Android night mode",flush=True)

state=Path("sfm-state").resolve()
launcher,=Path("server-bundle").glob("PallasScan-Server-*/start-server.sh")
server=subprocess.Popen([launcher.resolve(),"--data",state,"--bind","127.0.0.1","--advertise","10.0.2.2",
                         "--port","8765","--threads","2"],stdout=subprocess.PIPE,text=True)
try:
    server.stdout.readline()
    code=server.stdout.readline().strip()
    assert re.fullmatch(r"https://10[.]0[.]2[.]2:8765/#\w{64}[.]\w{32}",code)
    element("CastleQA",tap=True)
    element("Снимки · 11")
    element("Сервер SfM",tap=True)
    element("android.widget.EditText",tap=True)
    result=subprocess.run(ADB+["shell","input","text",code],capture_output=True)
    assert result.returncode==0
    if "mInputShown=true" in adb("shell","dumpsys","input_method"):
        adb("shell","input","keyevent","KEYCODE_BACK")
    element("Подключить",tap=True)
    element("Запустить расчёт",tap=True)
    deadline=time.monotonic()+210
    while time.monotonic()<deadline:
        paths=list(state.glob("jobs/*/status.json"))
        if paths:
            record=json.loads(paths[0].read_text())
            if record["state"]!="upload":
                assert len(record["received"])==11
                break
        time.sleep(1)
    else:
        raise AssertionError("Android did not finish uploading the 11 photos")
    home(); element("CastleQA",tap=True); element("Сервер SfM",tap=True)
    element("Открыть последнее облако",tap=True,scroll=True,timeout=360)
    record=json.loads(paths[0].read_text())
    assert record["state"]=="done" and record["registered"]>=6 and record["points"]>250,record["state"]
    count_label=f"Точек · {record['points']}     Камер · {record['registered']}"
    element(count_label)
    server.terminate();server.wait(timeout=20)
    home(); element("CastleQA",tap=True); element("Сервер SfM",tap=True)
    element("Открыть последнее облако",tap=True,scroll=True)
    element(count_label)
    element("Сохранить PLY",tap=True)
    element(("Save","Сохранить"))
    if not any(n.get("text") in ("Downloads","Загрузки") for n in screen().iter("node")):
        element(("Show roots","Open navigation drawer","Показать корневые папки"),tap=True)
        element(("Downloads","Загрузки"),tap=True)
    element(("Save","Сохранить"),tap=True)
    element(count_label)
    export="/sdcard/Download/PallasScan-"+record["id"][:8]+".ply"
    cloud=subprocess.check_output(ADB+["exec-out","cat",export])
    assert hashlib.sha256(cloud).hexdigest()==record["sha256"]
    head,body=cloud.split(b"end_header\n")
    assert b"comment units arbitrary" in head and len(body)==15*record["points"]
    assert len({p[3:] for p in struct.iter_unpack("<fffBBB",body)})>100
    print("Verified HTTPS pairing, 11 uploaded photos, background server calculation, reconnect, offline viewer and PLY checksum:",
          record["registered"],"cameras,",record["points"],"points",flush=True)
finally:
    if server.poll() is None:
        server.terminate()
        server.wait(timeout=20)
