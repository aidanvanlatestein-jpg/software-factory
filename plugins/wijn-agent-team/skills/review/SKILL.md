---
name: review
description: Playbook voor alleen een review van een bestaande branch of PR in een /team-run, zonder te bouwen. Draait de tester, de reviewer en de security-agent. Alleen gebruiken binnen een /team-run.
---

# Playbook: review

Er wordt niets gebouwd en niets gecommit.

1. De opdracht noemt een branch of een PR. Bij een PR haal je de branch op met `gh pr checkout <nummer>`. Stap 2 van de orchestrator, de branch maken, sla je over.
2. Er is geen plan van de planner. Schrijf zelf een kort `plan.md` met het doel van de branch, uit de PR-beschrijving of de commitberichten, en zet de acceptatiecriteria op "zoals de PR beschrijft".
3. Draai de tester. Draai daarna de reviewer en de security-agent tegelijk, zoals in stap 5 van de orchestrator.
4. Geen herstelrondes. Meld de uitslag aan Aidan, met de blokkerende bevindingen eerst.
5. Wil Aidan de bevindingen als commentaar op de PR, plaats ze dan met `gh pr review <nummer> --comment --body-file <bestand>`. Doe dat alleen als hij het vraagt.
