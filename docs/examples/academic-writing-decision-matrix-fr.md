# Matrice Decisionnelle FR: Redaction Scientifique Assistee par IA

Last updated: 2026-02-26

## Objectif

Mapper chaque type d'etude a:

1. la checklist metodologique obligatoire,
2. la structure de redaction attendue,
3. les gates de qualite (preuve, DOI, compliance),
4. le style de raisonnement scientifique en francais.

Cette matrice est concue pour etre compatible avec le pipeline de ce repo (`run_academic_pipeline.py`).

## Priorite normative (ordre d'application)

1. Regles de votre ecole doctorale / universite (SCD/ED).
2. Cadre national et depot these (Légifrance + ABES/STAR).
3. Guide auteur de la revue cible.
4. Checklist reporting (EQUATOR ou equivalente) selon le design d'etude.
5. Conventions de style FR (OQLF + SI/BIPM).

## Matrice par type d'etude

| Type d'etude | Checklist principale | Structure recommandee | Regles de gate minimales |
|---|---|---|---|
| Essai randomise (RCT) | CONSORT 2025 | IMRaD + flowchart + limitations | `require_all_verified=true`, `require_doi=true`, policy strict |
| Protocole d'essai | SPIRIT 2025 | Contexte, objectifs, design, endpoints, analyse, ethique | `require_all_verified=true`, `require_doi=true`, policy strict |
| Etude observationnelle | STROBE | IMRaD + biais + confounders + limitations | `require_all_verified=true`, `require_doi=true`, policy strict |
| Revue systematique / meta-analyse | PRISMA 2020 (+ extension) | Question, strategie recherche, selection, synthese, limites | `require_all_verified=true`, `require_doi=true`, policy strict |
| Protocole de revue systematique | PRISMA-P | Rationale, question, criteres, methodes, plan statistique | `require_all_verified=true`, `require_doi=true`, policy strict |
| Exactitude diagnostique | STARD 2015 | Population, index test, reference standard, resultats | `require_all_verified=true`, `require_doi=true`, policy strict |
| Modele predictif | TRIPOD | Data, modelisation, validation, performance, limites | `require_all_verified=true`, `require_doi=true`, policy strict |
| Recherche qualitative | SRQR ou COREQ | Contexte, reflexivite, echantillon, analyse thematique, limites | `require_all_verified=true`, `require_doi=true`, policy lenient ou strict selon ED |
| Cas clinique | CARE | Chronologie, presentation, interventions, outcomes, limites | `require_all_verified=true`, `require_doi=true`, policy strict |
| Preclinique animal | ARRIVE 2.0 | Design, randomisation, blindage, welfare, analyses | `require_all_verified=true`, `require_doi=true`, policy strict |
| Evaluation economique en sante | CHEERS 2022 | Perspective, couts, outcomes, horizon, incertitude | `require_all_verified=true`, `require_doi=true`, policy strict |
| Guideline / recommandation | RIGHT / AGREE Reporting | Portee, methode, panel, recommandations, implementabilite | `require_all_verified=true`, `require_doi=true`, policy strict |

## Regles de raisonnement scientifique (obligatoires)

Chaque paragraphe substantiel doit suivre ce schema:

1. Assertion principale.
2. Support probant explicite (source/chunk).
3. Mecanisme ou interpretation.
4. Limites / incertitude / alternatives.
5. Portee de generalisation.

Formulations conseillees:

1. "suggere", "est associe a", "est compatible avec", "reste a confirmer".
2. Eviter les formulations absolues sans preuve forte.
3. Distinguer clairement causalite et correlation.

## Regles de style FR (operatoire)

1. Guillemets francais `« ... »` avec espaces insécables.
2. Unites SI avec espace entre valeur et unite (`25 kg`, `20 °C`).
3. Chiffres et formats homogènes dans tout le manuscrit.
4. Sigles developpes a la premiere occurrence.
5. Conventions de legende tableaux/figures uniformes sur tout le document.

## Mapping direct vers le pipeline du repo

Commande recommandee (profil strict):

```bash
python scripts/academic/run_academic_pipeline.py \
  --query-file academic_pipeline/templates/queries.json \
  --submission academic_pipeline/templates/submission_metadata.json \
  --bibliography-ssot academic_pipeline/templates/bibliography_ssot.json \
  --policy academic_pipeline/templates/policy.strict.json \
  --output-dir academic_pipeline/latest \
  --offline \
  --require-doi \
  --require-all-verified
```

Commande pour phase de brouillon (profil plus souple):

```bash
python scripts/academic/run_academic_pipeline.py \
  --query-file academic_pipeline/templates/queries.json \
  --submission academic_pipeline/templates/submission_metadata.json \
  --bibliography-ssot academic_pipeline/templates/bibliography_ssot.json \
  --policy academic_pipeline/templates/policy.lenient.json \
  --output-dir academic_pipeline/latest \
  --offline \
  --require-doi
```

## Sources officielles clefs

1. ICMJE Recommendations: https://www.icmje.org/recommendations
2. EQUATOR guidelines index: https://www.equator-network.org/reporting-guidelines/
3. PRISMA 2020: https://www.prisma-statement.org/prisma-2020
4. STROBE: https://www.equator-network.org/reporting-guidelines/strobe/
5. CONSORT: https://www.equator-network.org/reporting-guidelines/consort/
6. ARRIVE: https://www.equator-network.org/reporting-guidelines/improving-bioscience-research-reporting-the-arrive-guidelines-for-reporting-animal-research/
7. Légifrance cadre doctoral: https://www.legifrance.gouv.fr/loda/id/JORFTEXT000032587086
8. ABES STAR: https://documentation.abes.fr/aidetheses/star.html
9. OQLF (conventions FR): https://vitrinelinguistique.oqlf.gouv.qc.ca/
10. SI Brochure (BIPM): https://www.bipm.org/fr/publications/si-brochure/
