import os

from django.apps import AppConfig
from django.core.management import call_command
from django.db.models.signals import post_migrate


def preparer_site_public(sender, **kwargs):
    """Sur Render, prépare le compte de démonstration après chaque migration.

    Render définit la variable RENDER. En local, rien n'est modifié.
    """
    if os.environ.get("RENDER"):
        call_command("preparer_demo")


class AuthentificationConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'authentification'

    def ready(self):
        post_migrate.connect(preparer_site_public, sender=self)
