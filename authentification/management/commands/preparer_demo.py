"""Prépare le site public : un compte de démonstration sans droits d'administration.

- Compte demo : recréé à chaque déploiement avec des données fictives.
- Compte root : mot de passe lu dans la variable d'environnement ADMIN_PASSWORD.
  Sans cette variable, la connexion avec root est désactivée.
"""
import os
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from authentification.models import (
    Client, CompteComptable, EcritureComptable, Entreprise, Facture, Transaction,
)

DEMO_LOGIN = "demo"
DEMO_MOT_DE_PASSE = "123"

# (jours avant aujourd'hui, libellé, compte débité, compte crédité, montant)
ECRITURES = [
    (60, "Apport en capital", "512", "101", 10000),
    (45, "Prestation de maintenance", "411", "706", 3600),
    (30, "Règlement client", "512", "411", 3600),
    (20, "Vente de matériel", "512", "701", 1200),
    (15, "Loyer du bureau", "613", "512", 800),
    (5, "Fournitures de bureau", "606", "512", 150),
]


class Command(BaseCommand):
    help = "Crée le compte de démonstration et protège le compte administrateur."

    @transaction.atomic
    def handle(self, *args, **options):
        call_command("loaddata", "authentification/fixtures/comptes.json", verbosity=0)
        self.proteger_admin()
        self.creer_demo()

    def proteger_admin(self):
        root = User.objects.filter(username="root").first()
        if not root:
            return
        mot_de_passe = os.environ.get("ADMIN_PASSWORD")
        if mot_de_passe:
            root.set_password(mot_de_passe)
            self.stdout.write("root : mot de passe lu dans ADMIN_PASSWORD.")
        else:
            root.set_unusable_password()
            self.stdout.write("root : connexion désactivée (ADMIN_PASSWORD absent).")
        root.save()

    def creer_demo(self):
        user, _ = User.objects.get_or_create(username=DEMO_LOGIN)
        user.is_superuser = False
        user.is_staff = False
        user.is_active = True
        user.set_password(DEMO_MOT_DE_PASSE)
        user.save()
        user.groups.clear()
        user.user_permissions.clear()

        Entreprise.objects.filter(gerant=user).delete()
        entreprise = Entreprise.objects.create(nom="Société Démo (données fictives)", gerant=user)
        aujourd_hui = timezone.localdate()

        clients = [
            Client.objects.create(
                entreprise=entreprise,
                numero_client=f"CLI-{i:04d}",
                nom_client=nom,
                email_client=f"client{i}@example.com",
            )
            for i, nom in enumerate(["Client Exemple A", "Client Exemple B", "Client Exemple C"], 1)
        ]
        for i, (client, montant, statut) in enumerate(
            [(clients[0], 3600, "PAYE"), (clients[1], 1200, "PAYE"), (clients[2], 2400, "ENVOYE"), (clients[0], 900, "ATTENTE")], 1
        ):
            Facture.objects.create(
                entreprise=entreprise,
                numero_facture=f"FAC-{aujourd_hui.year}-{i:04d}",
                client=client,
                date_echeance=aujourd_hui + timedelta(days=10 * i),
                montant_ttc=montant,
                statut=statut,
            )

        comptes = {c.numero: c for c in CompteComptable.objects.all()}
        for jours, libelle, debit, credit, montant in ECRITURES:
            if debit not in comptes or credit not in comptes:
                continue
            date = aujourd_hui - timedelta(days=jours)
            EcritureComptable.objects.create(
                entreprise=entreprise, date=date, libelle=libelle, compte=comptes[debit], debit=montant)
            EcritureComptable.objects.create(
                entreprise=entreprise, date=date, libelle=libelle, compte=comptes[credit], credit=montant)
            if "512" in (debit, credit):
                Transaction.objects.create(
                    entreprise=entreprise, date=date, libelle=libelle,
                    type="IN" if debit == "512" else "OUT", montant=montant)

        self.stdout.write("demo : compte prêt.")
