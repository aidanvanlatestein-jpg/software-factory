# Software factory: het agent-team

Een Claude Code-plugin (`wijn-agent-team`) die werk door een vast team van agents laat lopen: plannen, bouwen, testen, reviewen en een security-review, met een pull request als uitkomst. Gemaakt voor [MarcsWijnClubNextGen](https://github.com/aidanvanlatestein-jpg/MarcsWijnClubNextGen), de herbouw van [MarcsWijnClub](https://github.com/aidanvanlatestein-jpg/MarcsWijnClub). Alles wat per project verschilt, staat in het project zelf, in `.claude/team/project.md`.

```
 /team <opdracht>
        │
        ▼
 ┌──────────────┐   plan.md    ┌───────────┐  ┌──────────┐
 │ orchestrator │ ───────────▶ │  planner  │  │  Aidan   │ ◀── keurt het plan goed bij
 │  (/team)     │ ◀─────────── └───────────┘  └──────────┘     een gevoelige stroom of vragen
 └──────┬───────┘
        │  branch team/<onderwerp>
        ▼
 ┌───────────┐  build.md   ┌──────────┐  test.md
 │  bouwer   │ ──────────▶ │  tester  │ ─────────┐
 └───────────┘             └──────────┘          │
        ▲                                        ▼
        │ blokkerende            ┌────────────┐     ┌────────────┐
        │ bevindingen            │  reviewer  │     │  security  │   tegelijk, alleen lezen,
        └────────────────────────┤ review.md  │     │ security.md│   zonder de redenering
          (hoogstens 3 rondes)   └────────────┘     └────────────┘   van de bouwer
                                        │ alles PASS
                                        ▼
                              commit, push, PR. Aidan merget.
```

## Het team

| Onderdeel | Bestand | Wat het doet |
| --- | --- | --- |
| Orchestrator | `commands/team.md` | Het commando `/team`. Kiest het playbook, start de agents, bewaakt de poorten, vraagt Aidan, maakt de PR |
| Planner | `agents/planner.md` | Leest de specificatie en schrijft `plan.md`, met wat er beter moet dan in wine |
| Bouwer | `agents/bouwer.md` | Bouwt het plan, met de test eerst bij bestellen, betalen en bieden |
| Tester | `agents/tester.md` | Draait de controles uit `project.md` en loopt de feature-checklist na |
| Reviewer | `agents/reviewer.md` | Juistheid, het plan, de meetlat van wine, de afspraken in de code. Alleen lezen |
| Security | `agents/security.md` | Geheimen, privacy, toegang, Mollie, IAM, workflows en de punten A1 tot en met E10 uit `beveiliging.md`. Alleen lezen |
| Playbooks | `skills/{fundament,feature,fix,review}` | De stappen per soort opdracht |
| Bewaker | `hooks/bewaker.py` | Een hook die vóór elke tool-aanroep de harde regels afdwingt |

Alle paden in de tabel staan onder `plugins/wijn-agent-team/`.

### Wat de bewaker tegenhoudt

- `cdk deploy`, `cdk bootstrap` en `cdk destroy`
- pushen naar `main`, pushen met `--force`, tags `v*` maken of pushen, een PR mergen, een release maken
- `git reset --hard` en `git clean`
- schrijven in `../wine` of buiten het project, met bestanden of met de shell
- `.claude/team/project.md`, `.claude/settings*.json` en de "Beschermde paden" uit `project.md` aanpassen
- een commit met een sleutel van AWS, Mollie, GitHub of Anthropic, een privésleutel, een Nederlands mobiel nummer of een e-mailadres buiten `voorbeeld.nl` en `example.com`
- schrijven door de reviewer en de security-agent; de planner en de tester schrijven alleen in `.team/`

De bewaker is een vangrail, geen sandbox. Het onderscheid per agent werkt alleen als Claude Code het soort agent aan de hook doorgeeft. De lijst met tools in elk agent-bestand is de eerste grens: de reviewer en de security-agent hebben geen Edit of Write.

## Installeren

1. Zet deze repository naast het project:

   ```bash
   git clone git@github.com:aidanvanlatestein-jpg/software-factory.git
   ```

   Je krijgt dan:

   ```
   ~/code/wine/               ← MarcsWijnClub (de specificatie, alleen lezen)
   ~/code/wine-next/          ← MarcsWijnClubNextGen (het project)
   ~/code/software-factory/   ← deze plugin
   ```

2. Voeg in Claude Code, in `wine-next`, de marketplace toe en installeer de plugin:

   ```
   /plugin marketplace add ../software-factory
   /plugin install wijn-agent-team@wijn-lokaal
   ```

   `.claude/settings.json` in wine-next zet `wijn-agent-team@wijn-lokaal` al aan.

3. Controleer met `/agents` dat de vijf agents er staan, en met `/hooks` dat de bewaker actief is.

4. Start de eerste run:

   ```
   /team fundament stap 1
   ```

## Gebruiken

| Opdracht | Wat er gebeurt |
| --- | --- |
| `/team fundament stap 1` | Opties voor stack en architectuur, met een advies. Aidan kiest |
| `/team fundament stap 2` | Skelet, contract, testharnas tegen de meetlat van wine, controles in CI |
| `/team fundament stap 3` | Beveiligingsbasis, plus een checklist voor de instellingen in GitHub en AWS |
| `/team fundament stap 4` | `docs/bouwvolgorde.md`: de features in volgorde, elk één PR |
| `/team feature <naam>` | Eén feature, van plan tot PR |
| `/team fix <beschrijving>` | Eerst een test die de fout laat zien, dan de kleinste fix |
| `/team review <PR of branch>` | Alleen tester, reviewer en security, zonder te bouwen |

De werkbestanden van een run staan in `.team/<datum>-<onderwerp>/` van het project, buiten git: `opdracht.md`, `plan.md`, `build.md`, `test.md`, `review.md`, `security.md` en `verslag.md`. Lessen die volgende runs helpen, zet de orchestrator in `.claude/team/MEMORY.md`.

## In GitHub Actions

Twee templates in `templates/github/`, om te kopiëren naar `.github/workflows/` van het project. Wat ze nodig hebben, staat bovenaan in elk bestand. Elke Action staat op een commit-hash, en geen van beide heeft de Claude GitHub App nodig.

| Template | Wat het doet |
| --- | --- |
| `team.yml` | Een issue met het label `team` start `/team` op een computer van GitHub. Vragen van het team komen als reactie in het issue; je antwoordt met `@claude` en je keuzes. Het resultaat is een PR. Alleen de eigenaar van de repository kan het starten |
| `team-review.yml` | De reviewer en de security-agent beoordelen elke PR en plaatsen hun rapport als commentaar |

Draait de orchestrator in GitHub Actions (`GITHUB_ACTIONS=true`), dan stelt hij zijn vragen in het issue in plaats van met het vragenvenster. Hij zet dan de werkbestanden en de branch in die reactie, zodat de volgende run verder kan waar hij stopte.

## Ontwikkelen

```bash
python3 -m unittest discover -s tests -v
```

```bash
claude plugin validate .
```

Een wijziging aan een agent of de orchestrator test je door de plugin opnieuw te laden (`/plugin`) en een kleine run te doen, bijvoorbeeld `/team review` op een bestaande PR.
