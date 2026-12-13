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

## Version self-service (zéro interaction client)

Le client fait tout seul, sur le site (`veille_ao/web.py`) :
1. Il décrit son activité en 2 phrases ; l'agent d'onboarding crée son profil
   (mots-clés, exclusions, zone).
2. Il confirme son email (double opt-in, RGPD) → essai gratuit 14 jours.
3. Chaque matin, le cron envoie les digests (`python -m veille_ao --abonnes --envoyer`).
4. Avant la fin de l'essai, le digest contient un lien de paiement Stripe ;
   le webhook Stripe active ou résilie l'abonnement automatiquement.
5. Désinscription en un clic dans chaque email.

L'acquisition passe par la **publicité payante** au lieu de la prospection :
Google Ads sur des recherches à forte intention (« appel d'offres
photovoltaïque », « marchés publics site internet »…), qui mènent à la page.

## Budget (5 000 à 10 000 € disponibles) : ne pas tout dépenser d'un coup

**Phase 1 — test, ~1 000 € sur 6 semaines**
| Poste | Coût |
|---|---|
| Nom de domaine | ~15 €/an |
| Petit VPS (site + cron) | ~5-10 €/mois |
| Emails transactionnels (Brevo/Mailjet) | 0-25 €/mois |
| API Claude | ~20-60 €/mois selon le nombre d'essais |
| Stripe | pas d'abonnement, ~1,5 % + 0,25 € par paiement |
| Google Ads, 2-3 niches | 600-800 € |
| Relecture CGV / comptable (optionnel) | 100-200 € |

On mesure : coût par inscription à l'essai, taux essai → payant.

**Décision à 6 semaines**
- Coût d'acquisition d'un client payant < ~90 € (3 mois d'abonnement) →
  phase 2 : 3 000 à 5 000 € de pub sur les niches qui marchent.
- Sinon : on change de message ou de niche une fois, puis on arrête. Le reste
  du budget n'est pas touché.

## Ce qui reste manuel (soyons honnêtes)

1. Créer les comptes à ton nom : micro-entreprise, Stripe, domaine, VPS,
   emails, Google Ads (identité et SIRET requis, je ne peux pas le faire à ta place).
2. Compléter les mentions légales / CGV (placeholders `[À COMPLÉTER]`).
3. Surveiller les campagnes pub ~1 h/semaine et répondre aux rares emails.

**Règle d'arrêt** : moins de 5 clients payants au bout de 3 mois → changer de
niche ou arrêter.

## Obligations (France, non exhaustif, pas un conseil juridique)

- Statut : micro-entreprise, déclaration du chiffre d'affaires à l'URSSAF.
- CGV, mentions légales, politique de confidentialité (RGPD).
- Mention de la source BOAMP/DILA et de l'usage de l'IA dans chaque email
  (déjà intégrées au digest).
- Aucun revenu n'est garanti : les premiers mois rapportent probablement 0 €.
