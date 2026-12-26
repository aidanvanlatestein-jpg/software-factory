---
name: fundament
description: Playbook voor het fundament van een nieuw project of een herbouw, zoals wine-next. Stap 1 kiest de stack, stap 2 zet het skelet en de controles neer, stap 3 de beveiligingsbasis, stap 4 de bouwvolgorde. Alleen gebruiken binnen een /team-run.
---

# Playbook: fundament

Het fundament gaat in vier stappen, elk een eigen run en een eigen PR. De opdracht noemt de stap, bijvoorbeeld `/team fundament stap 1`. Noemt hij geen stap, kijk dan in `MEMORY.md` en in de git-geschiedenis welke stap de volgende is, en vraag Aidan om bevestiging.

Bij elke stap keurt Aidan het plan goed voordat er gebouwd wordt.

## Stap 1: stack en architectuur

Het doel is een besluit, geen code.

- De planner zet in `plan.md` twee of drie opties voor taal, frameworks, opslag en infrastructuur naast elkaar. Hij beoordeelt ze op: één bron van waarheid voor regels, contract en typen; hoe goed de contracten en gedeelde gevallen van wine te toetsen zijn; de verbeterpunten uit `beveiliging.md`; de kosten in AWS; en hoe eenvoudig het voor één bouwer blijft.
- Per optie: wat er beter is dan in wine, en wat het risico is.
- Onder "Vragen voor Aidan" staat de keuze, met het advies van de planner.
- Na de keuze sla je bouwen en testen over. De planner schrijft in de map van de run `build.md` met een "Voorstel voor project.md": de controles die in stap 2 komen en de beschermde paden.
- De orchestrator zet het besluit onder "Besluiten" in `MEMORY.md` en schrijft een kort architectuurbesluit in `docs/besluiten/001-stack.md`. Die twee bestanden zijn de PR. Voor deze PR draait alleen de reviewer, op de vraag of het besluit en de bronnen kloppen. Stap 4 en de security-agent van de orchestrator vallen weg; noem dat in de PR.

## Stap 2: skelet en controles

- De mappen voor domein, contract, handlers, web-app, infrastructuur en tests, volgens het besluit van stap 1.
- Eén bron voor het contract, met gegenereerde typen voor de web-app en de server.
- Een testharnas dat de contracten uit `../wine/contract/` en de gevallen uit `../wine/tests/gedeeld/regels.json` kan draaien. Het harnas leest ze uit wine of neemt ze over met een regel waar ze vandaan komen. In deze stap mogen ze nog falen; het harnas laat zien hoeveel er slagen.
- Lint, typecontrole, tests en `cdk synth` met cdk-nag, met vaste versies en lockbestanden.
- Een workflow in `.github/workflows/` die dezelfde controles draait bij elke PR. Elke Action op een commit-hash, `permissions: contents: read`.
- De bouwer zet de commando's onder "Voorstel voor project.md" in `build.md`. Aidan neemt ze zelf over in `project.md`; daarna draait de tester ze bij elke run.
- Stacks en onderdelen in AWS beginnen met `WijnclubNext-` of `wijnclub-next-`. Er wordt niets uitgerold.

## Stap 3: beveiligingsbasis

Bouw in wat in wine pas later kwam. Gebruik `../wine/docs/beveiliging.md` als lijst.

- In de repository: `dependabot.yml` voor alle ecosystemen en de Actions, `SECURITY.md`, CodeQL voor de gekozen talen, een workflow voor productie die alleen draait op een tag `v*` die op `main` staat, met een omgeving `productie`.
- In de infrastructuur: de CSP en de Permissions-Policy, toegangslogboeken, beëindigingsbeveiliging op productie, alarmen op misbruik, een eigen bootstrap of grens voor CDK als Aidan dat in stap 1 koos.
- Wat alleen in de instellingen van GitHub of AWS kan, bouwt het team niet. De planner zet het als checklist voor Aidan in `docs/eenmalig-instellen.md`: rulesets voor `main` en tags, de omgeving `productie` met goedkeurder, toegestane Actions, secret scanning, vertrouwelijk melden.

## Stap 4: bouwvolgorde

- De planner maakt uit het pilotplan en de bouwspecificatie `docs/bouwvolgorde.md`: de features in de volgorde waarin het team ze bouwt, elk klein genoeg voor één PR. Per feature: de bronnen, de contracten en gevallen van wine die erbij horen, en of het een gevoelige stroom is.
- Eerst de stromen die de meetlat het meest laten slagen. Bestellen, betalen en bieden komen pas als het domein eronder staat.
- Aidan keurt de volgorde goed. Daarna is elke feature een run met het playbook `feature`.
