from time import sleep
from django.core.management import BaseCommand
from django.db import close_old_connections
from .replay_worker import claim, finish, heartbeat, recover


class Command(BaseCommand):
    help = "单进程轮询回放队列"

    def handle(self, **options):
        try:
            while True:
                close_old_connections()
                recover()
                task = claim()
                if task and heartbeat(task.pk,task.lease_token):
                    finish(task.pk,task.lease_token)
                sleep(1)
        except KeyboardInterrupt:
            return

