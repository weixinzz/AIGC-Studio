from django.core.management import BaseCommand
from studio.offline.service import register


class Command(BaseCommand):
    help="仅登记本机已核验快照，不读取旧数据库"

    def add_arguments(self,parser):
        parser.add_argument("digest")

    def handle(self,digest,**kwargs):
        self.stdout.write(str(register(digest).id))

