"""Veille IA des appels d'offres publics (BOAMP) pour PME et indépendants.

Chaque jour : récupère les nouveaux avis de marché publiés au BOAMP (open data,
Licence Ouverte Etalab), pré-filtre par mots-clés et départements, fait noter
chaque avis par Claude selon le profil du client (score 0-100 + raison en clair),
puis produit un digest email. Voir docs/BUSINESS.md pour l'offre commerciale.
"""

__all__ = ["boamp", "profile", "prefilter", "scorer", "digest", "store", "mailer"]
