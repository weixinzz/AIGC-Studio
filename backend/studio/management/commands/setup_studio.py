from getpass import getpass

from django.contrib.auth import get_user_model
from django.core.management import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "仅在本机尚无账号时设置首个普通账号"

    def handle(self, **options):
        users = get_user_model().objects
        if users.exists():
            self.stdout.write("账号已存在，未修改。")
            return
        self.stdout.write("AIGC Studio  |  账号 studio  |  输入时不显示密码")
        while True:
            password = getpass("设置密码（至少 8 位）: ")
            if len(password) >= 8 and password == getpass("再输入一次确认: "):
                break
            self.stdout.write("密码过短或两次输入不同，请重试。")
        with transaction.atomic():
            if users.exists():
                return
            users.create_user("studio", password=password)
        self.stdout.write("设置完成，请用 studio 登录 http://127.0.0.1:8390/")
