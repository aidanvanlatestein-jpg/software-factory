---
name: feature
description: Playbook voor één feature in een /team-run. Volgt de volledige stroom plan, bouw, test, review en security, met de feature-checklist uit project.md. Alleen gebruiken binnen een /team-run.
---

# Playbook: feature

Eén feature is één run en één PR. Staat er een `docs/bouwvolgorde.md`, neem dan de feature uit de opdracht, of anders de eerste die nog niet af is.

## Plan

- De planner volgt de feature-checklist uit `project.md`. Elk punt krijgt een test, of een reden waarom het niet geldt.
- "Wat beter is dan in wine" is verplicht en toetsbaar.
- Aidan keurt het plan goed als de feature een gevoelige stroom raakt, als er vragen zijn, of als het plan afwijkt van de specificatie. Anders gaat de run door.

## Bouw

- Bij een gevoelige stroom komt eerst de test van die stroom, dan de code.
- Komt er een aanroep bij, dan komt eerst het schema in het contract, dan de contracttest, dan de handler.
- Wijkt het gedrag af van wine, dan komt er een eigen versie van het document in `docs/`, met een regel waar het vandaan komt.

## Klaar

De feature is klaar als:

- de tester PASS geeft;
- de reviewer en de security-agent allebei PASS geven;
- het aantal contracten en gedeelde gevallen van wine dat slaagt niet lager is dan op `main`. Noem het aantal in de PR.
