"""Local-only supervisor for the web service and one replay process."""
from threading import Thread
from .studio_tunnel import ADDRESS, tunnel_server
import getpass
import subprocess
import sys
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, CommandError, call_command


class Command(BaseCommand):
    help = "启动本机回放工作台和独立队列进程"

    def handle(self, **options):
        if not (settings.WEB / "index.html").is_file():
            raise CommandError("请先在 frontend 运行 npm run build")
        call_command("migrate",interactive=False,verbosity=0)
        call_command("import_replay")
        users = get_user_model().objects
        if not users.filter(is_active=True).exists():
            self.stdout.write("首次启动，请设置本机账号 studio 的登录密码。")
            password = getpass.getpass("密码（至少 8 位）: ")
            if len(password)<8 or password!=getpass.getpass("确认密码: "):
                raise CommandError("密码太短或两次输入不同。")
            users.create_user(username="studio", password=password)
            del password
        self.stdout.write("http://127.0.0.1:8390/  ·  Ctrl+C 停止回放")
        child = subprocess.Popen([sys.executable,str(settings.BASE / "backend/manage.py"),
                                  "replay_loop"])
        try:
            tunnel = None
            try:
                tunnel = tunnel_server()
            except OSError as exc:
                self.stderr.write(f"EasyTier 服务未启动 {exc}")
            if tunnel:
                Thread(target=tunnel.serve_forever, daemon=True).start()
                self.stdout.write(f"EasyTier http://{ADDRESS}:8390/")
            call_command("runserver","127.0.0.1:8390",use_reloader=False)
        finally:
            if tunnel:
                tunnel.shutdown()
                tunnel.server_close()
            if child.poll() is None:
                child.terminate()
            child.wait()

