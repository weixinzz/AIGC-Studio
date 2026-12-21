"""Local browser acceptance only. Run via frontend/browser_test.py."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
import django
from django.conf import settings
base = Path(sys.argv[1])
settings.DATABASES["default"]["NAME"] = base / "test.sqlite3"
settings.REPLAY_ROOT = base / "media"
if os.getenv("STUDIO_TEST_BUILD"):
    settings.WEB = Path(os.environ["STUDIO_TEST_BUILD"]).resolve()
django.setup()
from django.core.management import call_command
from django.contrib.auth import get_user_model
from django.core.wsgi import get_wsgi_application
from wsgiref.simple_server import make_server
from threading import Thread

with make_server("127.0.0.1",18390,get_wsgi_application()) as server:
    call_command("migrate",verbosity=0)
    call_command("import_replay")
    if os.getenv("STUDIO_TEST_SNAPSHOT"):
        call_command("register_snapshot",os.environ["STUDIO_TEST_SNAPSHOT"])
    get_user_model().objects.create_user("test",password=input())
    Thread(target=server.serve_forever,daemon=True).start()
    print("ready",flush=True)
    for line in sys.stdin:
        if line.strip()=="stop":
            break
        call_command("replay_worker",once=True)
        print("done",flush=True)
    server.shutdown()

