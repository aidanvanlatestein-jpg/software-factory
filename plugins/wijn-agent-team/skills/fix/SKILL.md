---
name: fix
description: Playbook voor het herstellen van een fout in een /team-run. Eerst een test die de fout laat zien, dan de kleinste fix, dan test, review en security. Alleen gebruiken binnen een /team-run.
---

# Playbook: fix

## Plan

Het plan is kort. Alleen deze kopjes zijn nodig: Doel, Bronnen, Ontwerp, Testplan, Gevoelige stroom, Stappen voor de bouwer, Acceptatiecriteria en Aandachtspunten voor security.

- Doel: wat er nu fout gaat, wat er zou moeten gebeuren, en volgens welke bron.
- De oorzaak, als de planner die in de code kan aanwijzen. Kan dat niet, dan is de eerste stap van de bouwer het vinden van de oorzaak.

Aidan keurt het plan alleen goed als de fout een gevoelige stroom raakt of als de bron onduidelijk is.

## Bouw

1. Schrijf een test die de fout laat zien en zie hem falen.
2. Maak de kleinste fix die de test laat slagen.
3. Zoek met Grep of dezelfde fout op andere plekken zit. Zet die in `build.md`. Herstel ze alleen als het plan dat zegt.

## Review

De reviewer kijkt vooral of de fix de oorzaak raakt en niet alleen het symptoom. De security-agent kijkt of de fout uitbuitbaar was. Was hij dat, dan meldt de orchestrator dat apart aan Aidan.
