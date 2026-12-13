# Veille IA des appels d'offres : le plan

## Pourquoi cette idée (et pas une autre)

Trois agents ont comparé 5 pistes (produits Etsy générés par IA, newsletter
automatique, site SEO/affiliation, rapports Fiverr, veille d'appels d'offres).
Verdict commun : **la veille d'appels d'offres** est la seule où l'IA fait un
travail que des clients paient chaque mois, sur des données publiques
réutilisables commercialement.

| Piste | Problème principal |
|---|---|
| Produits IA sur Etsy/Gumroad | Marché saturé, Etsy durcit ses règles sur l'IA (2026) |
| Newsletter automatique | Trouver 1 000 abonnés prend 6 à 12 mois |
| Site SEO / affiliation IA | Contraire à la politique « scaled content abuse » de Google |
| Rapports Fiverr/Malt | Ce n'est pas automatique : c'est ton temps |
| **Veille appels d'offres** | Concurrence (alertes BOAMP gratuites, Marchés Online…) → il faut une niche |

## L'offre

- **Pour qui** : une PME ou un indépendant d'**un métier** dans **une région**
  (ex. bureaux d'études solaires, studios web en Occitanie).
- **Quoi** : chaque matin, un email avec les nouveaux appels d'offres du BOAMP
  qui comptent pour *son* activité, notés de 0 à 100 avec une explication en
  une phrase. Les alertes gratuites du BOAMP sont par mots-clés et bruitées ;
  ici l'IA écarte le hors-sujet (voir la démo : « logiciel de gestion de la
  dette » remonte par mots-clés pour un studio web, l'IA le note bas).
- **Prix de départ** : 29 à 39 € HT / mois, sans engagement, 2 semaines d'essai.

## Coûts

- Données BOAMP : gratuites (Licence Ouverte, citer « BOAMP, DILA »).
- IA : ~40 avis par client et par jour au maximum (plafond `max_avis_ia`),
  soit de l'ordre de quelques centimes par client et par jour avec
  `claude-opus-5-5` en effort bas (à mesurer sur un vrai mois).
- Email : un SMTP transactionnel (Brevo, Mailjet…) gratuit jusqu'à quelques
  centaines d'emails/jour.
- Hébergement : un cron sur un petit VPS ou un Mac allumé.

## Ce qui reste manuel (soyons honnêtes)

1. **Trouver les 10 premiers clients** : LinkedIn, fédérations du métier,
   emails B2B personnalisés (autorisés par la CNIL s'ils concernent l'activité
   pro du destinataire, avec lien de désinscription). Pas de spam de masse.
2. Créer le profil de chaque client (10 minutes avec lui).
3. ~2 à 4 h/semaine de support une fois lancé.

**Règle d'arrêt** : moins de 5 clients payants au bout de 3 mois → changer de
niche ou arrêter.

## Obligations (France, non exhaustif, pas un conseil juridique)

- Statut : micro-entreprise, déclaration du chiffre d'affaires à l'URSSAF.
- CGV, mentions légales, politique de confidentialité (RGPD).
- Mention de la source BOAMP/DILA et de l'usage de l'IA dans chaque email
  (déjà intégrées au digest).
- Aucun revenu n'est garanti : les premiers mois rapportent probablement 0 €.
