"""Additional listener restricted to the Studio EasyTier subnet."""
from ipaddress import ip_address, ip_network

from django.conf import settings
from django.core.management import BaseCommand
from django.core.servers.basehttp import ThreadedWSGIServer, WSGIRequestHandler
from django.core.wsgi import get_wsgi_application

ADDRESS = "10.144.0.12"
NETWORK = ip_network("10.144.0.0/24")


class TunnelServer(ThreadedWSGIServer):
    def verify_request(self, request, client_address):
        return ip_address(client_address[0]) in NETWORK


def tunnel_server():
    server = TunnelServer((ADDRESS, 8390), WSGIRequestHandler)
    if ADDRESS not in settings.ALLOWED_HOSTS:
        settings.ALLOWED_HOSTS.append(ADDRESS)
    server.set_app(get_wsgi_application())
    return server


class Command(BaseCommand):
    help = "仅在 EasyTier 接口提供回放服务"

    def handle(self, **options):
        with tunnel_server() as server:
            server.serve_forever()
