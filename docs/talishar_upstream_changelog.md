# 📜 Talishar Upstream Changelog & Version Tracking

Este documento registra o histórico de sincronização com os repositórios oficiais do Talishar (Backend e Frontend).
Ele serve como referência para os agentes de IA entenderem exatamente quais mudanças foram introduzidas upstream, quais commits estão ativos e o que precisa de atenção técnica.

---

## 📌 Versões Atualmente Rastreadas

| Repositório | Repositório Remoto | Commit SHA Atual | Data do Commit | Status Local |
| :--- | :--- | :--- | :--- | :--- |
| **Talishar (Backend)** | `https://github.com/Talishar/Talishar.git` | `e5e8ffad1` (`e5e8ffad17ca637179ddd59c57cb58ae5fe45ae3`) | 2026-11-18 | ✅ Sincronizado + Patches Aplicados |
| **Talishar-FE (Frontend)** | `https://github.com/Talishar/Talishar-FE.git` | `babc0b297` (`babc0b297a094beed1c6e0bca5f291cd654003ac`) | 2026-11-18 | ✅ Sincronizado + Patches Aplicados |

---

## 🤖 Guia para Agentes de IA

Quando o Talishar oficial atualizar:
1. **Patches de IA**: Sempre verifique se os arquivos em `setup_templates/` continuam compatíveis com as versões upstream.
2. **Novas Mecânicas/Cartas**: Se houver novidades em `CardDictionaries/`, `extract_card_db.py` é executado automaticamente para atualizar `data/fab_cards_db.json`.
3. **Frontend Vite**: Se novas páginas ou componentes forem adicionados upstream (ex: `AdRailLayout`), garanta que existam mocks adequados em `setup_templates/frontend/bannerUnit/` para compilação offline.

---

## 🕒 Histórico de Sincronizações

### 🔄 Sincronização em 2026-11-19 00:20:03

#### Talishar Backend
- **Transição de Versão**: `8de9ddfc3` (2026-10-07) ➔ `e5e8ffad1` (2026-11-18)
- **Novos commits incorporados**: 598
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Banco fab_cards_db.json reindexado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `e5e8ffad1` (2026-11-18 por **Paul Gibby**) — fix okana scar wraps and tarpit trap
* `2d28d74c6` (2026-11-18 por **Paul Gibby**) — shake down can't name purple
* `c95f8e1a7` (2026-11-18 por **Paul Gibby**) — refactor shake down to work with purple
* `5908e2d8a` (2026-11-18 por **Paul Gibby**) — fix autumn's curse to check renames
* `b95f46b4c` (2026-11-18 por **Paul Gibby**) — fix card effect hit effects always going away on hit
* `f33c67aca` (2026-11-18 por **Paul Gibby**) — better tracking banish source on nuu's ability
* `3d896d6d1` (2026-11-18 por **Paul Gibby**) — missing brackets
* `a7803bd9a` (2026-11-18 por **Paul Gibby**) — fix nuu ability on non-action cards
* `6412dda33` (2026-11-18 por **Paul Gibby**) — rework nuu ability to interact correctly with shimmering specter
* `bdb7e6d13` (2026-11-18 por **Paul Gibby**) — fix typo
* `bdcfc3d62` (2026-11-18 por **Paul Gibby**) — rework how tarpit trap works
* `bffb7573a` (2026-11-18 por **Paul Gibby**) — fix steal reactions working on chelicera
* `19b3db41d` (2026-11-17 por **Paul Gibby**) — fix die roll missed in last push
* `8b5b4ee2a` (2026-11-17 por **Paul Gibby**) — refactor crazy brew
* `11aafda71` (2026-11-17 por **Paul Gibby**) — fix professional rivalry on flicking self
* `d313088d2` (2026-11-17 por **PvtVoid**) — Prevent people from redoing Scabskins in a turn. Rolling the die is deterministic for that turn
* `cb39aced0` (2026-11-17 por **PvtVoid**) — Try to fix error bugs
* `2fad7609f` (2026-11-17 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `ee870fd58` (2026-11-17 por **PvtVoid**) — Fix DrawAndPutBack always writting "Top" even for bottom
* `13191bbfb` (2026-11-17 por **Paul Gibby**) — rework money or your life
* `7d766d45d` (2026-11-17 por **PvtVoid**) — Fix Fractal Replication not getting Mirage + not working on defense
* `f8b6ffdb6` (2026-11-17 por **PvtVoid**) — Fix Money or Your Life
* `7566389fe` (2026-11-17 por **PvtVoid**) — Fix charts showing start of game at 20hp by default due to * on viserai_ursuper
* `9d2d27502` (2026-11-17 por **PvtVoid**) — Fix lost in thoughts not revealing a card when you target yourself
* `389003ae3` (2026-11-17 por **PvtVoid**) — Make Lady Barthimont a trigger on play instead of on resolve
* `134aa92da` (2026-11-17 por **PvtVoid**) — Fix Give and Take trigger owner
* `845e83fcd` (2026-11-17 por **PvtVoid**) — Update older cards not being trigger or resolving on play
* `a4b507b03` (2026-11-17 por **PvtVoid**) — Add a disable effect arrival setting
* `bdd3ef76e` (2026-11-17 por **PvtVoid**) — Make Runeblood Barrier and Ironsong Pride enter the arena effect instead of on card resolves
* `cfce03318` (2026-11-17 por **PvtVoid**) — Bonds of Memory check gains life if any two cards banished this chain link share a name, instead of checking whether the newly banished card matches an earlier one
* `727919def` (2026-11-17 por **PvtVoid**) — Fix Thaw only offering your own targets, add frozen items and auras.
* `fbf6d9e72` (2026-11-17 por **PvtVoid**) — Fix Northern Winds to give aura "under any number of heroes’ control” and fix your own frozen cards being unfreeze at that start of the other player turn instead of yours
* `a207ddd29` (2026-11-17 por **PvtVoid**) — Fix Snarky Prick not being a May ability
* `fade69fc8` (2026-11-17 por **PvtVoid**) — Fix Murky water not checking for min cost
* `b34fb2d66` (2026-11-17 por **PvtVoid**) — Fix Endless Arrow returning to the attacker hand and not its owner
* `2a1382447` (2026-11-17 por **PvtVoid**) — Fix Shock Charmer to return 1 only if its targeting a hero
* `07234e2f4` (2026-11-17 por **PvtVoid**) — Fix Amulet of Earth to work only on AA
* `085e4b4b3` (2026-11-17 por **PvtVoid**) — Also Lexi
* `0820c8de5` (2026-11-17 por **PvtVoid**) — Make ELE cards target any hero when legal
* `777e8234a` (2026-11-16 por **Paul Gibby**) — fix runebleed robe to work with sinchants
* `ccaa6f7d6` (2026-11-16 por **Paul Gibby**) — fix overlapping uids between graveyard and equipment
* `e314accaf` (2026-11-16 por **PvtVoid**) — Fix php error logs
* `b3f34a451` (2026-11-16 por **Paul Gibby**) — fix phial onto past chain links
* `9c3541a90` (2026-11-16 por **PvtVoid**) — Add C&C and codex disruption stats
* `c6079587e` (2026-11-16 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `94762740e` (2026-11-16 por **PvtVoid**) — Fix multiple Sand Cover getting destroyed, only the ward you chose prevents damage and gets destroyed
* `b1f361fa0` (2026-11-16 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `4209a0173` (2026-11-16 por **Paul Gibby**) — refactor stealth reactions
* `b3b6390cd` (2026-11-16 por **PvtVoid**) — Refactor Conduit of Frostburn + Stilleto
* `fa07beef7` (2026-11-16 por **PvtVoid**) — Freezing Point no longer counts frozen arsenal cards + count frostbites in equipments
* `62bd85731` (2026-11-16 por **PvtVoid**) — Refactor Arctic Incarceration and Glacial Horns
* `b7086a4dc` (2026-11-16 por **PvtVoid**) — Make Stoke the Flames optional
* `2a96adebc` (2026-11-16 por **PvtVoid**) — Fix Yendurai to only remove  its counter when damage would actually get through
* `9d71a4f7b` (2026-11-16 por **PvtVoid**) — Fix Succumb to Winter not reading the good index for frozen cards
* `849c914c3` (2026-11-16 por **PvtVoid**) — Fix Dampen to us INCREMENTCLASSSTATEBY like other arcane prevention cards
* `555f1a16f` (2026-11-16 por **PvtVoid**) — Refactor Burn them All to use ChannelPitchColor like Parched Terrain
* `791f9d10e` (2026-11-16 por **PvtVoid**) — Fix Dracona Optimai targeting
* `50dbeb34f` (2026-11-16 por **PvtVoid**) — Fix Red Hot to always shuffle after revealing
* `c58fe7950` (2026-11-16 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `e0e2f1b57` (2026-11-16 por **PvtVoid**) — Update CoreLogic.php
* `2dfc73639` (2026-11-16 por **PvtVoid**) — Fix Tempest Aurora checking a card base cost, not the declared cost
* `7fc5bd100` (2026-11-16 por **PvtVoid**) — Add banisher to Erradicate
* `c0a8b54ce` (2026-11-16 por **PvtVoid**) — Fix Nitro Mechanoid absorbing an off-hand if there was one like Ornate Tessen
* `bb55e5f57` (2026-11-16 por **PvtVoid**) — Fix rare case of Reincarnate with Berserk duplicating a card
* `b741cb0f9` (2026-11-16 por **PvtVoid**) — Fix Shield Bash working on an off-hand with 0 block value
* `49c76c483` (2026-11-16 por **PvtVoid**) — Fix Diabolic Ultimatum making the opponent choose before the player drawing the card
* `d4e71274d` (2026-11-16 por **PvtVoid**) — Fix Mind Warp drawing before it shuffled the cards
* `a37b67edc` (2026-11-16 por **PvtVoid**) — Make Blessing of Ingenuity a may ability
* `bff5ff7ea` (2026-11-16 por **Paul Gibby**) — fix hit contracts being active when defending
* `3395d1a1c` (2026-11-16 por **PvtVoid**) — Fix Wreck Havoc to me an optional turn face up
* `eca9deba0` (2026-11-16 por **PvtVoid**) — Fix Infectious Host vs allies
* `fdb3e4b5a` (2026-11-16 por **PvtVoid**) — Fix Visit the floating Dojo being optional
* `7a1e95cba` (2026-11-16 por **PvtVoid**) — Fix Destructive Deliberation triggering on allies
* `e50bc9879` (2026-11-16 por **PvtVoid**) — Fix Bonds always got go again, even when not played (e.g. Uzuri).
* `249897a87` (2026-11-16 por **PvtVoid**) — Prevent Pendulum Trap from adding and empty card when the deck is empty
* `6bff99a89` (2026-11-16 por **PvtVoid**) — Prevent blank card in hand from Mask of Malicious Manifestations
* `dccc91bc1` (2026-11-16 por **PvtVoid**) — Make reporting players private
* `cd06be213` (2026-11-16 por **PvtVoid**) — Remove duplicate
* `a887b5bb0` (2026-11-16 por **PvtVoid**) — New alt arts
* `9fc2807ac` (2026-11-16 por **PvtVoid**) — Fix Talisman of Featherfoot not working on weapons
* `33fdd91ef` (2026-11-16 por **PvtVoid**) — Fix Crown of Reflection checking the  cost properly
* `0c1fa2f13` (2026-11-16 por **PvtVoid**) — Fix Amulet of Assertiveness to no longer banishes right away. It now gives the current attack “when this hits, banish the top card”
* `ee680560d` (2026-11-16 por **PvtVoid**) — Fix Sigil of Parapets checking for both players card played instead of only the owner
* `260fa4eba` (2026-11-16 por **PvtVoid**) — Fix Amulet of Intervention being half coded before
* `df002a249` (2026-11-16 por **PvtVoid**) — Fix Battering Bolt to check if the defender can reveal + proper discard path instead of unset/addgrave
* `5622f3364` (2026-11-16 por **PvtVoid**) — Fix Imposing Visage + Frostbites
* `61c74a38b` (2026-11-16 por **PvtVoid**) — Check fo 1H for Blood on her Hands and 2H for Shatter
* `b277c5fba` (2026-11-16 por **PvtVoid**) — Fix Break of Dawn only protecting the hero and not allies
* `b2e458777` (2026-11-16 por **PvtVoid**) — Fix Blistering Assault and Soul Cleaver go again checking on resolution instead of all the time
* `125204deb` (2026-11-16 por **PvtVoid**) — Lost in Thought missing part
* `d158ee184` (2026-11-16 por **PvtVoid**) — Put Dabble in Darkness name in its log
* `288250a18` (2026-11-16 por **PvtVoid**) — Check for attack action cards for Dig Up Dinner (We now have 6 pow equipments)
* `58c4df301` (2026-11-16 por **PvtVoid**) — Let player target themselves with Lost in Thought
* `97ef5d94e` (2026-11-16 por **PvtVoid**) — Add missing legal targets to Northern Winds
* `c9446e65d` (2026-11-16 por **PvtVoid**) — Update united we stand with missing heroes
* `85f8b69cb` (2026-11-16 por **PvtVoid**) — Rework log from Inertia (MZBottom cards) to write 1 log instead of X times the same
* `99e5dfe07` (2026-11-16 por **PvtVoid**) — Update Mortimer button typo
* `eb58fedbc` (2026-11-16 por **PvtVoid**) — Update CardDictionary.php
* `3ece420e5` (2026-11-16 por **PvtVoid**) — Backend performance improvements
* `9a3fdbd5e` (2026-11-15 por **Paul Gibby**) — fix allies getting banished
* `396b0a8d4` (2026-11-15 por **Paul Gibby**) — fix under the trap door to catch the card being destroyed
* `7fe6aa5b4` (2026-11-15 por **PvtVoid**) — Merge pull request #1449 from Blighting/feat/equipment-values
* `ec86ba9cb` (2026-11-15 por **Evgeny**) — Send a star as the block value of Arcanite Fortress and Base of the Mountain
* `01bd49905` (2026-11-15 por **PvtVoid**) — Show card name instead of slug in My Decks
* `91602d2f1` (2026-11-15 por **PvtVoid**) — Fix created token alt art now showing in My Decks
* `ce3c3a267` (2026-11-15 por **PvtVoid**) — Merge pull request #1451 from Blighting/fix/match-history-held-result
* `f85978af3` (2026-11-15 por **Evgeny**) — Record lethal wins in match history again
* `f1909a25d` (2026-11-15 por **FaBrary**) — Show a FaBrary deck's pinned printings as alt arts (#1450)
* `4ffa85502` (2026-11-14 por **Evgeny**) — Send printed block and power values for board equipment and weapons
* `ea2dabcca` (2026-11-14 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `27195d995` (2026-11-14 por **Paul Gibby**) — better fix to hope merchants hood not shuffling
* `8821df2b1` (2026-11-14 por **PvtVoid**) — Fix Merchant Hood
* `cfc7f7f21` (2026-11-14 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `30a0cc5aa` (2026-11-14 por **PvtVoid**) — Another update to the queue
* `b8e233a11` (2026-11-14 por **Paul Gibby**) — move unreleased set list to a shared location
* `4c8777577` (2026-11-14 por **PvtVoid**) — Some queue updates
* `e05e58bdc` (2026-11-14 por **PvtVoid**) — Add labels to Blessing of Qi
* `74fe43bc7` (2026-11-14 por **PvtVoid**) — Dont let block players match each others in the queue
* `9e153d3b7` (2026-11-14 por **Eugene**) — Keep a history of each account's last 20 matches (#1448)
* `cde506377` (2026-11-14 por **PvtVoid**) — Add queue and rework create games
* `e8ce29fde` (2026-11-14 por **PvtVoid**) — Shuffle Merchant hood even if the deck is empty
* `9671148e4` (2026-11-14 por **PvtVoid**) — Prevent sending double results at end game and ask for undo after game is done
* `da600f336` (2026-11-14 por **PvtVoid**) — Check pitch restriction for auto-pitch and fix Tome of Imperial Flame not auto pitching if said yes
* `65abd2388` (2026-11-13 por **PvtVoid**) — Fix PayResourcesFromPool not doing the auto-pitch when paying for effects like bloodrot
* `407634aeb` (2026-11-13 por **PvtVoid**) — Merge pull request #1447 from Blighting/revert/eye-of-ophidia
* `cb4fa4ca7` (2026-11-13 por **Evgeny**) — Remove the Eye of Ophidia hit preview
* `3fc7a24a9` (2026-11-13 por **PvtVoid**) — Fix php errors
* `f940f4c8f` (2026-11-12 por **PvtVoid**) — Fix CR 4.4.3 order for the end of turn
* `f77319bc7` (2026-11-12 por **PvtVoid**) — Fix php error logs
* `b58dc74d5` (2026-11-12 por **Paul Gibby**) — rework shove off
* `3089d46d5` (2026-11-12 por **Paul Gibby**) — make new assign effect to card work through the attack queue
* `686e5f1d0` (2026-11-12 por **Paul Gibby**) — fix chromatic refinement with new assign effect to card
* `3bdbfc064` (2026-11-12 por **Paul Gibby**) — if an effect needs attaching, it doesn't need CombatEffectActive
* `15cf3a95f` (2026-11-12 por **Paul Gibby**) — update AssignEffectToCard to work with uzuri
* `e53f17bc1` (2026-11-12 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `28de5453b` (2026-11-12 por **Paul Gibby**) — future facing fix to battle clearing bellow
* `49b54620e` (2026-11-12 por **PvtVoid**) — Damage dealt by your ally now counts as you dealing damage to the opponent
* `9a2ecb4a2` (2026-11-12 por **PvtVoid**) — Couple more fixes for metatype, Adjudicator class typo
* `2e97794bd` (2026-11-12 por **PvtVoid**) — Fix Battle Clearing Bellow
* `cf6d42146` (2026-11-12 por **PvtVoid**) — Implementation of Traits on Talishar
* `48e0c0b46` (2026-11-12 por **PvtVoid**) — Add to Cogwerx Gyrostriders a defautl gem
* `dc13f41f6` (2026-11-11 por **Evgeny**) — Show real lethal damage, chain-close heals and spectator hands in the hit preview
* `dee32ab13` (2026-11-11 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `b19364e91` (2026-11-11 por **Paul Gibby**) — rework tarpit trap
* `57195de98` (2026-11-11 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `42161e84c` (2026-11-11 por **PvtVoid**) — Fix php error logs
* `7f58049b0` (2026-11-11 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `ebc9d9799` (2026-11-11 por **Paul Gibby**) — big change to arcane buff attaching
* `1c4b64838` (2026-11-11 por **PvtVoid**) — Fix seeded random with 2 of the same card in hand not discarding the same way after an undo
* `5f7ebd94f` (2026-11-11 por **PvtVoid**) — Fix emergency services curing multiple of the same disease
* `42f6fe47e` (2026-11-11 por **PvtVoid**) — Fix php error log
* `c2be43b72` (2026-11-11 por **Evgeny**) — Add a dry-run hit preview for the current attack
* `821367e17` (2026-11-11 por **PvtVoid**) — Update cards created tab in stats
* `b36b6abff` (2026-11-11 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `f6db75ee2` (2026-11-11 por **Paul Gibby**) — make oasis lifegain optional if on manual targeting
* `190c0300b` (2026-11-11 por **PvtVoid**) — Improve mobile animation on EffectArrival
* `58c715766` (2026-11-10 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `67943c4ac` (2026-11-10 por **Paul Gibby**) — fix edge case in DrawAndPutBack for the bottom card
* `805fe4700` (2026-11-10 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `9c647dd48` (2026-11-10 por **PvtVoid**) — Don't show/save bot games in recent played games
* `7042e4fe0` (2026-11-10 por **PvtVoid**) — Update RecentGameLibraries.php
* `bf4a14797` (2026-11-10 por **PvtVoid**) — Keep last 3 games saved and compressed for user to replay/save them later
* `4970d5a00` (2026-11-10 por **PvtVoid**) — Don't automatically pick a card for Provoke if your hand is all the same cards
* `af33ce6d5` (2026-11-10 por **PvtVoid**) — Try to prevent double pass on lag
* `303e87f2c` (2026-11-10 por **PvtVoid**) — Log fix for replay dice roll
* `0e073bd0a` (2026-11-10 por **PvtVoid**) — Add in replay the roll result
* `efa9a1b35` (2026-11-10 por **PvtVoid**) — Log damage prevented by Frailty
* `6d66fc98b` (2026-11-10 por **Paul Gibby**) — add effect index to IsCombatEffectActive
* `87174f543` (2026-11-10 por **Paul Gibby**) — add safeguard to GiveDiseaseAwait
* `ff1503ab4` (2026-11-10 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `a542e6336` (2026-11-10 por **Paul Gibby**) — add safeguards to StealAura
* `c0c9e313d` (2026-11-10 por **PvtVoid**) — Merge pull request #1443 from Blighting/feat/fanned-hand-pc-tip
* `1998095c9` (2026-11-10 por **Evgeny**) — Merge remote-tracking branch 'origin/main' into feat/fanned-hand-pc-tip
* `025a3b0bf` (2026-11-10 por **PvtVoid**) — Allow users to change deck in a rematch
* `742e5ddb0` (2026-11-10 por **PvtVoid**) — Fix X was destroyed under 1 log
* `a1a6e93be` (2026-11-10 por **PvtVoid**) — Add disease stats
* `9c63674db` (2026-11-09 por **Paul Gibby**) — add "EffectNeedsAttaching" to cogwerx gyrostriders
* `5b5605305` (2026-11-09 por **Paul Gibby**) — fix open the gate and act on intel
* `6371b52e6` (2026-11-09 por **Paul Gibby**) — first batch of MPB cards
* `15ec283c6` (2026-11-09 por **Paul Gibby**) — min equipment
* `ecb719985` (2026-11-08 por **Paul Gibby**) — fix share name to handle both gamestate sanitized and unsanitized for meld cards
* `569f123dd` (2026-11-08 por **Paul Gibby**) — fix capitalization
* `68192e844` (2026-11-07 por **Paul Gibby**) — apply errata to murky water
* `6eab16ee6` (2026-11-07 por **Paul Gibby**) — make repeat recon properly a state based trigger
* `ff09e3d98` (2026-11-07 por **Paul Gibby**) — fix tailored targeting with meld cards
* `e4cddc00d` (2026-11-06 por **Paul Gibby**) — mark MPA legal
* `28b528971` (2026-11-06 por **Paul Gibby**) — switch Banish->remove to use RemoveBanish, better tested
* `5d1440ad2` (2026-11-06 por **Paul Gibby**) — stardardize names for hero preferrence lobby joining
* `c1d79cd4c` (2026-11-06 por **Paul Gibby**) — fix gauntlets of iron will with uzuri
* `9029726cc` (2026-11-06 por **Paul Gibby**) — cogwerx gyrostriders
* `29550d510` (2026-11-06 por **Paul Gibby**) — everything but cogwerx gyrostriders
* `4b6195c63` (2026-11-06 por **Paul Gibby**) — set babaza and zuul block values
* `cd0b361f5` (2026-11-05 por **Paul Gibby**) — babaza and zuul
* `2f7db5b3b` (2026-11-05 por **Paul Gibby**) — add MPBCards
* `14dda210c` (2026-11-05 por **Paul Gibby**) — scaffolding for the rest of the keynote cards
* `bc8256fd7` (2026-11-05 por **Paul Gibby**) — kickback, whisper shot, rocket powered arrow
* `5936e21ce` (2026-11-05 por **Paul Gibby**) — vengeance never dies
* `ea7104e54` (2026-11-05 por **Paul Gibby**) — fix expense not spared targeting
* `29a1db39d` (2026-11-05 por **Paul Gibby**) — clean up AMOCards
* `628603e46` (2026-11-05 por **Paul Gibby**) — remove Special functions from MPA
* `83f3eaa06` (2026-11-05 por **Paul Gibby**) — vengeance never dies prototype
* `9826f03e0` (2026-11-05 por **Paul Gibby**) — modernize RKO
* `c44c25329` (2026-11-05 por **Paul Gibby**) — fix break down the bloodlines
* `33da3a015` (2026-11-05 por **Paul Gibby**) — fix easy prey to work on weapons
* `aa03bcaef` (2026-11-04 por **Paul Gibby**) — funded research and emergency services
* `521d32929` (2026-11-04 por **Paul Gibby**) — final found bugs
* `bed79a814` (2026-11-04 por **Paul Gibby**) — MPA generics
* `3bd25648e` (2026-11-04 por **Paul Gibby**) — all assassin cards in MPA
* `e0f38fe7e` (2026-11-04 por **Paul Gibby**) — another batch of MPA
* `b834aae20` (2026-11-04 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `986d41632` (2026-11-04 por **Paul Gibby**) — batch of MPA cards
* `a45a106c7` (2026-11-04 por **PvtVoid**) — Php error logs fix
* `cdc97ed6c` (2026-11-04 por **PvtVoid**) — Remove spectating requirements
* `70ef466a8` (2026-11-04 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `6c0f7faf7` (2026-11-04 por **Paul Gibby**) — assassin class draft equipment
* `6b857fa39` (2026-11-04 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `e3e872c93` (2026-11-04 por **PvtVoid**) — Add notes to replays and snapshots
* `38e395392` (2026-11-04 por **Paul Gibby**) — fix repeat reconnaissance to be a state trigger
* `c179e9ede` (2026-11-04 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `68723d49f` (2026-11-04 por **Paul Gibby**) — draft equipment
* `8b71ec6ec` (2026-11-04 por **PvtVoid**) — Update GameHealth
* `20cdaf20a` (2026-11-04 por **Paul Gibby**) — cleaning up AMO cards in MPA
* `85f582683` (2026-11-04 por **Paul Gibby**) — fix act on intel whereabouts context
* `4de8036b3` (2026-11-04 por **Paul Gibby**) — fix pinpoint elimination gamestate unsanitize
* `ed905c361` (2026-11-04 por **Paul Gibby**) — fix spiders cut condition
* `4f671cda6` (2026-11-04 por **Paul Gibby**) — remove call to missing function
* `fc37ef81a` (2026-11-04 por **PvtVoid**) — New options: disable shortcut + Hide Log Noise and browser notifications when away (opt-in)
* `fb5e8d926` (2026-11-04 por **PvtVoid**) — Volume and Sounds settings
* `14fdf032d` (2026-11-04 por **PvtVoid**) — More accessibility setting options
* `0abd9e001` (2026-11-03 por **PvtVoid**) — Merge pull request #1444 from Talishar/heave-rework
* `5c2967055` (2026-11-03 por **Paul Gibby**) — heave rework
* `71285b5d1` (2026-11-03 por **PvtVoid**) — Remove dead code
* `d563b546e` (2026-11-03 por **PvtVoid**) — Allo metafy articles/post to be on the community content highlight
* `e7ddfe706` (2026-11-03 por **Paul Gibby**) — fix danger digits with a dagger after itself in the char
* `c35f76567` (2026-11-03 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `90bd53952` (2026-11-03 por **Paul Gibby**) — act on intel not optional
* `91b51906a` (2026-11-03 por **PvtVoid**) — Clear some border-radius and update game description heroes choices based on format
* `a7b535579` (2026-11-03 por **PvtVoid**) — Remove all useless puzzle code
* `2fe1d4d9d` (2026-11-03 por **PvtVoid**) — Cleanup unused code
* `d578dd04f` (2026-11-02 por **Paul Gibby**) — fix some OtherPlayer calls
* `2a71c4c3d` (2026-11-02 por **Paul Gibby**) — last of the spoiled MPA cards
* `920f27f2a` (2026-11-02 por **Paul Gibby**) — wristcuff_injectors blade break
* `c5c4119a1` (2026-11-02 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `c5fdcfb33` (2026-11-02 por **Paul Gibby**) — big batch of MPA cards
* `e6f48d63b` (2026-11-02 por **PvtVoid**) — Fix lobby going dead if the same player join/leave 3 times
* `e5c4c4e77` (2026-11-02 por **PvtVoid**) — Refactor ByColor and OtherPlayer
* `fdc5d7c27` (2026-11-02 por **PvtVoid**) — Remove dead code
* `a8e9fa77b` (2026-11-02 por **PvtVoid**) — Refactor zone wrapper base class
* `92c8ba8e7` (2026-11-02 por **PvtVoid**) — Refactor Search zone lookups
* `ca8e0f16f` (2026-11-02 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `abf5aa40e` (2026-11-02 por **Paul Gibby**) — fix tailored targeting with another buff on the card
* `499395b5b` (2026-11-02 por **PvtVoid**) — Update GameHealthReport
* `f5dc62ad2` (2026-11-02 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `831d6d68a` (2026-11-02 por **Paul Gibby**) — allow tailored targeting to work when flicking while attacking an ally
* `1219cd44f` (2026-11-02 por **PvtVoid**) — GameHealthReport
* `bbf1765b3` (2026-11-02 por **Paul Gibby**) — fix beacon of victory search
* `2e1645136` (2026-11-02 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `1b3c9d8c0` (2026-11-02 por **Paul Gibby**) — refactor beacon of victory
* `9b03b5886` (2026-11-02 por **PvtVoid**) — php error logs fixes
* `5aa1071b0` (2026-11-02 por **PvtVoid**) — Fix favorites saved deck always saved even when failling
* `bd681f9e2` (2026-11-02 por **PvtVoid**) — Fix multiple copy of Will of Arcana amp effect showing as 1
* `19d3437d0` (2026-11-02 por **PvtVoid**) — Fix mods not being replaced for piles
* `dc8c0e490` (2026-11-02 por **PvtVoid**) — Update BuildPlayerInputPopup.php
* `b5f718908` (2026-11-02 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `3501ed033` (2026-11-02 por **Paul Gibby**) — isolation vestment only discounts when attacking a hero
* `83307fb08` (2026-11-02 por **PvtVoid**) — Fix Min/Mad mastery + update spectator list with filters, turn and life
* `707b1b203` (2026-11-02 por **PvtVoid**) — Standardize and carry more information about card in the player prompt for easier recognizing which one to choose
* `d51d2e346` (2026-11-02 por **PvtVoid**) — Add Graven Call in discard a gem
* `67a50f535` (2026-11-02 por **PvtVoid**) — Add Edge Laden plate gem
* `0585c0f1a` (2026-11-02 por **PvtVoid**) — Update zones with quick switch to banish and better sorting to replicate IRL zones
* `b47105db5` (2026-11-01 por **Paul Gibby**) — add mortimer precon
* `3c5362a55` (2026-11-01 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `e5d3861ee` (2026-11-01 por **Paul Gibby**) — fix uid tracking for attack queue attacks
* `98671ec75` (2026-11-02 por **PvtVoid**) — Add "Hide hand from friends" settings and an "open hand" option for private games
* `30c4d4f13` (2026-11-02 por **PvtVoid**) — Allow users to remove one blocking card at a time
* `434e167c0` (2026-11-02 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `8bdc59a6c` (2026-11-02 por **PvtVoid**) — Add a "Offer Draw" button for stalemate or "Claim Draw" if someone disconnected
* `07cd0f712` (2026-11-01 por **Paul Gibby**) — make battered beaten and broken count equipped auras
* `fd3d0df78` (2026-11-01 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `571be318d` (2026-11-01 por **Paul Gibby**) — AMO cards
* `6c2d5dada` (2026-11-01 por **PvtVoid**) — Improve single player bots
* `6aa6190af` (2026-11-01 por **PvtVoid**) — Add guard to undo
* `61aebc38b` (2026-11-01 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `015c7b05d` (2026-11-01 por **Paul Gibby**) — allow monolith of galcia to work on frozen meklovossen
* `7c13bc7dc` (2026-11-01 por **PvtVoid**) — Improve moderation window for reports and warnings indicator
* `145a30fff` (2026-11-01 por **PvtVoid**) — Fix php error logs
* `21d3f413c` (2026-11-01 por **PvtVoid**) — Try to improve puzzles solver logic
* `73f2fef82` (2026-11-01 por **PvtVoid**) — Fix rule 7.7.3 skipping every 2nd item
* `9241d8bc0` (2026-11-01 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `627de2790` (2026-11-01 por **PvtVoid**) — Fix so damage bonus isn't applied multiple times if an multiple targets are hit at once
* `5b26969ed` (2026-11-01 por **PvtVoid**) — Put allies in owner graveyard and not controller
* `9a50614fb` (2026-11-01 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `13193ec0c` (2026-11-01 por **Paul Gibby**) — make oasis respite work on burn up
* `5bb2ab22d` (2026-11-01 por **PvtVoid**) — Fix Cutty_Shark_Quick_Clip_Yellow code never being reached
* `cdf77f156` (2026-11-01 por **PvtVoid**) — Fix Reaping Blade precedence
* `3d24ef611` (2026-11-01 por **PvtVoid**) — Fix all disease tokens to have effectController and work on Sick Intent's
* `f8176c17e` (2026-11-01 por **PvtVoid**) — Fix courrier having wrong data in fabcube
* `bada51458` (2026-11-01 por **PvtVoid**) — Fix Bloodied Shield missing BladeBreak
* `5c78bcceb` (2026-11-01 por **PvtVoid**) — Fix Sick Intent checking for $i instead of $j
* `46ef7b52d` (2026-11-01 por **PvtVoid**) — Cout Exertion for Prolonged Illness
* `5fa69a09b` (2026-11-01 por **Paul Gibby**) — painful choice live
* `3eff9b351` (2026-10-31 por **Paul Gibby**) — painful choice prototype
* `84fa711f4` (2026-10-31 por **Paul Gibby**) — spike slasher live
* `3d1ec47e9` (2026-10-31 por **Paul Gibby**) — fix flicked phial dagger when attacking an ally
* `c601f8c18` (2026-10-31 por **Paul Gibby**) — better fix for auto-pitching cards to effects
* `7163deab8` (2026-10-31 por **Paul Gibby**) — Revert "extend AutoPitchForcedSetting to PitchCard"
* `56e472298` (2026-10-31 por **Paul Gibby**) — extend AutoPitchForcedSetting to PitchCard
* `4dab84ae4` (2026-10-31 por **Paul Gibby**) — don't discount activated reactions
* `7b915d4d1` (2026-10-31 por **Paul Gibby**) — make spike slasher persist through uzuri ability
* `368bde8db` (2026-10-31 por **Paul Gibby**) — spike slasher prototype
* `254bb65c2` (2026-10-31 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `71c1a006b` (2026-10-31 por **Paul Gibby**) — update we take candy team member's capitalization
* `c969ff179` (2026-10-31 por **PvtVoid**) — Cindra LL
* `482c14270` (2026-10-30 por **PvtVoid**) — Last fix for shared replays
* `1f2e8bae6` (2026-10-30 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `c858d8a4b` (2026-10-30 por **Paul Gibby**) — fix sick intent being active on defense
* `899fdf8c7` (2026-10-30 por **PvtVoid**) — Another update to fix shared replay link image
* `376a9e4d8` (2026-10-30 por **PvtVoid**) — Fix shared replay image
* `019b66ee9` (2026-10-30 por **PvtVoid**) — Try to make the replay shared link interesting
* `49b36fb43` (2026-10-30 por **Paul Gibby**) — track meklovossen playability with direct subcard count
* `58c7ba5c4` (2026-10-30 por **Paul Gibby**) — fix checking for bribe the guard on a past chain link
* `6772d1e49` (2026-10-30 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `6c333589d` (2026-10-30 por **Paul Gibby**) — make the seeds trigger sick intent
* `2eabddc87` (2026-10-30 por **PvtVoid**) — Php error logs fixes
* `f8446f682` (2026-10-29 por **Paul Gibby**) — fix bribe the guards against multiple blocks
* `268ce4e94` (2026-10-29 por **Paul Gibby**) — fix wagers to check current link rather than past link
* `04db26de6` (2026-10-29 por **Paul Gibby**) — fix soul harvest with facedown cards
* `2ee805ceb` (2026-10-29 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `570bad611` (2026-10-29 por **Paul Gibby**) — Zane release
* `d3c72f708` (2026-10-29 por **PvtVoid**) — Php error logs fix
* `7b7b108f1` (2026-10-29 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `5b624dcb6` (2026-10-29 por **Paul Gibby**) — sickening cards
* `bac98e640` (2026-10-29 por **Paul Gibby**) — concoct agony and sick intent
* `847755526` (2026-10-29 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `58607b923` (2026-10-29 por **PvtVoid**) — PHP performance improvements
* `ad1bf90ba` (2026-10-29 por **Paul Gibby**) — fix capitalization
* `3f73012ff` (2026-10-29 por **Paul Gibby**) — test adding myself back into team take candy
* `587df42fe` (2026-10-29 por **Paul Gibby**) — remove self from take candy
* `04c68e916` (2026-10-29 por **Paul Gibby**) — add thing back
* `4a1cb5be9` (2026-10-29 por **Paul Gibby**) — remove thing
* `4a04da224` (2026-10-29 por **Paul Gibby**) — nothing
* `6b0a05a81` (2026-10-29 por **Paul Gibby**) — missed a thing
* `0b8ed9baf` (2026-10-29 por **Paul Gibby**) — Add we take candy team
* `cd73aeb61` (2026-10-29 por **Paul Gibby**) — MPA generated update
* `2b642dc18` (2026-10-29 por **Paul Gibby**) — disable layer step go again checks if the effect is associated with an attack
* `41aa99434` (2026-10-29 por **Evgeny**) — Save whether the fanned hand tip was shown
* `e993cf569` (2026-10-29 por **Paul Gibby**) — sick intent prototype
* `f8aea8984` (2026-10-29 por **Paul Gibby**) — relentless pursuit should only go to the bottom if you've attacked the hero
* `bf80b8dd7` (2026-10-29 por **Paul Gibby**) — fix bribe the guards
* `ca61be233` (2026-10-28 por **Paul Gibby**) — uzuri stealths
* `ce3a09c26` (2026-10-28 por **Paul Gibby**) — don't let the defender activate an attacking rally
* `210eb0fbf` (2026-10-28 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `33fc3aa6f` (2026-10-28 por **Paul Gibby**) — uzuri stealth prototypes
* `0c372d8f8` (2026-10-28 por **PvtVoid**) — Add implicit value toggle (for ally damage for example)
* `059202d2f` (2026-10-28 por **Paul Gibby**) — flip the script
* `6baef1d81` (2026-10-28 por **Paul Gibby**) — Merge pull request #1442 from Blighting/fix/dwarf-preblock-power
* `53fbfe90d` (2026-10-28 por **Evgeny**) — Keep the Dwarf +1 in the attacker's power during the defend step
* `57fb8ae74` (2026-10-27 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `1ae79e07c` (2026-10-27 por **PvtVoid**) — Fix UsedOverlay not being consistant (Whiskers for example)
* `b7c7b2bf0` (2026-10-27 por **Paul Gibby**) — remove resolved comment
* `26904ac37` (2026-10-27 por **Paul Gibby**) — fix name checking for tailored targeting on the past chain link
* `b5910c2a1` (2026-10-27 por **Paul Gibby**) — fix polly going to the wrong banish zone
* `761244d47` (2026-10-27 por **Paul Gibby**) — remove weird meld logic before arc lightning check
* `f8ca4da6e` (2026-10-27 por **Paul Gibby**) — tailored targeting live
* `fae122157` (2026-10-27 por **Paul Gibby**) — skip paygoldinstead if heart of bladehold already made things free
* `2a0ce9a31` (2026-10-27 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `c00138d69` (2026-10-27 por **Paul Gibby**) — tailored targeting prototype
* `82c9b7f1a` (2026-10-27 por **PvtVoid**) — Make auras token have 1 gem state
* `7d8156f8d` (2026-10-27 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `d4f1e8445` (2026-10-27 por **PvtVoid**) — Keep the same order of cards when resolving different options from Long Whisker Loyalty
* `6ff1c25f3` (2026-10-26 por **Paul Gibby**) — more generalized fix to nebula duality
* `170841a22` (2026-10-26 por **Paul Gibby**) — fix nebula duality and wildfire
* `3fc375d3f` (2026-10-26 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `39f44d7af` (2026-10-26 por **Paul Gibby**) — demoralize the dracai live
* `51e7c37c6` (2026-10-26 por **PvtVoid**) — Bash and Blood CB
* `814ffa685` (2026-10-26 por **PvtVoid**) — Improve clarity on why you can't spectate
* `6f068955a` (2026-10-26 por **Paul Gibby**) — demoralize the dracai prototype
* `b1fff32fd` (2026-10-26 por **Paul Gibby**) — make lightning press work in the layer step of the opponent's attack
* `0133c9b28` (2026-10-26 por **Paul Gibby**) — reapply fresh from the forge fix (with bug patched)
* `90eb0d6b6` (2026-10-26 por **PvtVoid**) — Revert "make fresh from the forge work with kiss of death"
* `7eac1c92b` (2026-10-25 por **Paul Gibby**) — make fresh from the forge work with kiss of death
* `4774e0d29` (2026-10-25 por **Paul Gibby**) — rechecked the exact wording of the card
* `49476abca` (2026-10-25 por **Paul Gibby**) — cadaver handlers prototype
* `caae0ccfb` (2026-10-25 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `63c15d133` (2026-10-25 por **Paul Gibby**) — 10/26 bnr
* `185245ce0` (2026-10-25 por **PvtVoid**) — Fix some replays bugs with labels
* `0a9c6b244` (2026-10-25 por **Paul Gibby**) — rework demolition crew to work with modal cards
* `3d7896758` (2026-10-25 por **Paul Gibby**) — add a log message for the number of runechant triggers
* `67d110a46` (2026-10-25 por **Paul Gibby**) — fix burnished bunkerplate
* `46cd4cda4` (2026-10-24 por **Paul Gibby**) — rework unmake the underlings to use awaits so I can add a log message
* `63c2201f1` (2026-10-24 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `f350be752` (2026-10-24 por **Paul Gibby**) — make meklovossen unlimited use
* `d64ee1701` (2026-10-24 por **PvtVoid**) — Php backend performance improvements
* `7903b910d` (2026-10-24 por **PvtVoid**) — Update Metafy link from documentation
* `560e62cd0` (2026-10-23 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `096dc3893` (2026-10-23 por **PvtVoid**) — Lock spectating behind some requirements
* `ae512bef6` (2026-10-23 por **PvtVoid**) — Merge pull request #1441 from Blighting/feat/landscape-tip
* `9da448b74` (2026-10-23 por **Evgeny**) — Save whether the landscape layout tip was shown
* `1665f23bd` (2026-10-23 por **Paul Gibby**) — mario and Fai LL
* `a88623e9c` (2026-10-23 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `aec656382` (2026-10-23 por **Paul Gibby**) — switch graveling growl to use Num6PowPutIntoBanish
* `dcb758dd4` (2026-10-22 por **PvtVoid**) — Allow mods to delete wrong reports
* `106b8b486` (2026-10-22 por **Paul Gibby**) — rework plasma purifier to always have mode selection
* `d377bad20` (2026-10-22 por **Paul Gibby**) — refactor evo breakers
* `86bdc705b` (2026-10-22 por **PvtVoid**) — Merge pull request #1440 from Blighting/fix/replay-ignore-undo-requests
* `c6320eec1` (2026-10-22 por **Evgeny**) — Hide undo request popups from replay viewers
* `6db38c34a` (2026-10-22 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `1c30d759d` (2026-10-22 por **PvtVoid**) — Change inactivity timer based on the game description
* `3fc2af026` (2026-10-22 por **Paul Gibby**) — make make goldkis rum untapping effect administrative
* `d567b33ac` (2026-10-22 por **Paul Gibby**) — fix arcanic reproach and ally attacks
* `bf608c45d` (2026-10-21 por **Paul Gibby**) — only disable tunic border when below 3 energy counters
* `48c82e6f0` (2026-10-21 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `2a14c4cd3` (2026-10-21 por **Paul Gibby**) — fix doomsaying auto-passing
* `74b862730` (2026-10-21 por **Paul Gibby**) — Merge pull request #1439 from ben4643/lightning-greaves-gem
* `e28a3e491` (2026-10-21 por **Paul Gibby**) — switch embrace ursur to exp_may
* `8deca7ba7` (2026-10-20 por **Ben**) — add gem to lightning greaves
* `88bca5499` (2026-10-20 por **Paul Gibby**) — correctly tag the player in the uid of cards played from hand
* `cc6fe41c6` (2026-10-20 por **Paul Gibby**) — make sure to handle cards on the stack that didn't have a uid before
* `1e90bce1c` (2026-10-20 por **Paul Gibby**) — fix under the trap door to be more robust to card types
* `31a6bbbab` (2026-10-20 por **Paul Gibby**) — manually specify some rarities
* `d3530fa33` (2026-10-20 por **PvtVoid**) — Add block users moderation tool + Turn off chat
* `d0c1a6f2c` (2026-10-20 por **Paul Gibby**) — fix barbed barrage with new targeting
* `e7376f174` (2026-10-20 por **Paul Gibby**) — properly make stolen corpses cease to exist
* `33525538f` (2026-10-20 por **Paul Gibby**) — fix murky water counting echoing trap
* `76ffd8be1` (2026-10-19 por **Paul Gibby**) — fix beat of the ironsong making everything unpreventable
* `51b319c5a` (2026-10-19 por **Paul Gibby**) — mercurial skies should not apply to weapons
* `bfdb951cd` (2026-10-19 por **Paul Gibby**) — fully remove Power modifier update
* `dd197c369` (2026-10-19 por **Paul Gibby**) — remove call to PropertyModifierApplied
* `82cee0bc4` (2026-10-19 por **Paul Gibby**) — Revert "Make Korshem not manual"
* `2ade83591` (2026-10-19 por **Paul Gibby**) — give allies back from jack be before decay triggers
* `0c4d5ec3d` (2026-10-19 por **Paul Gibby**) — refactor barbed undertow
* `56780219a` (2026-10-19 por **Paul Gibby**) — don't let horrors of the past copy itself
* `a0833ae11` (2026-10-19 por **Paul Gibby**) — fix opting automation during the end phase
* `c05316959` (2026-10-19 por **Paul Gibby**) — fix boltn shot go again when base power reduced
* `d38d89cbb` (2026-10-19 por **PvtVoid**) — Fix bot ignoring starstruck and other effects
* `273acc9da` (2026-10-19 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `40681e716` (2026-10-19 por **Paul Gibby**) — fix restless cleric under war
* `6f4c8efdc` (2026-10-19 por **PvtVoid**) — Merge pull request #1434 from gr4dz3r0/gradely-deck-import
* `6bc875e51` (2026-10-18 por **Paul Gibby**) — fix min and humble
* `a2e7ae582` (2026-10-18 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `c8dd3b02c` (2026-10-18 por **Paul Gibby**) — refactor rko (and give him a gem)
* `5983d8dd9` (2026-10-18 por **PvtVoid**) — Don't show on-hit for Gusto if nothing was named
* `ced7427dc` (2026-10-18 por **Paul Gibby**) — refactor miraging metamorph and update TargetAttack
* `bdf8e8ba5` (2026-10-18 por **Paul Gibby**) — fix prolonged illness to count ddiseases destroyed before it was played
* `1c1d22005` (2026-10-18 por **Paul Gibby**) — fix horrors of the past
* `efaebff0b` (2026-10-18 por **Paul Gibby**) — enable phial of calamity
* `9733c5244` (2026-10-18 por **Paul Gibby**) — fix LinkCard Destroy putting the wrong card in yard
* `15a5ed5fd` (2026-10-18 por **Paul Gibby**) — prototype phial of calamity
* `bf5c4ca55` (2026-10-18 por **Paul Gibby**) — allow cutting retort to choose token copies
* `6771fbbe9` (2026-10-18 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `573d68998` (2026-10-18 por **Paul Gibby**) — fix backside of figment of hope counting as an AA
* `60b7c0909` (2026-10-18 por **PvtVoid**) — Merge pull request #1438 from Blighting/fix/spectator-response-cache-key
* `adad4b91f` (2026-10-18 por **Evgeny**) — Share cached game state between spectators who see the same board
* `b1c19e51a` (2026-10-17 por **Paul Gibby**) — add some gems
* `2905ab9f6` (2026-10-18 por **gr4dz3r0**) — refactor: Simplify Gradely deck integration
* `1b3e5afe0` (2026-10-17 por **Paul Gibby**) — add warning message when opt validation fails
* `7530a673c` (2026-10-17 por **Paul Gibby**) — fix hurl
* `ea282e94d` (2026-10-17 por **Paul Gibby**) — refactor zap clappers
* `461076e58` (2026-10-17 por **Paul Gibby**) — spacebar to submit reordered triggers
* `976fa49ab` (2026-10-16 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `985be28c3` (2026-10-16 por **Paul Gibby**) — fix veil and shelter from the storm
* `c50876ad0` (2026-10-16 por **PvtVoid**) — Fix Coercive + Opt duplication issue.
* `8507fd9cb` (2026-10-16 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `8f7f167d4` (2026-10-16 por **Paul Gibby**) — refactor nimblism
* `aff9597f4` (2026-10-16 por **PvtVoid**) — Rework Boltyn, V of the Vanguard and Exude to affect previous chain links
* `ef2fb40ba` (2026-10-16 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `f39e90d33` (2026-10-16 por **Paul Gibby**) — fix spire sniping with an empty deck
* `2db912681` (2026-10-16 por **PvtVoid**) — Allow players to choose which mode to use when playing a card from banish
* `1115f5e41` (2026-10-16 por **Paul Gibby**) — update generated dictionary
* `df76c37f7` (2026-10-16 por **Paul Gibby**) — add joke flow baited hook
* `274415719` (2026-10-16 por **Paul Gibby**) — fix gold baited hook and rippleaway
* `9871e6aab` (2026-10-16 por **Paul Gibby**) — refactor gold-baited hook
* `ae9923664` (2026-10-16 por **Paul Gibby**) — fix attack targeting while blocking
* `d31975f86` (2026-10-16 por **Paul Gibby**) — fix curative ceremony with no modes
* `acc237657` (2026-10-16 por **Paul Gibby**) — fix pain in teh backside
* `cce8c4c36` (2026-10-16 por **Paul Gibby**) — better fix to attack targeting at instant speed
* `712d7761e` (2026-10-16 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `3e4a51d26` (2026-10-16 por **Paul Gibby**) — partially revert fix
* `c9a53f2a9` (2026-10-16 por **Paul Gibby**) — Merge pull request #1435 from Talishar/flick-rework
* `32986318c` (2026-10-16 por **Paul Gibby**) — Merge branch 'main' into flick-rework
* `eb3f56fd3` (2026-10-16 por **Paul Gibby**) — fix issues Blightning's AI found
* `7b7e69d4f` (2026-10-16 por **Paul Gibby**) — fix attack targeting for instant attacks
* `aa302c21b` (2026-10-16 por **Paul Gibby**) — whitespace fix
* `d9a0833fa` (2026-10-16 por **Paul Gibby**) — fix soul harvest play condition to check face-down cards
* `b48d7b89a` (2026-10-16 por **Paul Gibby**) — fix back alleys and tome of pandemonium
* `d1856cda7` (2026-10-15 por **Paul Gibby**) — rework all flick effects
* `bcd9e6a8c` (2026-10-16 por **gr4dz3r0**) — feat: Add Gradely deck integration
* `75689e48a` (2026-10-15 por **Paul Gibby**) — add prototype mortimers lab
* `b6376eab7` (2026-10-15 por **PvtVoid**) — Living Legend: Dash, Kassai, and Oscilio
* `c03ae8ef4` (2026-10-15 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `9ae9f2c5f` (2026-10-15 por **Paul Gibby**) — revere the copper idol
* `acc0f5fb9` (2026-10-15 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `85adb170b` (2026-10-15 por **PvtVoid**) — Add Extinction Level Event name
* `3b876a606` (2026-10-15 por **Paul Gibby**) — fix back alley triggers when the opponent banishes them
* `1a2c672f9` (2026-10-15 por **Paul Gibby**) — quiet and raging streets
* `41d6e7f65` (2026-10-15 por **Paul Gibby**) — cure all elixir
* `0d2050421` (2026-10-15 por **Paul Gibby**) — fix huxley banishing two stealths
* `039be3cf5` (2026-10-15 por **Paul Gibby**) — swap spit and patient zero
* `51900589a` (2026-10-15 por **Paul Gibby**) — label extinction level event
* `3930f57d9` (2026-10-15 por **Paul Gibby**) — fix vyle and breaklines
* `9091145b5` (2026-10-15 por **Paul Gibby**) — fix nitromechanoid using both weapons
* `9186c7c74` (2026-10-15 por **Paul Gibby**) — boosting over madness spiral only counts as one boost
* `2e5825be9` (2026-10-15 por **Paul Gibby**) — unstable plasma pistol
* `516914f68` (2026-10-15 por **Paul Gibby**) — turn off huxley when sleeping
* `21d0621bc` (2026-10-15 por **Paul Gibby**) — fix min to turn off when sleeping
* `39bac320f` (2026-10-15 por **Paul Gibby**) — fix boosting in the min mirror
* `6d576aa37` (2026-10-15 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `d4a4d6ce9` (2026-10-15 por **Paul Gibby**) — incite aggression and resolve
* `fedcdacd2` (2026-10-15 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `3ed566305` (2026-10-15 por **PvtVoid**) — Fix bot skipping and tapping bows
* `58c593a51` (2026-10-15 por **Paul Gibby**) — make AI always take bloodrot damage
* `a485cc979` (2026-10-15 por **PvtVoid**) — Couple of minor php performance improvements
* `98cf1eb72` (2026-10-15 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `c6bd1b630` (2026-10-15 por **Paul Gibby**) — refactor plasma purifier
* `ab1e90e24` (2026-10-15 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `2fb0aa4a4` (2026-10-15 por **Paul Gibby**) — fix twin drive double boosting half-missing
* `dc129ce5c` (2026-10-15 por **Paul Gibby**) — fix horrors of the past and knnife through
* `25dd6d7cf` (2026-10-15 por **Paul Gibby**) — fix bios update applying to the wrong attack
* `1e1d1fa5a` (2026-10-15 por **Paul Gibby**) — only apply bootlegger bust up buff to itself
* `588a9bb93` (2026-10-15 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `3d21594d7` (2026-10-15 por **PvtVoid**) — Add logs to Floating Dojo if the cards were put on top or bottom
* `6bdb4125b` (2026-10-15 por **Paul Gibby**) — couriers
* `0688a065a` (2026-10-15 por **Paul Gibby**) — add the back alleys (and refactor back alley breakline)
* `9454e9f0e` (2026-10-15 por **Paul Gibby**) — incubator implanter and max tension shot
* `cc7a4e618` (2026-10-15 por **Paul Gibby**) — don't allow loading uncoded promos
* `5c43adcb6` (2026-10-15 por **Paul Gibby**) — don't let people attack with windups at instant speed
* `7dacc33f0` (2026-10-15 por **Paul Gibby**) — fix remorseless applying to the wrong attack
* `6a3aa4087` (2026-10-15 por **Paul Gibby**) — apply extinction level event to frailty and exertion
* `718fdeeb6` (2026-10-14 por **Paul Gibby**) — curative ceremony
* `fbb14990e` (2026-10-14 por **Paul Gibby**) — rework boost to follow through the attack queue
* `1446b043d` (2026-10-14 por **Paul Gibby**) — fix ability for modal attacks to be played at instant speed
* `6078860e4` (2026-10-14 por **Paul Gibby**) — fix remorseless applying to the wrong player
* `1305b1633` (2026-10-14 por **Paul Gibby**) — exertion bloom
* `571869096` (2026-10-14 por **Paul Gibby**) — add bootlegger bust up
* `a9f0828cf` (2026-10-14 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `ee46cc5ad` (2026-10-14 por **Paul Gibby**) — fix dagger targeting
* `a507dd22c` (2026-10-14 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `235bfb8de` (2026-10-14 por **PvtVoid**) — Fix log typos
* `d16b5368a` (2026-10-14 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `51bc929a6` (2026-10-14 por **Paul Gibby**) — madness spiral
* `82ff7b710` (2026-10-14 por **PvtVoid**) — Veil icon
* `101425b85` (2026-10-14 por **Paul Gibby**) — remove the loaded banished arrow for a-01
* `06015eed7` (2026-10-14 por **Paul Gibby**) — make premedidate remove itself after resolving the onhit
* `108729d8e` (2026-10-14 por **Paul Gibby**) — better fix for backspin thrust in the defend step
* `e0322bc08` (2026-10-14 por **Paul Gibby**) — revert change
* `9bb10eda6` (2026-10-14 por **Paul Gibby**) — fix infiltrate and open the gates
* `7c3ea3bb2` (2026-10-14 por **Paul Gibby**) — fix activated attacks during the defense step
* `540fb32b2` (2026-10-14 por **Paul Gibby**) — fix warnings
* `c582282fc` (2026-10-14 por **Paul Gibby**) — fix a_01 in the generated dictionaries
* `b424df6b8` (2026-10-14 por **Paul Gibby**) — fix vyle and sandscour greatbow
* `a4706b685` (2026-10-14 por **Paul Gibby**) — don't check action points when setting the attack target
* `d9c22e029` (2026-10-14 por **Paul Gibby**) — extinction level event
* `7c609854f` (2026-10-14 por **Paul Gibby**) — fix remorseless falling off
* `d4543500c` (2026-10-14 por **Paul Gibby**) — refactor premeditate
* `431920b43` (2026-10-14 por **Paul Gibby**) — fix warcry of bellona with attack queue
* `59dfa2465` (2026-10-14 por **Paul Gibby**) — refactor remorseless
* `82d18cd5b` (2026-10-14 por **Paul Gibby**) — mark outbreak as unreleased
* `9d152295c` (2026-10-14 por **Paul Gibby**) — align alpha 01 with fabrary naming convention
* `cd98eff36` (2026-10-14 por **Paul Gibby**) — add OBK draft weapons
* `9ee528a6b` (2026-10-14 por **Paul Gibby**) — Merge pull request #1433 from Talishar/huxley
* `033b64832` (2026-10-14 por **Paul Gibby**) — Reapply "Huxley"
* `236712faa` (2026-10-14 por **Paul Gibby**) — Merge branch 'main' into huxley
* `f429b69d7` (2026-10-14 por **Paul Gibby**) — don't handle dreacts with the attack queue
* `8085f5e21` (2026-10-14 por **Paul Gibby**) — Merge pull request #1432 from Talishar/revert-1431-huxley
* `12c8e9a9c` (2026-10-14 por **Paul Gibby**) — Revert "Huxley"
* `211ee217c` (2026-10-14 por **Paul Gibby**) — Merge pull request #1431 from Talishar/huxley
* `8f3783db5` (2026-10-14 por **Paul Gibby**) — add huxley
* `e63a6ee0c` (2026-10-14 por **Paul Gibby**) — Merge branch 'main' into huxley
* `c9fa42ad8` (2026-10-14 por **Paul Gibby**) — remove hard-coded stats
* `4ebd3d36c` (2026-10-14 por **Paul Gibby**) — Merge branch 'main' into huxley
* `dcadc6d75` (2026-10-14 por **Paul Gibby**) — OBK generated pull
* `b18e2ee9c` (2026-10-14 por **Paul Gibby**) — start work on huxley
* `ebd1ab0b1` (2026-10-13 por **Paul Gibby**) — fix veil checking
* `b35b81a61` (2026-10-13 por **Paul Gibby**) — Adding the OBK heroes (other than huxley)
* `1f8450dc5` (2026-10-13 por **PvtVoid**) — Fix damage threatened + sense weakness
* `acbd317d0` (2026-10-13 por **PvtVoid**) — Add gems to Fealty and Scuttle Toes
* `59d6ae452` (2026-10-13 por **PvtVoid**) — Update Gauntlet of Sword context
* `22a6c44b6` (2026-10-12 por **Paul Gibby**) — don't let art of the dragon scale blow up compass
* `26f0f6d8a` (2026-10-12 por **Paul Gibby**) — update context message for gauntlet of sword and sorcery trigger
* `1ad866a4c` (2026-10-11 por **Paul Gibby**) — refactor grandeur of valahai
* `36b9cf90c` (2026-10-11 por **Paul Gibby**) — fix melded consign not going to graveyard
* `15f5eac51` (2026-10-11 por **Paul Gibby**) — fix issue
* `7577e0784` (2026-10-11 por **Paul Gibby**) — remove incorrect alt art for flourish blue
* `531892350` (2026-10-11 por **Paul Gibby**) — refactor double trouble
* `0d16e6871` (2026-10-09 por **PvtVoid**) — All to click pass to pay 0 on Blizzard
* `410519c87` (2026-10-09 por **Paul Gibby**) — fix clash of bravado destroying own aura
* `8fc1218f0` (2026-10-09 por **Paul Gibby**) — update viziertronic to use DrawAndPutBack
* `04788b5d7` (2026-10-09 por **Paul Gibby**) — fix DrawAndPutBack with new hand automation
* `653047655` (2026-10-09 por **PvtVoid**) — Fix companion "C" showing as "Char" for display in mastery main page
* `0be3fb4b4` (2026-10-08 por **Paul Gibby**) — refactor boulder trap
* `38e5ab7e6` (2026-10-08 por **Paul Gibby**) — refactor under the trap door
* `b4b497b82` (2026-10-08 por **PvtVoid**) — Sink Below Alt Art
* `fc16434b4` (2026-10-08 por **OotTheMonk**) — Revert "Merge pull request #1428 from Talishar/Game-log-in-memory"
* `cfcc210ea` (2026-10-08 por **OotTheMonk**) — Revert "More aggressive log truncation"
* `4225a95dc` (2026-10-08 por **Paul Gibby**) — Revert "Store undo snapshots in memory"
* `7829292ba` (2026-10-08 por **OotTheMonk**) — More aggressive log truncation
* `289b5a2e3` (2026-10-08 por **OotTheMonk**) — Store undo snapshots in memory
* `87c3755b9` (2026-10-07 por **Paul Gibby**) — fix prolonged illness tracking multiple diseases

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `AI/BotCardFacts.php`
- `AI/BotDefense.php`
- `AI/BotLogic.php`
- `AI/BotModel.php`
- `AI/EncounterAI.php`
- `AI/PlayerMacros.php`
- `APIs/APIParseGamefile.php`
- `APIs/AddFavoriteDeck.php`
- `APIs/BlockReports.php`
- `APIs/BlockedUsersAPI.php`
- `APIs/ChooseFirstPlayer.php`
- `APIs/CreateGame.php`
- `APIs/CreatePuzzleGame.php`
- `APIs/CreateReplayGame.php`
- `APIs/CreateSharedReplayGame.php`
- `APIs/CreateSnapshotGame.php`
- `APIs/DeleteDeckAPI.php`
- `APIs/DeletePlayerReport.php`
- `APIs/FindMatch.php`
- `APIs/GetDailyPuzzle.php`
- *(e mais 258 arquivos...)*

</details>

#### Talishar Frontend
- **Transição de Versão**: `ffc19dd90` (2026-10-07) ➔ `babc0b297` (2026-11-18)
- **Novos commits incorporados**: 320
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Frontend Vite recompilado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `babc0b2` (2026-11-18 por **PvtVoid**) — Merge pull request #910 from Pgibby8/main
* `33eb301` (2026-11-17 por **Paul Gibby**) — convert backend counter numbers to ints
* `739cb9a` (2026-11-17 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Pgibby8/Talishar-FE into main
* `9576355` (2026-11-17 por **PvtVoid**) — Add a disable effect arrival setting
* `8dc9cfc` (2026-11-17 por **PvtVoid**) — Few minors updates to FE
* `3ac9ba6` (2026-11-17 por **PvtVoid**) — Add lots of missing translations to the website
* `d8e9710` (2026-11-17 por **PvtVoid**) — Double-click guards
* `fac72b2` (2026-11-17 por **PvtVoid**) — Fix some error toasts
* `8b04f68` (2026-11-17 por **PvtVoid**) — Fix inventory pop up not getting foreign cards images
* `06dfd9c` (2026-11-17 por **PvtVoid**) — Clean-up
* `5642b36` (2026-11-17 por **PvtVoid**) — Mod buttons can’t be clicked twice
* `7de258f` (2026-11-17 por **PvtVoid**) — No more /playmats/undefined.webp request
* `d55699d` (2026-11-17 por **PvtVoid**) — Fix lobby toast messages not appearing
* `1cb3dbe` (2026-11-16 por **PvtVoid**) — Update snapshot starting game logic and copy style
* `408fd37` (2026-11-16 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Pgibby8/Talishar-FE into main
* `52be3ab` (2026-11-16 por **PvtVoid**) — Make player report privates
* `78e0074` (2026-11-15 por **Evgeny**) — Draw equipment and weapon values as the card's printed corner
* `1ca2ba6` (2026-11-15 por **Evgeny**) — Show block and attack chips on mobile equipment and weapons
* `355272e` (2026-11-15 por **PvtVoid**) — Update sortPopupCards.ts
* `51671f4` (2026-11-15 por **PvtVoid**) — Show card name instead of slug in My Decks
* `158c4c3` (2026-11-14 por **Evgeny**) — Mock the find-match hooks in the Quick Join loading test
* `fcb217a` (2026-11-14 por **Evgeny**) — Give match history its own tab next to Replays
* `0720f6b` (2026-11-14 por **PvtVoid**) — Update Quick Join panel queue section style and placement
* `009a77e` (2026-11-14 por **PvtVoid**) — Another update to the queue
* `10b2b65` (2026-11-14 por **Paul Gibby**) — Merge branch 'Talishar:main' into main
* `8431915` (2026-11-14 por **PvtVoid**) — Some queue updates
* `ee21463` (2026-11-14 por **PvtVoid**) — Add queue and rework create games
* `7adac60` (2026-11-14 por **Evgeny**) — Show only the date in match history rows
* `9ca21cc` (2026-11-14 por **Evgeny**) — Show the last 20 matches on the profile page
* `407ee5e` (2026-11-14 por **PvtVoid**) — Prevent sending double results at end game and ask for undo after game is done
* `0d2bf1c` (2026-11-14 por **PvtVoid**) — Preconnect hints and stale build reload
* `7e6b285` (2026-11-13 por **Evgeny**) — Remove the Eye of Ophidia hit preview
* `37c7fbf` (2026-11-13 por **PvtVoid**) — Add accessibility aria-label
* `250116f` (2026-11-13 por **PvtVoid**) — Clean-up unused imports in the FE
* `008069c` (2026-11-12 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar-FE
* `ae76f9f` (2026-11-12 por **PvtVoid**) — Show double arsenal when someone has new horizon like on playmat
* `10126c0` (2026-11-12 por **PvtVoid**) — Show double arsenal when someone has new horizon like on playmat
* `b472424` (2026-11-12 por **Evgeny**) — Show the Eye of Ophidia preview only while hovering or holding it
* `0430892` (2026-11-11 por **PvtVoid**) — Merge pull request #904 from Blighting/feat/eye-of-ophidia
* `4ab4ca4` (2026-11-11 por **Evgeny**) — Rename the hit preview eye to Eye of Ophidia and shorten its tooltip
* `6346c0e` (2026-11-11 por **PvtVoid**) — Don't show numbers on auras that are equal
* `25f1d99` (2026-11-11 por **PvtVoid**) — Merge pull request #903 from Blighting/fix/eye-hover-jump
* `afb4c40` (2026-11-11 por **Evgeny**) — Keep the hit preview eye in place on hover
* `1f75c17` (2026-11-11 por **PvtVoid**) — Merge pull request #902 from Blighting/feat/hit-preview-eye
* `41ce35e` (2026-11-11 por **Evgeny**) — Add the hit preview eye
* `31788d7` (2026-11-11 por **PvtVoid**) — Update cards created tab in stats
* `4132534` (2026-11-11 por **PvtVoid**) — Update EffectArrivals.tsx
* `fcc6bd7` (2026-11-11 por **PvtVoid**) — Improve mobile animation on EffectArrival
* `8ab0147` (2026-11-10 por **PvtVoid**) — Keep last 3 games saved and compressed for user to replay/save them later
* `29c936e` (2026-11-10 por **PvtVoid**) — Fix some icons in replay page
* `8630309` (2026-11-10 por **PvtVoid**) — Fix button on mobile going yellow on hover after being turned on/off
* `3402167` (2026-11-10 por **PvtVoid**) — Update EffectArrivals.tsx
* `e225258` (2026-11-10 por **PvtVoid**) — Try to prevent double pass on lag
* `bf5cd92` (2026-11-10 por **PvtVoid**) — Update GameLogMessages.tsx
* `adf2150` (2026-11-10 por **PvtVoid**) — Log damage prevented by Frailty
* `a38753a` (2026-11-10 por **PvtVoid**) — Turn of effect arrivals on mobile with the settings to reduce motion
* `0c08810` (2026-11-10 por **PvtVoid**) — Add animation on mobile for effects being played
* `c6fa952` (2026-11-10 por **PvtVoid**) — Fanned hand by default
* `e27ccb3` (2026-11-10 por **Eugene**) — Turn the fanned hand on by default on PC with a one-time tip (#888)
* `0994e73` (2026-11-10 por **Eugene**) — Put HP left of PASS in phone portrait and show the inactivity warning above the fanned hand (#900)
* `83a0f7f` (2026-11-10 por **PvtVoid**) — Allow users to change deck in a rematch
* `6100c9d` (2026-11-10 por **Eugene**) — Revert "Update GridBoard.module.css" (#901)
* `972669e` (2026-11-10 por **PvtVoid**) — Update GridBoard.module.css
* `e953d58` (2026-11-10 por **PvtVoid**) — Update "offer a draw option"
* `ec0e2ab` (2026-11-10 por **PvtVoid**) — Add disease stats
* `9605421` (2026-11-09 por **Evgeny**) — Pad the effect icons inside the board cells
* `91728c1` (2026-11-09 por **Evgeny**) — Compact phone portrait layout with the fanned hand
* `4132438` (2026-11-08 por **Paul Gibby**) — fix branch of the database
* `9b821c0` (2026-11-07 por **Paul Gibby**) — Merge branch 'main' into main
* `e2f5d37` (2026-11-07 por **Paul Gibby**) — fix branch of the database
* `834888d` (2026-11-07 por **Paul Gibby**) — update cardlist (#897)
* `7980a5b` (2026-11-07 por **Paul Gibby**) — update cardlist
* `4835f74` (2026-11-04 por **PvtVoid**) — Update robots.txt and sitemap.xml
* `04f6268` (2026-11-04 por **PvtVoid**) — Remove spectating requirements
* `e88b760` (2026-11-04 por **PvtVoid**) — Use /spectate/ for spectating games
* `50ea70b` (2026-11-04 por **PvtVoid**) — Start RKO image from the left instead of center
* `fbeac92` (2026-11-04 por **PvtVoid**) — /spectate
* `29852c1` (2026-11-04 por **PvtVoid**) — Add notes to replays and snapshots
* `7b19cdb` (2026-11-04 por **PvtVoid**) — Update GameHealth
* `f21890f` (2026-11-04 por **PvtVoid**) — Update PlayerReports.tsx
* `ff94496` (2026-11-04 por **PvtVoid**) — Merge pull request #896 from Blighting/fix/fan-landscape-spectator-name
* `651dda5` (2026-11-04 por **PvtVoid**) — New options: disable shortcut + Hide Log Noise and browser notifications when away (opt-in)
* `7bd0634` (2026-11-04 por **Evgeny**) — Fix the spectator's top name position in fanned hand landscape
* `b265ebd` (2026-11-04 por **PvtVoid**) — Volume and Sounds settings
* `47fd3fb` (2026-11-04 por **PvtVoid**) — Fix playmat showing when accessibility option is on
* `d96072c` (2026-11-04 por **PvtVoid**) — More accessibility setting options
* `1e3f691` (2026-11-03 por **PvtVoid**) — Changes to frontpage, remove ads, language selector update and sign in out of the menu
* `7d2dc49` (2026-11-03 por **PvtVoid**) — Merge pull request #895 from Pgibby8/main
* `9aa28dc` (2026-11-03 por **Paul Gibby**) — add gems to guardians
* `d6a9c56` (2026-11-03 por **PvtVoid**) — Collapse ad slots when unfilled
* `48aea41` (2026-11-03 por **PvtVoid**) — Merge pull request #894 from Blighting/feat/fan-landscape-opp-hand-right
* `5ab4a53` (2026-11-03 por **Evgeny**) — Move the opponent's hand right of their arsenal and draw effects over names in phone landscape
* `350c476` (2026-11-03 por **PvtVoid**) — Clear some border-radius and update game description heroes choices based on format
* `bb74a32` (2026-11-03 por **PvtVoid**) — Remove all useless puzzle code
* `891d636` (2026-11-03 por **PvtVoid**) — More mastery frame/border update
* `e0e0030` (2026-11-03 por **PvtVoid**) — Center sword and health icons
* `023f935` (2026-11-03 por **PvtVoid**) — Color picker accessibility setting
* `b0713d1` (2026-11-02 por **PvtVoid**) — Update mastery digit on mobile
* `cc9793f` (2026-11-02 por **PvtVoid**) — Add mastery level digit to portraits/player names
* `b2c8f8e` (2026-11-02 por **PvtVoid**) — Refactor for backend
* `e11a3f9` (2026-11-02 por **PvtVoid**) — Update translation.json
* `b07e08c` (2026-11-02 por **PvtVoid**) — GameHealthReport
* `c290fd1` (2026-11-02 por **PvtVoid**) — Another gamelist small visual issue
* `53835f9` (2026-11-02 por **PvtVoid**) — Update PassTurnDisplay.tsx
* `620d25a` (2026-11-02 por **PvtVoid**) — Remove hardcoded ootthemonk for bazaar
* `687ba12` (2026-11-02 por **PvtVoid**) — Update index.tsx
* `259f88f` (2026-11-02 por **PvtVoid**) — Fix inProgressGame visual issue
* `64adb46` (2026-11-02 por **PvtVoid**) — Update piles condition if 1 pile
* `fe5a895` (2026-11-02 por **PvtVoid**) — Update gameFilter and health icon removed
* `c353a1a` (2026-11-02 por **PvtVoid**) — Fix minor visual bug when deleting the selected favorite deck in QuickJoin
* `3f48c8a` (2026-11-02 por **PvtVoid**) — Fix Min/Mad mastery + update spectator list with filters, turn and life
* `de07e31` (2026-11-02 por **PvtVoid**) — Standardize and carry more information about card in the player prompt for easier recognizing which one to choose
* `3af81b5` (2026-11-02 por **PvtVoid**) — Add Graven Call in discard a gem
* `3aa03cf` (2026-11-02 por **PvtVoid**) — Remove subtype highlights for allies, now with piles it's redundant
* `cd13bae` (2026-11-02 por **PvtVoid**) — Update zones with quick switch to banish and better sorting to replicate IRL zones
* `3d5c67a` (2026-11-02 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar-FE
* `1a5cb77` (2026-11-02 por **PvtVoid**) — Update ManualPanel style
* `06dfc88` (2026-11-02 por **PvtVoid**) — Merge pull request #893 from Pgibby8/main
* `d362624` (2026-11-01 por **Paul Gibby**) — Merge branch 'Talishar:main' into main
* `8887b90` (2026-11-01 por **Paul Gibby**) — add mortimer precon
* `7e549de` (2026-11-02 por **PvtVoid**) — Add "Hide hand from friends" settings and an "open hand" option for private games
* `7a7c924` (2026-11-02 por **PvtVoid**) — Allow users to remove one blocking card at a time
* `bb5ba34` (2026-11-02 por **PvtVoid**) — Add a "Offer Draw" button for stalemate or "Claim Draw" if someone disconnected
* `28b3403` (2026-11-01 por **PvtVoid**) — Allow sorting on the mod page and fix css a bit
* `41ec5cc` (2026-11-01 por **PvtVoid**) — Improve moderation window for reports and warnings indicator
* `62890ba` (2026-11-01 por **PvtVoid**) — Try to improve puzzles solver logic
* `3d82ddb` (2026-11-01 por **PvtVoid**) — Some mastery updates
* `8b2fc2c` (2026-11-01 por **PvtVoid**) — Update LoadReplay.tsx
* `4ea2d69` (2026-11-01 por **PvtVoid**) — Remove Replays beta disclaimer
* `669029e` (2026-11-01 por **PvtVoid**) — Update Replay/Mastery pages + remove ads rails
* `e0027da` (2026-11-01 por **PvtVoid**) — Fixx issue with ads and typing in chat
* `51337c0` (2026-10-31 por **Eugene**) — Fix the phone lobby not scrolling for EU players without a stuck pop-up on old browsers (#892)
* `81bfcd8` (2026-10-30 por **PvtVoid**) — Revert "Fix the phone lobby not scrolling for EU players (#891)"
* `e2ec137` (2026-10-30 por **PvtVoid**) — Last fix for shared replays
* `4567cac` (2026-10-30 por **PvtVoid**) — Update shared.ts
* `4a1843e` (2026-10-30 por **PvtVoid**) — Fix shared replay image
* `d819fe7` (2026-10-30 por **PvtVoid**) — Show friend name properly in featured match
* `bd8c960` (2026-10-30 por **PvtVoid**) — Try to make the replay shared link interesting
* `3adc9b8` (2026-10-30 por **PvtVoid**) — Update border color to orange
* `fbd028c` (2026-10-30 por **Eugene**) — Fix the phone lobby not scrolling for EU players (#891)
* `202f1c5` (2026-10-30 por **PvtVoid**) — Performance Lobby + Deck.tsx
* `e0fb235` (2026-10-30 por **PvtVoid**) — Frontend performance improvements
* `73221e6` (2026-10-29 por **PvtVoid**) — Update end game summary
* `3eb6b4c` (2026-10-29 por **Eugene**) — Add an auto landscape setting for mobile (#890)
* `9e83b00` (2026-10-29 por **PvtVoid**) — Update RightColumn.module.css
* `9a6b5e2` (2026-10-29 por **Paul Gibby**) — Merge branch 'Talishar:main' into main
* `1c3095e` (2026-10-29 por **Paul Gibby**) — Add cardback for WeTakeCandy team (#889)
* `8cf3211` (2026-10-29 por **Paul Gibby**) — add WeTakeCandyTeam
* `b487d10` (2026-10-29 por **Paul Gibby**) — Merge branch 'Talishar:main' into main
* `4a89b5f` (2026-10-29 por **PvtVoid**) — Update useStackedZone.ts
* `a8006e5` (2026-10-29 por **PvtVoid**) — Update counters style, remove yellow buttons and fix drag + hover
* `7fef18b` (2026-10-29 por **PvtVoid**) — Show scrollbar on matchups in lobby if there is one
* `8deb828` (2026-10-29 por **Eugene**) — Stop continuing tokens past the hero in phone fanned landscape (#887)
* `8795a21` (2026-10-29 por **Eugene**) — Start tokens at the hero and continue them to PASS in phone fanned landscape (#883)
* `b8c8ba5` (2026-10-29 por **Eugene**) — Put the end-game hero mastery on one line in phone landscape (#886)
* `3714339` (2026-10-29 por **Eugene**) — Switch phone landscape matchups to 2 columns when names don't fit (#885)
* `9682f5b` (2026-10-29 por **PvtVoid**) — Merge pull request #884 from Blighting/feat/landscape-menu-snackbar
* `dc5ec41` (2026-10-29 por **Evgeny**) — Show quick join errors as a toast in mobile landscape
* `e4e0e1f` (2026-10-28 por **PvtVoid**) — Add implicit value toggle (for ally damage for example)
* `0a8b453` (2026-10-28 por **PvtVoid**) — Match mobile and desktop chat colors
* `0c4132c` (2026-10-28 por **PvtVoid**) — Make sorting by default a setting
* `02162dd` (2026-10-28 por **Eugene**) — Put your bottom row flush with the screen bottom in phone fanned landscape (#882)
* `971f6b2` (2026-10-28 por **Eugene**) — Open the mobile chat at the newest messages (#881)
* `fc6ec49` (2026-10-28 por **Eugene**) — Keep the opponent's hand off their arsenal and even out the phone landscape board (#880)
* `e9d7d2c` (2026-10-27 por **Eugene**) — Stop Chrome's Touch to Search pop-up in phone fanned landscape (#879)
* `cc7de96` (2026-10-27 por **Evgeny**) — Even out the combat chain spacing in phone fanned landscape
* `7cd84f0` (2026-10-26 por **PvtVoid**) — Bash and Blood CB
* `8ec4ae9` (2026-10-26 por **PvtVoid**) — Improve clarity on why you can't spectate
* `8d9b1c7` (2026-10-26 por **Eugene**) — Use the PC layout when Edge reports a mouse as touch (#877)
* `e835569` (2026-10-26 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Pgibby8/Talishar-FE into main
* `b0c624c` (2026-10-26 por **PvtVoid**) — Zone sorted by default
* `90e54d1` (2026-10-25 por **Eugene**) — Add a setting to force the phone or tablet landscape layout (#875)
* `fe21a13` (2026-10-25 por **Evgeny**) — Open the end-game summary where the show statistics button was
* `887e052` (2026-10-25 por **Evgeny**) — Keep the end-game show statistics button where the hide button was
* `8d84056` (2026-10-25 por **Eugene**) — Skip the fanned hand's pitch hover while the opponent pays (#872)
* `7ccbeb3` (2026-10-25 por **Evgeny**) — Skip auto-fullscreen when the screen is taller than wide
* `5a36720` (2026-10-25 por **Evgeny**) — Keep the fanned hand in replays and for spectators
* `cd2fe27` (2026-10-24 por **PvtVoid**) — Normalize key touch
* `c754645` (2026-10-24 por **PvtVoid**) — Update some views and sizes on the frontend
* `a08620b` (2026-10-24 por **PvtVoid**) — Fix card portal going off screen sometimes
* `ed089b8` (2026-10-23 por **PvtVoid**) — Lock spectating behind some requirements
* `ebfdb47` (2026-10-23 por **PvtVoid**) — Merge pull request #869 from Blighting/feat/fan-landscape-small-event-cards
* `4c48f40` (2026-10-23 por **Evgeny**) — Shrink the phone landscape movement pop-up label
* `208f9aa` (2026-10-23 por **Evgeny**) — Tighten the padding around phone landscape movement pop-ups
* `ccf9ce7` (2026-10-23 por **Evgeny**) — Make reveal, discard, banish and soul pop-ups equipment-sized in phone landscape
* `982081e` (2026-10-23 por **PvtVoid**) — Merge pull request #868 from Blighting/feat/fanned-hand-mobile-default
* `70e0347` (2026-10-23 por **Evgeny**) — Turn the fanned hand on by default on mobile
* `0cabebe` (2026-10-23 por **PvtVoid**) — Merge pull request #867 from Blighting/feat/landscape-tip
* `4ef5a75` (2026-10-23 por **Evgeny**) — Show a one-time landscape layout tip on mobile
* `28038ab` (2026-10-23 por **Eugene**) — Keep the lobby and menus clear of the camera in fullscreen landscape (#866)
* `ed8ef58` (2026-10-23 por **Eugene**) — Show your own name in phone landscape with the fanned hand (#865)
* `9448915` (2026-10-23 por **Eugene**) — Split the fanned hand setting into separate mobile and PC toggles (#864)
* `d41d8dc` (2026-10-23 por **Eugene**) — Add a Landscape item to the in-game phone menu (#863)
* `1ee5422` (2026-10-22 por **PvtVoid**) — Allow mods to delete wrong reports
* `8d495c1` (2026-10-22 por **Eugene**) — Keep the camera cutout strip black in phone landscape with the fanned hand (#862)
* `2c2a4df` (2026-10-22 por **Eugene**) — Show bigger cards and a one-row header in pile windows on phones in landscape (#861)
* `e4230bf` (2026-10-22 por **PvtVoid**) — Update DeckPeekCard.tsx
* `20c40a3` (2026-10-22 por **Eugene**) — Fill the gray gaps around the board on phones with the playmats (#860)
* `96ad9d1` (2026-10-21 por **Eugene**) — Add a Mute sounds checkbox to the replay panel (#859)
* `44a55c0` (2026-10-21 por **Eugene**) — Match the phone landscape chain padding, hide the hand under pile windows, slim PASS and HP and skip auto-fullscreen on iPhone and iPad (#858)
* `b269dc7` (2026-10-20 por **Paul Gibby**) — Merge branch 'Talishar:main' into main
* `a1aee77` (2026-10-20 por **PvtVoid**) — Update ConfirmModal.module.css
* `f2cd013` (2026-10-20 por **PvtVoid**) — Add block users moderation tool + Decline chat after acception
* `78501cb` (2026-10-20 por **Eugene**) — Calm the PC fanned hand on fast sweeps and put its toggle first in Interface settings (#857)
* `1fca278` (2026-10-19 por **PvtVoid**) — Merge pull request #856 from Blighting/feat/fan-hand-smooth-scrub
* `bfe68f5` (2026-10-19 por **Evgeny**) — Spread the PC fanned hand around the hovered card and slow down card switches
* `fda5c2d` (2026-10-19 por **PvtVoid**) — Add to profile the 1 number when having an invite
* `3c1386f` (2026-10-19 por **PvtVoid**) — Merge pull request #855 from Blighting/fix/fan-fullscreen-stale-height
* `789e9b0` (2026-10-19 por **Evgeny**) — Keep the phone landscape board on screen when Chrome reports a stale viewport height
* `0b7f38d` (2026-10-19 por **PvtVoid**) — Merge pull request #854 from Blighting/feat/tablet-pc-hand
* `fc5e3a6` (2026-10-18 por **Evgeny**) — Use the PC fanned hand instead of the docked hand on tablets and foldables
* `e9abe82` (2026-10-18 por **Evgeny**) — Let tablet deck and equipment fill the height again and keep foldables at 1.2 times the board card
* `46391e6` (2026-10-18 por **Eugene**) — Fill tablet screens with the fanned-hand landscape board (#853)
* `b9961ff` (2026-10-18 por **Eugene**) — Keep the phone landscape board still when the chat keyboard opens (#852)
* `6ab8506` (2026-10-18 por **Eugene**) — Pause a hidden spectator tab's game stream after 10 seconds (#851)
* `441ba55` (2026-10-17 por **Eugene**) — Show the card preview on right-click in the PC fanned hand instead of rotating (#850)
* `95a5b5e` (2026-10-17 por **Eugene**) — Start the phone landscape chain just above your hero row (#849)
* `fdbc7a0` (2026-10-17 por **Eugene**) — Even out the chain's visible top and bottom gaps and lift your arsenal off the screen edge (#848)
* `7b54792` (2026-10-17 por **Eugene**) — Compact the phone landscape end-game stats and show your full arsenal card (#847)
* `622a28a` (2026-10-17 por **Eugene**) — Make the phone landscape board symmetric and tidy the chain and end-game toggles (#845)
* `db539b5` (2026-10-17 por **Paul Gibby**) — possibly fix rejected opts (#846)
* `ce88563` (2026-10-17 por **Paul Gibby**) — allow for spacebar trigger ordering submission
* `7d58b0f` (2026-10-17 por **Paul Gibby**) — possibly fix rejected opts
* `295c5f6` (2026-10-17 por **Eugene**) — Show the Settings menu as a bigger window on phones in landscape (#844)
* `8955fa6` (2026-10-17 por **Evgeny**) — Fit the Settings menu on phones in landscape
* `281c3ae` (2026-10-17 por **PvtVoid**) — Merge pull request #842 from Blighting/feat/lobby-landscape-hero-panel
* `aba3c37` (2026-10-17 por **Evgeny**) — Fit the end-game summary on phones in landscape
* `cf88955` (2026-10-17 por **PvtVoid**) — Update useAdScript.ts
* `25bc006` (2026-10-17 por **PvtVoid**) — Fix opt
* `7d56608` (2026-10-16 por **Evgeny**) — Keep the fanned hand open when tapping the WAIT box in landscape
* `f8c46e1` (2026-10-16 por **Evgeny**) — Fit the home game list and create panel on phones in landscape
* `e492390` (2026-10-16 por **Evgeny**) — Show the rust counter ad full screen on phones in landscape
* `122764f` (2026-10-16 por **Evgeny**) — Match the fanned hand's hover lift and re-layout to Legends of Runeterra
* `ccaf2f2` (2026-10-16 por **Evgeny**) — Slow the fanned hand animations by 40 ms
* `7685bc8` (2026-10-16 por **Evgeny**) — Show the lobby heroes in a side panel on phones in landscape
* `00c87e6` (2026-10-15 por **PvtVoid**) — Merge pull request #841 from Blighting/feat/lobby-taller-hero
* `e5d1802` (2026-10-15 por **Evgeny**) — Make the lobby hero banners and their equipment taller on phones in landscape
* `f9324d2` (2026-10-15 por **PvtVoid**) — Add heroes to the Hero List
* `2df16ca` (2026-10-15 por **PvtVoid**) — Merge pull request #840 from Blighting/feat/lobby-phone-landscape
* `524ee3d` (2026-10-15 por **PvtVoid**) — Merge pull request #839 from Blighting/feat/fan-landscape-prompt-on-top
* `db04e62` (2026-10-15 por **Evgeny**) — Fit the pre-game lobby on phones in landscape
* `d1821ec` (2026-10-15 por **Evgeny**) — Show spectator names beside the rail in mobile landscape
* `55ac217` (2026-10-15 por **Evgeny**) — Keep the chain prompt in the top bar in mobile landscape
* `29991d3` (2026-10-15 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar-FE
* `f9ae2ab` (2026-10-15 por **PvtVoid**) — Fix sorted toggle not keeping it's state when a zone is open/closed
* `7585c3a` (2026-10-15 por **PvtVoid**) — Merge pull request #838 from Blighting/feat/fan-landscape-tap-fixes
* `fe3b127` (2026-10-15 por **Evgeny**) — Arsenal a lone card with one tap in mobile landscape
* `57fed81` (2026-10-15 por **Evgeny**) — Show the whole glow of blocking cards in mobile landscape
* `d2463be` (2026-10-15 por **Evgeny**) — Go fullscreen on every tap in mobile landscape unless turned off in the menu
* `4a3f227` (2026-10-15 por **PvtVoid**) — Merge pull request #837 from Blighting/feat/fan-landscape-solid-pass
* `51ad015` (2026-10-15 por **Evgeny**) — Make the waiting Pass box solid like on PC in mobile landscape
* `157f9d5` (2026-10-15 por **PvtVoid**) — Merge pull request #836 from Blighting/feat/fan-landscape-hide-hand-arrow
* `89ecf2b` (2026-10-15 por **Evgeny**) — Match the PC gap between the attack and its blocks in mobile landscape
* `c36c231` (2026-10-15 por **Evgeny**) — Size the opponent's hero and weapons like yours in mobile landscape
* `fcad008` (2026-10-15 por **Evgeny**) — Put the second arsenal card on the left in mobile landscape
* `91a5188` (2026-10-15 por **Evgeny**) — Bring back the hide-hand arrow in mobile landscape with the fanned hand
* `e2bb40b` (2026-10-14 por **PvtVoid**) — Merge pull request #835 from Blighting/feat/fan-landscape-auto-fullscreen
* `c4a77b8` (2026-10-14 por **Evgeny**) — Go fullscreen on the first tap in mobile landscape with the fanned hand
* `ec7dc89` (2026-10-14 por **PvtVoid**) — Veil icon
* `7e9b96f` (2026-10-14 por **PvtVoid**) — Don't show manual mode panel to future games while being a spectator
* `3717b55` (2026-10-14 por **PvtVoid**) — Merge pull request #834 from Blighting/feat/fan-landscape-hand-dock
* `89c982e` (2026-10-14 por **Evgeny**) — Keep the combat chain's prompt clear of the hand in mobile landscape
* `4610c53` (2026-10-14 por **Evgeny**) — Dock the hand small in mobile landscape and open it big on tap
* `f946232` (2026-10-13 por **PvtVoid**) — Merge pull request #833 from Blighting/fix/fan-meld-card-face
* `a786302` (2026-10-13 por **Evgeny**) — Show meld cards like normal cards in the fanned hand
* `6fb2112` (2026-10-13 por **Evgeny**) — Swap the Pass button and the HP and action points column in mobile landscape
* `42b087c` (2026-10-13 por **PvtVoid**) — Merge pull request #831 from Blighting/fix/fan-landscape-tokens-opponent-hero
* `b074e63` (2026-10-13 por **Evgeny**) — Size tokens like equipment and bring the opponent's hero toward the middle in mobile landscape
* `5b8a446` (2026-10-13 por **PvtVoid**) — Merge pull request #830 from Blighting/fix/fan-landscape-flat-pass
* `ae3c722` (2026-10-13 por **Evgeny**) — Merge remote-tracking branch 'origin/main' into fix/fan-landscape-flat-pass
* `d3b0a37` (2026-10-13 por **Evgeny**) — Drop the potion behind the action points count in mobile landscape
* `54fed34` (2026-10-13 por **Evgeny**) — Make the action points box match the HP boxes in mobile landscape
* `ab271cc` (2026-10-13 por **Evgeny**) — Flatten the Pass button and shrink the action points potion in mobile landscape
* `39afc28` (2026-10-13 por **PvtVoid**) — Merge pull request #829 from Blighting/fix/fan-landscape-bigger-hp
* `432780d` (2026-10-13 por **Evgeny**) — Size the HP numbers to their boxes in mobile landscape
* `1c978ed` (2026-10-13 por **PvtVoid**) — Merge pull request #828 from Blighting/fix/fan-landscape-ap-full-width
* `e9e22bd` (2026-10-13 por **Evgeny**) — Stretch the action points counter to the full width of the HP column in mobile landscape
* `acfd4f4` (2026-10-13 por **PvtVoid**) — Merge pull request #827 from Blighting/fix/fan-landscape-popups-and-pass
* `20b307e` (2026-10-13 por **Evgeny**) — Line up the combat chain's power row with the attacking card in mobile landscape
* `7693c96` (2026-10-13 por **Evgeny**) — Keep at least 4 px around effects and tokens in mobile landscape
* `29817ae` (2026-10-13 por **Evgeny**) — Square the card icons and move effects and tokens beside the equipment in mobile landscape
* `eeb282d` (2026-10-13 por **PvtVoid**) — Allow scrolling in tooltips
* `741b38a` (2026-10-13 por **PvtVoid**) — Fix DFC issue on mobile
* `d69c964` (2026-10-13 por **PvtVoid**) — Update CardListZone.tsx
* `9b61630` (2026-10-12 por **Evgeny**) — Move the mobile landscape buttons into a left rail and rebuild the board around it
* `9258a6e` (2026-10-12 por **Evgeny**) — Show hero-sized cards in input popups in mobile landscape
* `7be1815` (2026-10-12 por **Evgeny**) — Round the Pass button and drop the turn widget frame in mobile landscape
* `90645eb` (2026-10-12 por **PvtVoid**) — Merge pull request #826 from Blighting/feat/fan-landscape-hp-pass-chain
* `3567e63` (2026-10-12 por **Evgeny**) — Move HP next to a bigger Pass and widen the combat chain in mobile landscape
* `2e719bb` (2026-10-12 por **Evgeny**) — Lift the hovered card like Legends of Runeterra in mobile portrait and landscape
* `ea3c097` (2026-10-12 por **Eugene**) — Polish the mobile landscape board for the fanned hand (#824)
* `cb9e5bc` (2026-10-12 por **Eugene**) — Make mobile fanned hand taps reliable and adapt it to landscape (#823)
* `f14e91e` (2026-10-11 por **Evgeny**) — Lift the hovered card higher and flatten the fanned hand more on mobile
* `5253be2` (2026-10-11 por **Eugene**) — Lift the hovered card and flatten the fanned hand on mobile (#821)
* `6a371c5` (2026-10-10 por **Evgeny**) — Shorten the mobile play pull and stop the tap flick in the fanned hand
* `25dd962` (2026-10-10 por **Evgeny**) — Drop the mouse hover a little earlier in the fanned hand
* `ab4913a` (2026-10-10 por **Evgeny**) — Let a picked-up fanned card be reordered on mobile
* `4758290` (2026-10-10 por **Evgeny**) — Hover fanned hand cards by sliding a finger on mobile
* `a43730a` (2026-10-09 por **PvtVoid**) — Merge pull request #818 from Blighting/fix/fan-unplayable-no-dim
* `81b5062` (2026-10-09 por **Evgeny**) — Keep fanned hand cards full size in large hands
* `a0ed179` (2026-10-09 por **Evgeny**) — Stop dimming unplayable cards in the fanned hand
* `11739c4` (2026-10-09 por **PvtVoid**) — Merge pull request #817 from Blighting/feat/fan-hover-lor-sink
* `a2fceef` (2026-10-09 por **PvtVoid**) — Fix companion "C" showing as "Char" for display in mastery main page
* `e51de87` (2026-10-09 por **Evgeny**) — Shorten the fanned card sink to 0.23 s
* `c7ce8dc` (2026-10-09 por **Evgeny**) — Sink unhovered fanned cards back like Legends of Runeterra
* `b31f51e` (2026-10-09 por **PvtVoid**) — Merge pull request #816 from Blighting/fix/fan-rest-card-sharpness
* `0fa908f` (2026-10-08 por **Evgeny**) — Drop the sharpen filter from resting fanned cards
* `84a508c` (2026-10-08 por **Evgeny**) — Sharpen resting cards in the fanned hand
* `d804b66` (2026-10-08 por **Evgeny**) — Dim unplayable cards in the fanned hand less
* `1b89825` (2026-10-08 por **Evgeny**) — Keep resting cards in the fanned hand sharp
* `e49d724` (2026-10-08 por **PvtVoid**) — Merge pull request #815 from Blighting/fix/fan-hover-flush-smooth
* `7dc2537` (2026-10-08 por **Evgeny**) — Fix the fanned hand hover on phones
* `b267d12` (2026-10-08 por **Evgeny**) — Make the fanned hand hover flush and smooth like MTG Arena
* `a24fb26` (2026-10-08 por **PvtVoid**) — Merge pull request #814 from Blighting/feat/fan-arena-hover-drag
* `5fd7dcf` (2026-10-08 por **Evgeny**) — Match Hearthstone's hover timing in the fanned hand
* `e36c8a8` (2026-10-08 por **Evgeny**) — Make the fanned hand hover and drag like MTG Arena
* `ad50f4c` (2026-10-08 por **PvtVoid**) — Merge pull request #813 from Blighting/fix/fan-hover-expand-on-pause
* `99a2309` (2026-10-08 por **Evgeny**) — Use a test id in the rewarded panel test so the i18n lint passes
* `04cb9b3` (2026-10-08 por **Evgeny**) — Remove the fanLayout tests
* `b5d3ea4` (2026-10-08 por **Evgeny**) — Enlarge the hovered fanned hand card only when the pointer pauses

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `.gitignore`
- `functions/replay/shared.ts`
- `index.html`
- `public/_headers`
- `public/locales/en/translation.json`
- `public/locales/fr/translation.json`
- `public/locales/ja/translation.json`
- `public/locales/zh/translation.json`
- `public/robots.txt`
- `public/sitemap.xml`
- `scripts/card-generator.js`
- `src/app/GameStateHandler.test.tsx`
- `src/app/GameStateHandler.tsx`
- `src/app/ParseGameState.test.ts`
- `src/app/ParseGameState.ts`
- `src/appConstants.ts`
- `src/components/AdBlockingRecovery/AdBlockingRecovery.module.css`
- `src/components/ConfirmModal/ConfirmModal.module.css`
- `src/components/ConfirmModal/ConfirmModal.tsx`
- `src/components/DeckLegality/DeckLegality.module.css`
- *(e mais 365 arquivos...)*

</details>


---

### 🔄 Sincronização em 2026-10-07 22:07:14

#### Talishar Backend
- **Transição de Versão**: `0a6078151` (2026-10-06) ➔ `8de9ddfc3` (2026-10-07)
- **Novos commits incorporados**: 15
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Banco fab_cards_db.json reindexado
- **Hotfixes e Compatibilidade Aplicados**:
  - `Libraries/CacheLibraries.php` & `ProcessInput.php`: Corrigido erro fatal `Cannot redeclare _apcuAvailable()` tornando `include` em `include_once` e inserindo idempotency guard no topo de `CacheLibraries.php`.
  - `Libraries/PlayerSettings.php`: Removida duplicata de `FormatCode()` / `FormatName()` que colidia com `Libraries/FormatCodes.php`.
  - `APIs/JoinGame.php`: Removido ban incorreto de `Brand with Cinderclaw` no Classic Constructed.
  - `Talishar-FE/.../StickyFooter.tsx`: Restaurado suporte aos botões de confirmação de equipamento (fase 1) e deck (fase 2) no lobby.

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `8de9ddfc3` (2026-10-07 por **OotTheMonk**) — Merge pull request #1428 from Talishar/Game-log-in-memory
* `a57f0e770` (2026-10-07 por **OotTheMonk**) — Merge branch 'main' into Game-log-in-memory
* `d72be7158` (2026-10-07 por **PvtVoid**) — Remove all stuff related to prompt. Project is done
* `a52ec359e` (2026-10-07 por **PvtVoid**) — Puzzles updates
* `4c57f900b` (2026-10-07 por **Paul Gibby**) — enable outbreak
* `7d79e8230` (2026-10-07 por **OotTheMonk**) — Put game log in memory
* `c64184e1a` (2026-10-07 por **PvtVoid**) — Add Unpreventable icon
* `4cdb34a54` (2026-10-07 por **OotTheMonk**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `57ab1f3f7` (2026-10-07 por **OotTheMonk**) — Start logging APCu game sentinels to hopefully avoid full directory scans
* `077eaf118` (2026-10-07 por **Paul Gibby**) — better fix for coprse cover going to grave
* `07abbdc60` (2026-10-07 por **Paul Gibby**) — fix copper cogs not going to grave
* `563ac45e6` (2026-10-07 por **Paul Gibby**) — remove more token stealers from autoChoose
* `5542a4094` (2026-10-07 por **Paul Gibby**) — remove thespian charm from autoChooseAllSameContexts
* `7ca76ab4f` (2026-10-07 por **Paul Gibby**) — add a failsafe to catch activated abilities going to graveyard
* `e54af0ea0` (2026-10-07 por **Paul Gibby**) — fix long whisker loyalty mark not going away on hit

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `AI/PlayerMacros.php`
- `APIs/ClearPromptStats.php`
- `APIs/CreateGame.php`
- `APIs/CreateReplayGame.php`
- `APIs/CreateSharedReplayGame.php`
- `APIs/CreateSnapshotGame.php`
- `APIs/GetGameListV2.php`
- `APIs/GetPromptStats.php`
- `APIs/JoinGame.php`
- `APIs/SubmitSideboard.php`
- `BuildGameState.php`
- `BuildPlayerInputPopup.php`
- `Classes/CardObjects/HNTCards.php`
- `Classes/CardObjects/IARCards.php`
- `Classes/CardObjects/MPACards.php`
- `CoreLogic.php`
- `CreateReplayGame.php`
- `Database/migrations/017_create_prompt_stats.sql`
- `Database/migrations/023_drop_prompt_stats.sql`
- `GetUpdateSSE.php`
- *(e mais 20 arquivos...)*

</details>

#### 🛠️ Ações Manuais e Arquiteturais Desta Sincronização
1. **Rebase e Limpeza de Templates**:
   - `BACKEND_MAPPINGS`: removidos 5 templates desnecessários sem customizações (`OUTShared.php`, `GetFavoriteDecks.php`, `FormatCodes.php`, `HTTPLibraries.php`, `PlayerSettings.php`), agora utilizando diretamente as versões canônicas do upstream.
   - `FRONTEND_MAPPINGS`: removidos `LobbyChat.tsx` e `StickyFooter.tsx`, e rebaseados `ChatBox.tsx`, `Header.tsx` e `routes.tsx` para o commit `babc0b2` com compatibilidade Vite.
2. **Rotação Living Legend no Classic Constructed**:
   - Decks `dash_io.json`, `kassai.json` e `spellcilio.json` foram removidos do diretório `decks/` respeitando a lista oficial de LL do upstream. Restam 6 decks canônicos 100% legais no formato CC (`boltyn`, `cindra`, `jarl`, `levia`, `mario`, `marlynn`).
3. **Novos Heróis de Outbreak e Estratégias Dual-Class**:
   - Implementado módulo `ai/hero_strategies/dual_class.py` com `HuxleyStrategy` (Assassin + Mechanologist), `CogwardenStrategy` (Mechanologist + Ranger) e `DualAzaleaStrategy` (Assassin + Ranger).
   - Registrados todos os 12 heróis de Outbreak em `ai/hero_strategies/__init__.py`, elevando o `HERO_CLASS_REGISTRY` para **187 heróis**.
4. **Propagação de Custos de Habilidade e Testes**:
   - Corrigido `scripts/extract_ability_costs.py` para propagar custos herdados de `BaseCard` (ex: `vyle_base` -> `vyle`) e retornos ternários.
   - Criado `tests/test_ability_costs.py` (4 testes novos), elevando a suíte para **585 testes unitários** (100% aprovados).

---

#### Talishar Frontend
- **Transição de Versão**: `b84081c0e` (2026-10-06) ➔ `ffc19dd90` (2026-10-07)
- **Novos commits incorporados**: 43
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Frontend Vite recompilado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `ffc19dd` (2026-10-07 por **PvtVoid**) — Remove all stuff related to prompt. Project is done
* `472de39` (2026-10-07 por **PvtVoid**) — Puzzles updates
* `680b081` (2026-10-07 por **PvtVoid**) — Allow for rust counters ads to load early before the user click on it. To help with fill %
* `90a942e` (2026-10-07 por **PvtVoid**) — Merge pull request #812 from Blighting/fix/fan-two-state-hand
* `6af892d` (2026-10-07 por **PvtVoid**) — Update profile page style
* `f79e49f` (2026-10-07 por **PvtVoid**) — GiOpenWound was nicer
* `98308a5` (2026-10-07 por **Evgeny**) — Make the fanned hand two-state: raised and hovered
* `a2cbd8b` (2026-10-07 por **PvtVoid**) — Add Unpreventable icon
* `ddf1195` (2026-10-07 por **PvtVoid**) — Merge pull request #811 from Blighting/fix/fan-pitch-stay-up
* `48987cd` (2026-10-07 por **Evgeny**) — Keep the fanned hand raised while pitching
* `948c6ce` (2026-10-07 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar-FE
* `6705ee0` (2026-10-07 por **PvtVoid**) — Merge pull request #810 from Blighting/fix/fan-unhover-at-hero
* `acb75ec` (2026-10-07 por **Evgeny**) — Remove the new fanned hand animations on unusable cards
* `dc5852f` (2026-10-07 por **PvtVoid**) — Fix gameList new pill
* `b26c01f` (2026-10-07 por **Evgeny**) — Drop the fanned hand hover at the hero and weapon row
* `0b7179b` (2026-10-07 por **OotTheMonk**) — Try using V2 API for loading games
* `76a56bf` (2026-10-07 por **PvtVoid**) — Merge pull request #808 from Blighting/feat/phone-effects-under-equipment
* `cb728ca` (2026-10-07 por **PvtVoid**) — Merge pull request #807 from Blighting/fix/fan-idle-no-slide
* `4a041d1` (2026-10-07 por **Evgeny**) — Merge main into feat/phone-effects-under-equipment
* `a37c2c8` (2026-10-07 por **Evgeny**) — Merge main into fix/fan-idle-no-slide
* `79ccc4e` (2026-10-07 por **PvtVoid**) — Merge pull request #809 from Blighting/fix/i18n-lint-test-strings
* `4c759c2` (2026-10-07 por **Evgeny**) — Stop the fanned hand cards from tilting on hover
* `bf40f3a` (2026-10-07 por **Evgeny**) — Soften the hand dim and calm the fanned hover
* `52dbada` (2026-10-07 por **Evgeny**) — Use test ids in the home page tests so the i18n lint passes
* `c3b8bd9` (2026-10-07 por **Evgeny**) — Show the player's effects under their equipment on phone portrait
* `c95095d` (2026-10-07 por **Evgeny**) — Keep the fanned hand in place when priority changes
* `3c65885` (2026-10-07 por **OotTheMonk**) — Another CLS/LCP improvement
* `3b04f35` (2026-10-07 por **OotTheMonk**) — Reduce loading jitter
* `9d9a6bb` (2026-10-07 por **PvtVoid**) — Merge pull request #806 from Blighting/fix/fan-playable-glow
* `b4f22ef` (2026-10-07 por **Evgeny**) — Stop the fanned hand return ghost from flinging off-screen
* `36fb116` (2026-10-07 por **Evgeny**) — Remove test changes from the fanned hand mobile PR
* `fc42e9d` (2026-10-07 por **Evgeny**) — Preview fanned hand cards on touch by lifting them like PC hover
* `54fc36e` (2026-10-07 por **Evgeny**) — Drop the white glow from the fanned hand playable flash
* `98f10bc` (2026-10-07 por **PvtVoid**) — Merge pull request #805 from Blighting/feat/sts-hand
* `a1898fa` (2026-10-07 por **Evgeny**) — Keep a fanned hand card hovered while the pointer is inside it
* `38300e9` (2026-10-07 por **Evgeny**) — Make the fanned hand opt-in and keep main's hand logic when it is off
* `523ce87` (2026-10-07 por **Evgeny**) — Unlock the hand when the play lands and use the fan in portrait
* `01a85a5` (2026-10-07 por **Evgeny**) — Make the new hand optional behind the Fanned hand setting
* `d59db15` (2026-10-06 por **Evgeny**) — Remove test changes from the hand PR
* `67f8c1e` (2026-10-06 por **Evgeny**) — Queue fast block clicks and treat small mouse moves as clicks
* `8a1892d` (2026-10-06 por **Evgeny**) — Keep the hand lifted when blocking card by card
* `9ab63bf` (2026-10-06 por **Evgeny**) — Grow hovered hand cards by layout size and drop the hand like LoR
* `7c76c01` (2026-10-06 por **Evgeny**) — Add a fanned hand with hover lift, drag-to-play line and stable card ids

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `public/locales/en/translation.json`
- `public/locales/fr/translation.json`
- `public/locales/ja/translation.json`
- `public/locales/zh/translation.json`
- `src/app/ParseGameState.ts`
- `src/appConstants.ts`
- `src/components/ImageSelect/ImageSelect.module.css`
- `src/components/ImageSelect/ImageSelect.tsx`
- `src/components/LoadingSkeleton/LoadingSkeleton.module.css`
- `src/components/LoadingSkeleton/LoadingSkeleton.tsx`
- `src/components/header/Header.test.tsx`
- `src/components/header/Header.tsx`
- `src/features/CombatChainLink.ts`
- `src/features/GameState.ts`
- `src/features/api/apiSlice.ts`
- `src/features/game/GameSlice.ts`
- `src/features/settings/settingsRegistry.ts`
- `src/index.tsx`
- `src/interface/API/ModPageAPI.ts`
- `src/routes/game/components/activeEffects/ActiveEffects.module.css`
- *(e mais 54 arquivos...)*

</details>


---

### 🔄 Sincronização em 2026-10-06 23:09:56

#### Talishar Backend
- **Transição de Versão**: `adda159c1` (2026-10-04) ➔ `0a6078151` (2026-10-06)
- **Novos commits incorporados**: 31
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Banco fab_cards_db.json reindexado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `0a6078151` (2026-10-06 por **Paul Gibby**) — update disease order
* `74804a924` (2026-10-06 por **Paul Gibby**) — outbreak prototype
* `d0d628104` (2026-10-06 por **Paul Gibby**) — allow subtracting opponent's life in dev environments
* `ae40fc896` (2026-10-06 por **PvtVoid**) — Merge pull request #1427 from Blighting/feat/hand-instance-ids
* `f258d95e2` (2026-10-06 por **Evgeny**) — Route hand removal hints through RemoveHand and AddPlayerHand
* `fd49fc5c2` (2026-10-06 por **Evgeny**) — Give hand cards stable instance ids in the game state
* `90c9eb99e` (2026-10-06 por **Paul Gibby**) — fix error
* `0faeb34aa` (2026-10-06 por **Paul Gibby**) — cleaning up
* `5789881a7` (2026-10-06 por **Paul Gibby**) — refactor long whisker loyalty
* `1dfd3a06f` (2026-10-06 por **Paul Gibby**) — fix hit the gas drawing prematurely
* `8cba9c375` (2026-10-06 por **Paul Gibby**) — fix shelter from the storm and corrupt and conquer
* `e091b0ccc` (2026-10-06 por **Paul Gibby**) — fix find indices to skip facedown cards in GY
* `a10cbfd92` (2026-10-06 por **PvtVoid**) — Improve GetGameList performances
* `89ecac2d1` (2026-10-06 por **PvtVoid**) — Php performance improvements
* `383e53f91` (2026-10-05 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `1dffa7d76` (2026-10-05 por **PvtVoid**) — Update ModeratorList.inc.php
* `c9a20ee1a` (2026-10-05 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `4adc19c6b` (2026-10-05 por **Paul Gibby**) — refactor sigil of aether
* `f2681d5c4` (2026-10-05 por **PvtVoid**) — Puzzles improvements and fixes
* `862874f8f` (2026-10-05 por **PvtVoid**) — ClearGemSnooze when gem turned on after being snoozed
* `8b711ba63` (2026-10-05 por **Paul Gibby**) — refactor already dead
* `3da464846` (2026-10-05 por **Paul Gibby**) — allow ordering of danse macabre and decay
* `6018f1fd4` (2026-10-05 por **Paul Gibby**) — specify banisher for some more assassin cards
* `fc73919e6` (2026-10-05 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `31a87d8b1` (2026-10-05 por **Paul Gibby**) — refactor dead-eye
* `ab14e8c1e` (2026-10-05 por **PvtVoid**) — Another puzzle update
* `9fb30a1f2` (2026-10-05 por **PvtVoid**) — Marvel Malice + Corpses
* `4ec1ce6c4` (2026-10-05 por **PvtVoid**) — Only undo start of turn if an action was taken that turn
* `b211742aa` (2026-10-04 por **Paul Gibby**) — redo how meklovossen tracks subcards
* `2f4ba828d` (2026-10-04 por **Paul Gibby**) — prolonged illness live
* `06f56df64` (2026-10-04 por **Paul Gibby**) — prolonged illness prototype

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `APIs/GetDailyPuzzle.php`
- `APIs/GetGameInfo.php`
- `APIs/GetGameList.php`
- `APIs/GetLastActiveGame.php`
- `APIs/GetPuzzleCandidates.php`
- `APIs/SchedulePuzzle.php`
- `APIs/StartDailyPuzzle.php`
- `APIs/UserProfileAPI.php`
- `Assets/AllAltArtVariations.php`
- `AuraAbilities.php`
- `BuildGameState.php`
- `CardDictionaries/ArcaneRising/ARCWizard.php`
- `CardDictionaries/Dynasty/DYNShared.php`
- `CardDictionaries/HitEffects.php`
- `CardDictionaries/Hunted/HNTShared.php`
- `CardDictionaries/MasteryPacks/MPAShared.php`
- `CardDictionaries/WelcomeToRathe/WTRShared.php`
- `CardDictionary.php`
- `CardLogic.php`
- `CardSetters.php`
- *(e mais 30 arquivos...)*

</details>

#### Talishar Frontend
- **Transição de Versão**: `4d11c8c92` (2026-10-03) ➔ `b84081c0e` (2026-10-06)
- **Novos commits incorporados**: 6
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Frontend Vite recompilado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `b84081c` (2026-10-06 por **PvtVoid**) — Fix ads blocker detection
* `af4e172` (2026-10-05 por **PvtVoid**) — Update useAuth.tsx
* `2ac3f88` (2026-10-05 por **PvtVoid**) — More puzzles fixes
* `7b2c916` (2026-10-05 por **PvtVoid**) — Let people navigate their deck after confirming equipments
* `b2fbfd8` (2026-10-05 por **PvtVoid**) — Another puzzle update
* `20fae29` (2026-10-04 por **PvtVoid**) — Ads fixes

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `index.html`
- `public/locales/en/translation.json`
- `src/components/AdBlockingRecovery/AdBlockingRecovery.tsx`
- `src/hooks/useAdScript.ts`
- `src/hooks/useAuth.tsx`
- `src/hooks/useSupporterStatus.ts`
- `src/interface/API/DailyPuzzleAPI.ts`
- `src/interface/API/ModPageAPI.ts`
- `src/routes/game/lobby/Lobby.module.css`
- `src/routes/game/lobby/Lobby.tsx`
- `src/routes/game/lobby/components/stickyFooter/StickyFooter.module.css`
- `src/routes/mod/AdStats.tsx`
- `src/routes/mod/PuzzleCandidates.module.css`
- `src/routes/mod/PuzzleCandidates.tsx`
- `src/routes/mod/PuzzleSchedule.tsx`
- `src/routes/puzzle/DailyPuzzle.module.css`
- `src/routes/puzzle/DailyPuzzle.tsx`
- `src/utils/adAnalytics.ts`
- `src/utils/adBlockDetection.test.ts`
- `src/utils/adBlockDetection.ts`

</details>


---

### 🔄 Sincronização em 2026-10-04 12:30:10

#### Talishar Backend
- **Transição de Versão**: `c9f35efed` (2026-10-03) ➔ `adda159c1` (2026-10-04)
- **Novos commits incorporados**: 3
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Banco fab_cards_db.json reindexado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `adda159c1` (2026-10-04 por **Paul Gibby**) — fix ripple away doubling up
* `7962ba252` (2026-10-04 por **Paul Gibby**) — add seed disease
* `212898b5a` (2026-10-03 por **Paul Gibby**) — seed prototypes

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `Classes/CardObjects/MPACards.php`
- `Constants.php`
- `zzProcessImage.php`

</details>


---

### 🔄 Sincronização em 2026-10-03 16:24:09

#### Talishar Backend
- **Transição de Versão**: `1fa4ee2de` (2026-09-30) ➔ `c9f35efed` (2026-10-03)
- **Novos commits incorporados**: 39
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Banco fab_cards_db.json reindexado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `c9f35efed` (2026-10-03 por **Paul Gibby**) — add log message to arknight descendancy
* `fc14c75e4` (2026-10-03 por **Paul Gibby**) — refactor spoiled skull
* `2df8d9a97` (2026-10-03 por **Paul Gibby**) — don't apply humble to a dishonored hero
* `b5ba831d3` (2026-10-03 por **PvtVoid**) — Merge pull request #1425 from Blighting/fix/hide-snooze-on-rematch
* `e1e396c4c` (2026-10-03 por **Evgeny**) — Add regression test for rematch prompt effect context
* `adf9e77c1` (2026-10-03 por **Evgeny**) — Clear stale effect context when queuing rematch prompts
* `8d210db6f` (2026-10-03 por **Evgeny**) — Hide "Not this turn" on rematch prompts
* `8676825df` (2026-10-03 por **PvtVoid**) — More ads stats improvements
* `c99c60e4c` (2026-10-03 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `d167207e0` (2026-10-03 por **PvtVoid**) — More bot logic updates
* `c7a337ebd` (2026-10-02 por **Paul Gibby**) — refactor reckless swing
* `a3dcff514` (2026-10-02 por **Paul Gibby**) — fix pitchless cards counting as -1 pitch when calcing arcane barrier
* `9c47a71c3` (2026-10-02 por **Paul Gibby**) — don't let oasis choose the attack proxy
* `87509063a` (2026-10-02 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `4024d3825` (2026-10-02 por **Paul Gibby**) — fix activating apex buster with no targets
* `b7e558852` (2026-10-02 por **PvtVoid**) — Try to make puzzles better and more interesting
* `aac28c565` (2026-10-02 por **Paul Gibby**) — refactor ripple away and set windups to work better with 3oak
* `2dd96dbd2` (2026-10-02 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `c095952f2` (2026-10-02 por **Paul Gibby**) — add label to attack target allies
* `45f42e26f` (2026-10-02 por **PvtVoid**) — Fix disruption stats. Annihilations cards + playable from banish aren't disruptions
* `4005f8405` (2026-10-02 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `2bb4e63d9` (2026-10-02 por **Paul Gibby**) — refactor shadow of ursur to make it harder to pass on accident
* `fba9d7eee` (2026-10-02 por **PvtVoid**) — Don't show a toast notification for GEMOFF
* `0d3134bb8` (2026-10-02 por **PvtVoid**) — Update BuildPlayerInputPopup.php
* `77a6bc4d9` (2026-10-02 por **PvtVoid**) — Php error logs fixes
* `7e9008855` (2026-10-02 por **PvtVoid**) — Fix prompt not having the Not this turn button/wrong subtitle
* `b4ee9ce4b` (2026-10-02 por **PvtVoid**) — Update ads stats
* `1b195434b` (2026-10-01 por **PvtVoid**) — Update ads analytics
* `cf4cd77a9` (2026-10-01 por **PvtVoid**) — Ads Analytics
* `723539e5d` (2026-10-01 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `1955c7057` (2026-10-01 por **PvtVoid**) — GetCardsDisrupted update
* `caf135c4f` (2026-10-01 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `a50018516` (2026-10-01 por **Paul Gibby**) — manually specify cogwerx prong bot's cog source
* `61e0d9b35` (2026-10-01 por **PvtVoid**) — Add disruption toggle to end game stats
* `12e6bdd90` (2026-10-01 por **PvtVoid**) — Add really common triggers (e.g. Hero + equip or tokens) that can be ignored
* `6b5e38687` (2026-10-01 por **PvtVoid**) — Remove TTox prompt since everyone does Both everytime it's possible (no downside)
* `4eeb5ce2d` (2026-10-01 por **PvtVoid**) — Fix Rise to the challenge
* `46fa04f0b` (2026-10-01 por **PvtVoid**) — Remove debug log
* `2839eee74` (2026-10-01 por **PvtVoid**) — Backend performance improvements

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `AI/BotLogic.php`
- `AI/EncounterAI.php`
- `AI/PlayerMacros.php`
- `APIs/CreatePuzzleGame.php`
- `APIs/GetDailyPuzzle.php`
- `APIs/GetMonetizationReport.php`
- `APIs/GetPuzzleCandidates.php`
- `APIs/RateDailyPuzzle.php`
- `APIs/SchedulePuzzle.php`
- `APIs/SiteMetrics.php`
- `APIs/StartDailyPuzzle.php`
- `APIs/VerifyPuzzleCandidates.php`
- `AccountFiles/AccountDatabaseAPI.php`
- `BuildGameState.php`
- `BuildPlayerInputPopup.php`
- `CardDictionaries/ArcaneRising/ARCWizard.php`
- `CardDictionaries/DuskTillDawn/DTDShared.php`
- `CardDictionaries/HitEffects.php`
- `CardDictionaries/Outsiders/OUTShared.php`
- `CardDictionaries/WelcomeToRathe/WTRShared.php`
- *(e mais 45 arquivos...)*

</details>

#### Talishar Frontend
- **Transição de Versão**: `94a22511b` (2026-09-30) ➔ `4d11c8c92` (2026-10-03)
- **Novos commits incorporados**: 26
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Frontend Vite recompilado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `4d11c8c` (2026-10-03 por **PvtVoid**) — More ads stats improvements
* `45ada7e` (2026-10-03 por **PvtVoid**) — Merge pull request #804 from Blighting/feat/mobile-chat-filter
* `dab80a7` (2026-10-03 por **Evgeny**) — Center the chat send button icon
* `7f4b25f` (2026-10-03 por **Evgeny**) — Add All / Chat / Log filter tabs to mobile chat
* `0b4a3d5` (2026-10-03 por **PvtVoid**) — Merge pull request #803 from Blighting/fix/mobile-matchup-note
* `529a7b7` (2026-10-03 por **Eugene**) — Fix mobile lobby matchups not scrolling to the bottom (#802)
* `c55cbef` (2026-10-03 por **Evgeny**) — Fix matchup note staying open on mobile
* `6548fa0` (2026-10-03 por **PvtVoid**) — Fix tooltip not showing
* `966936f` (2026-10-03 por **Evgeny**) — Let the lobby deck list span the ad row
* `c769fbd` (2026-10-02 por **PvtVoid**) — Try to make puzzles better and more interesting
* `60aec78` (2026-10-02 por **PvtVoid**) — Update INCLUDE_DISRUPTION_TOOLTIP
* `d81ce11` (2026-10-02 por **PvtVoid**) — More ads stats update + lobby ad
* `ea862e2` (2026-10-02 por **PvtVoid**) — Fix gem on landscape mobiles
* `f782b0e` (2026-10-02 por **PvtVoid**) — Fix small devices not seeing chat
* `3746e3a` (2026-10-02 por **PvtVoid**) — Don't show a toast notification for GEMOFF
* `dbc30dc` (2026-10-02 por **PvtVoid**) — Fix missing asset window
* `c7df900` (2026-10-02 por **PvtVoid**) — Update ads stats
* `763809d` (2026-10-01 por **PvtVoid**) — Update ads analytics
* `d1a9bc8` (2026-10-01 por **PvtVoid**) — Ads Analytics
* `4365806` (2026-10-01 por **PvtVoid**) — Update HelpTooltip.tsx
* `77b4fbe` (2026-10-01 por **PvtVoid**) — Disruption endgame stats fixes
* `6ad5585` (2026-10-01 por **PvtVoid**) — Update EndGameStats.module.css
* `1fcef34` (2026-10-01 por **PvtVoid**) — Fix tooltip being off screen
* `1bb1ac2` (2026-10-01 por **PvtVoid**) — Add disruption toggle to end game stats
* `4deb3ec` (2026-10-01 por **PvtVoid**) — In-game ads back and fixed hopefully
* `37960ef` (2026-10-01 por **PvtVoid**) — Frontend performance improvements

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `.env.production`
- `.env.template`
- `ADS_SYSTEM.md`
- `index.html`
- `public/locales/en/translation.json`
- `public/locales/fr/translation.json`
- `public/locales/ja/translation.json`
- `public/locales/zh/translation.json`
- `src/app/GameStateHandler.tsx`
- `src/app/ParseGameState.ts`
- `src/appConstants.ts`
- `src/components/RustCounterPanel/RustCounterPanel.tsx`
- `src/components/Tooltip/HelpTooltip.module.css`
- `src/components/Tooltip/HelpTooltip.test.tsx`
- `src/components/Tooltip/HelpTooltip.tsx`
- `src/components/ads/AdAnalyticsTracker.tsx`
- `src/components/ads/AdUnit.tsx`
- `src/components/ads/index.ts`
- `src/components/header/Header.tsx`
- `src/config/ads.ts`
- *(e mais 54 arquivos...)*

</details>


---

### 🔄 Sincronização em 2026-09-30 22:13:11

#### Talishar Backend
- **Transição de Versão**: `d617d6758` (2026-09-26) ➔ `1fa4ee2de` (2026-09-30)
- **Novos commits incorporados**: 53
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Banco fab_cards_db.json reindexado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `1fa4ee2de` (2026-09-30 por **PvtVoid**) — Fix bot DR logic
* `3b22bb544` (2026-09-30 por **PvtVoid**) — More puzzle logic and debugging
* `c5e8fecc1` (2026-09-30 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `11bb1c0f8` (2026-09-30 por **Paul Gibby**) — fix flarvo
* `722328294` (2026-09-30 por **PvtVoid**) — Update CreatePuzzleGame.php
* `fc07b850c` (2026-09-30 por **PvtVoid**) — Fix puzzle + replay bugs
* `9ae099b7e` (2026-09-30 por **PvtVoid**) — Fix sound not always playing when someone join a lobby that was already occupied previously
* `a4886e229` (2026-09-30 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `f93eda216` (2026-09-30 por **PvtVoid**) — Automatically pitch your hand when every card in it is needed to pay the remaining resource cost
* `cac258318` (2026-09-30 por **Paul Gibby**) — make SetArsenalFacing to return the uniqueID
* `fbc127921` (2026-09-30 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `4fe005f75` (2026-09-30 por **Paul Gibby**) — refactor sealace sarong to apply to the card it flipped
* `3d6a41b9d` (2026-09-30 por **PvtVoid**) — Update ParseGamestate.php
* `d4436c0d2` (2026-09-30 por **PvtVoid**) — Fix tick tock clock sometimes have damage dealt via another item
* `93320155c` (2026-09-30 por **PvtVoid**) — Remove unused WriteGamestate()
* `c04725a21` (2026-09-30 por **PvtVoid**) — Don't allow zz scripts to be available on prod (prevention)
* `ad0b6b984` (2026-09-30 por **Paul Gibby**) — fix fabricate applying to both player's evos
* `9ddefe8b5` (2026-09-29 por **Paul Gibby**) — only trigger kimono when card is sent from play
* `650ef8d3b` (2026-09-29 por **Paul Gibby**) — refactor celestial kimono
* `d47b1ac0c` (2026-09-29 por **Paul Gibby**) — add gem to helm of hindsight
* `e460892ff` (2026-09-29 por **Paul Gibby**) — fix embrace sin rarity
* `04c4f37d9` (2026-09-29 por **Paul Gibby**) — fix corrupted corpse getting banished by chains of consecration
* `60a6df2fe` (2026-09-29 por **Paul Gibby**) — Allies count as dying when banished
* `f673bc0cb` (2026-09-29 por **Paul Gibby**) — Merge pull request #1423 from Talishar/split-generated-functions
* `4491208cc` (2026-09-29 por **Paul Gibby**) — Merge branch 'main' into split-generated-functions
* `648d66f1b` (2026-09-29 por **PvtVoid**) — Require YesNo Answer Setting
* `e7bed2691` (2026-09-29 por **PvtVoid**) — Update puzzle logic and fix bugs
* `655cc22bc` (2026-09-29 por **PvtVoid**) — Refactor decompose into 1 prompt instead of 3
* `eecdc19ec` (2026-09-29 por **PvtVoid**) — Update to prompt logic + pick automatically when a UID is the same twice.
* `23841648b` (2026-09-28 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `1359e2bc7` (2026-09-28 por **Paul Gibby**) — refactor gravekeeping
* `bfbfd3f07` (2026-09-28 por **Paul Gibby**) — splitting up GeneratedFunctions
* `369ea9206` (2026-09-28 por **PvtVoid**) — Make a button to clear prompt table
* `7c5ec3b85` (2026-09-28 por **PvtVoid**) — Auto-pass arcane prompt if you can't pay for it (empty hand + pitch)
* `c525c41af` (2026-09-28 por **PvtVoid**) — Also add PEEKTOPCARD when you check the top of your opponent deck
* `a532064ac` (2026-09-28 por **PvtVoid**) — Don't trigger your Hooves on opponent turn
* `cd4a5ad9d` (2026-09-28 por **PvtVoid**) — New Runechant shortcut + No "look on top" popUp + GemSnooze
* `1d7240553` (2026-09-28 por **Paul Gibby**) — fix relative imports
* `b13b7df52` (2026-09-28 por **Paul Gibby**) — fix includes
* `ec69969d2` (2026-09-28 por **Paul Gibby**) — update CSV card code generator to correctly flag combo
* `d0389e9b5` (2026-09-28 por **Paul Gibby**) — remove combo from ancestral harmony
* `9279e8df6` (2026-09-28 por **Paul Gibby**) — Merge pull request #1422 from Talishar/clean-class-state
* `95da373e9` (2026-09-28 por **Paul Gibby**) — don't remove big game trophy shot effect when it hits
* `352bd1279` (2026-09-28 por **Paul Gibby**) — Merge branch 'main' into clean-class-state
* `11753029f` (2026-09-28 por **Paul Gibby**) — fix HasFusion in Card
* `322b2cb07` (2026-09-28 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `7ae397911` (2026-09-28 por **Paul Gibby**) — update dev tools with new class state initialization
* `1a9e351e1` (2026-09-28 por **Paul Gibby**) — Merge branch 'main' into clean-class-state
* `9ba288231` (2026-09-28 por **Paul Gibby**) — add exp_may to leave no witnesses
* `b8e6e7789` (2026-09-28 por **PvtVoid**) — Update ModeratorList.inc.php
* `f64d2178d` (2026-09-27 por **Paul Gibby**) — refactor arts of desire
* `a58a18182` (2026-09-27 por **Paul Gibby**) — update $CS_NumAuras to only check played/created auras
* `92ce312ae` (2026-09-27 por **Paul Gibby**) — first commit

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `AI/BotLogic.php`
- `AI/PlayerMacros.php`
- `APIs/ClearPromptStats.php`
- `APIs/CreatePuzzleGame.php`
- `APIs/GetLobbyRefresh.php`
- `APIs/GetPromptStats.php`
- `APIs/GetPuzzleCandidates.php`
- `APIs/VerifyPuzzleCandidates.php`
- `AllyAbilities.php`
- `AuraAbilities.php`
- `BuildGameState.php`
- `BuildPlayerInputPopup.php`
- `CLAUDE.md`
- `CardDictionaries/ArcaneRising/ARCWizard.php`
- `CardDictionaries/HighSeas/SEAShared.php`
- `CardDictionaries/Keywords.php`
- `CardDictionaries/Outsiders/OUTShared.php`
- `CardDictionaries/PartTheMistveil/MSTShared.php`
- `CardDictionary.php`
- `CardLogic.php`
- *(e mais 161 arquivos...)*

</details>

#### Talishar Frontend
- **Transição de Versão**: `d04e9bc87` (2026-09-27) ➔ `94a22511b` (2026-09-30)
- **Novos commits incorporados**: 27
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Frontend Vite recompilado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `94a2251` (2026-09-30 por **PvtVoid**) — Experienced play description
* `472d53e` (2026-09-30 por **PvtVoid**) — Fix playerName drop down going off screen
* `e2dcf7b` (2026-09-30 por **PvtVoid**) — More video ads fixes
* `c76248e` (2026-09-30 por **PvtVoid**) — Update video ads
* `dc6f5c5` (2026-09-30 por **PvtVoid**) — More puzzle logic and debugging
* `016b726` (2026-09-30 por **PvtVoid**) — Revert "ads video move to ads-test only"
* `1b424bb` (2026-09-30 por **PvtVoid**) — ads video move to ads-test only
* `43f2c32` (2026-09-30 por **PvtVoid**) — Fix puzzle + replay bugs
* `ceac1b7` (2026-09-30 por **PvtVoid**) — Fix sound not always playing when someone join a lobby that was already occupied previously
* `bd30fb0` (2026-09-30 por **PvtVoid**) — Update translation.json
* `4ce0adf` (2026-09-30 por **Evgeny**) — Translate permanents zone scroll button labels
* `7d5f790` (2026-09-30 por **Evgeny**) — Don't apply log styling to player chat
* `7dd3657` (2026-09-29 por **PvtVoid**) — Require YesNo Answer Setting
* `a24c3e3` (2026-09-29 por **PvtVoid**) — Puzzle frtonend changes
* `11c8053` (2026-09-29 por **PvtVoid**) — Refactor decompose into 1 prompt instead of 3
* `4726a63` (2026-09-29 por **PvtVoid**) — Update styles of premium page
* `f53b29c` (2026-09-29 por **PvtVoid**) — Add prompt collumn
* `456b3a0` (2026-09-28 por **PvtVoid**) — Stack cards that are the same while searching in your deck and make stack icons look the same across zones
* `5f2ada4` (2026-09-28 por **PvtVoid**) — Make a button to clear prompt table
* `0911a0b` (2026-09-28 por **PvtVoid**) — Add player PEEKATTOPDECK to do the same to opponent deck
* `460b1be` (2026-09-28 por **PvtVoid**) — New Runechant shortcut + No "look on top" popUp + GemSnooze
* `9998350` (2026-09-28 por **PvtVoid**) — Update useAuth.tsx
* `37444f9` (2026-09-28 por **PvtVoid**) — Frontend style and syntax changes
* `6234f51` (2026-09-28 por **PvtVoid**) — Update snapshot
* `6b03c1e` (2026-09-28 por **PvtVoid**) — Show a stack of layers for permanents
* `925d627` (2026-09-28 por **PvtVoid**) — Option de hide opponent hand in replays
* `d01bbdb` (2026-09-28 por **PvtVoid**) — Add 'SKIP'

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `ADS_SYSTEM.md`
- `index.html`
- `public/locales/en/translation.json`
- `public/locales/fr/translation.json`
- `public/locales/ja/translation.json`
- `public/locales/zh/translation.json`
- `src/app/ParseGameState.ts`
- `src/appConstants.ts`
- `src/components/ads/VideoAdDock.module.css`
- `src/components/ads/VideoAdDock.tsx`
- `src/components/footer/Footer.module.scss`
- `src/components/footer/Footer.tsx`
- `src/components/header/Header.tsx`
- `src/config/ads.ts`
- `src/features/Button.ts`
- `src/features/Card.ts`
- `src/features/GameState.ts`
- `src/features/api/apiSlice.ts`
- `src/features/game/GameSlice.ts`
- `src/features/game/InitialGameState.ts`
- *(e mais 52 arquivos...)*

</details>


---

### 🔄 Sincronização em 2026-09-27 12:23:57

#### Talishar Frontend
- **Transição de Versão**: `5ceae0ea0` (2026-09-25) ➔ `d04e9bc87` (2026-09-27)
- **Novos commits incorporados**: 1
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Frontend Vite recompilado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `d04e9bc` (2026-09-27 por **Paul Gibby**) — add card-generator-csv script as an alternative to card-generator in case fabcube is behind

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `package.json`
- `scripts/card-generator-csv.js`
- `src/constants/cardList.ts`

</details>


---

### 🔄 Sincronização em 2026-09-27 00:21:43

#### Talishar Backend
- **Transição de Versão**: `30281e6a9` (2026-09-26) ➔ `d617d6758` (2026-09-26)
- **Novos commits incorporados**: 12
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Banco fab_cards_db.json reindexado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `d617d6758` (2026-09-26 por **Paul Gibby**) — full fix for cosmo ward
* `6d5a8c726` (2026-09-26 por **Paul Gibby**) — only mark ward if it has an amount
* `714d7a552` (2026-09-26 por **Paul Gibby**) — cosmo doesn't have ward
* `84fc9d930` (2026-09-26 por **Paul Gibby**) — refactor confidence
* `dd4867649` (2026-09-26 por **Paul Gibby**) — clean up SAT cards
* `c0f976a26` (2026-09-26 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `586a02281` (2026-09-26 por **Paul Gibby**) — Add a parallel CardCodeGenerator that pulls from cardvault
* `d5952d0ed` (2026-09-26 por **Paul Gibby**) — Merge pull request #1420 from QWYNG/auto-target-dagger-draconic-reaction
* `28dd5aa13` (2026-09-26 por **Paul Gibby**) — add basic rarity to clash legality
* `b00f6aa12` (2026-09-26 por **Paul Gibby**) — fix rarity legality check
* `819b4ee09` (2026-09-27 por **QWYNG**) — use ShouldAutoTargetOpponent
* `fede83345` (2026-09-26 por **QWYNG**) — Auto-target the attacking dagger for draconic dagger attack reactions

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `APIs/JoinGame.php`
- `AuraAbilities.php`
- `BuildPlayerInputPopup.php`
- `CardDictionaries/Hunted/HNTShared.php`
- `CardDictionaries/SuperSlam/SUPShared.php`
- `CardDictionary.php`
- `CardLogic.php`
- `Classes/CardObjects/IARCards.php`
- `Classes/CardObjects/SUPCards.php`
- `GeneratedCode/GeneratedCardDictionaries.php`
- `Libraries/NetworkingLibraries.php`
- `zzCardCodeGeneratorCSV.php`

</details>


---

### 🔄 Sincronização em 2026-09-26 20:13:45

#### Talishar Backend
- **Transição de Versão**: `d0c5671f7` (2026-09-25) ➔ `30281e6a9` (2026-09-26)
- **Novos commits incorporados**: 12
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Banco fab_cards_db.json reindexado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `30281e6a9` (2026-09-26 por **Paul Gibby**) — better place to put exp_may's pass
* `d16409d75` (2026-09-26 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `354f9bffc` (2026-09-26 por **Paul Gibby**) — partially revert last change
* `57338743d` (2026-09-26 por **Paul Gibby**) — Merge pull request #1421 from mpetason/patch-1
* `73223f80e` (2026-09-26 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `eee9b8170` (2026-09-26 por **Paul Gibby**) — add exp_pass option to ChooseMultiZoneAwait
* `0938fc6e6` (2026-09-26 por **Mike Petersen**) — Update warmongers from bluee to blue in IraCC.txt
* `360a65637` (2026-09-26 por **PvtVoid**) — Fix bots with shuko, tiger and bravo
* `b01dd6a14` (2026-09-26 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `0ee2836ba` (2026-09-26 por **Paul Gibby**) — fix dread scythe triggering when hitting an ally
* `e1516442d` (2026-09-26 por **PvtVoid**) — Php performance improvements
* `d532d563b` (2026-09-26 por **Paul Gibby**) — refactor dread scythe

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `AI/BotLogic.php`
- `AI/EncounterPriorityLogic.php`
- `AI/PlayerMacros.php`
- `Assets/IraCC.txt`
- `BuildGameState.php`
- `CardDictionaries/Dynasty/DYNShared.php`
- `CardDictionaries/Everfest/EVRShared.php`
- `CardDictionaries/HighSeas/SEAShared.php`
- `CardDictionaries/Monarch/MONRuneblade.php`
- `CardDictionaries/Monarch/MONShared.php`
- `CardDictionary.php`
- `CardLogic.php`
- `Classes/CardObjects/DYNCards.php`
- `Classes/CardObjects/MONCards.php`
- `CoreLogic.php`
- `DecisionQueue/AwaitEffects.php`
- `Libraries/PlayerSettings.php`
- `ParseGamestate.php`

</details>


---

### 🔄 Sincronização em 2026-09-26 02:29:04

#### Talishar Backend
- **Transição de Versão**: `fb56266f3` (2026-09-24) ➔ `d0c5671f7` (2026-09-25)
- **Novos commits incorporados**: 7
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Banco fab_cards_db.json reindexado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `d0c5671f7` (2026-09-25 por **Paul Gibby**) — fix viserai and runic reaving
* `07eb2f7b2` (2026-09-25 por **Paul Gibby**) — better fix for blocking cards against allies
* `5f539eec4` (2026-09-25 por **Paul Gibby**) — fix barbed barrage bugs
* `97de6dc6b` (2026-09-25 por **PvtVoid**) — Update logs
* `59f4f53dd` (2026-09-25 por **PvtVoid**) — Remove Rise to the challenge effect from CC on chain close
* `ddcd926c2` (2026-09-25 por **PvtVoid**) — More performance improvements
* `bcf355302` (2026-09-25 por **PvtVoid**) — Another run at php performance improvements

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `BuildGameState.php`
- `CardDictionary.php`
- `CharacterAbilities.php`
- `Classes/Banish.php`
- `Classes/CardObjects/IARCards.php`
- `CoreLogic.php`
- `Libraries/NetworkingLibraries.php`
- `ParseGamestate.php`

</details>

#### Talishar Frontend
- **Transição de Versão**: `13afdb7b3` (2026-09-24) ➔ `5ceae0ea0` (2026-09-25)
- **Novos commits incorporados**: 1
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Frontend Vite recompilado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `5ceae0e` (2026-09-25 por **PvtVoid**) — frontend performance improvements

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `src/routes/game/components/elements/cardDisplay/CardDisplay.tsx`
- `src/routes/game/components/elements/chatBox/GameLogMessages.tsx`
- `src/routes/game/components/elements/playerInputPopUp/subcardOverflow.ts`
- `src/routes/game/components/zones/permanentsZone/PermanentsZone.tsx`
- `src/routes/game/components/zones/playerHand/PlayerHand.tsx`

</details>


---

### 🔄 Sincronização em 2026-09-24 18:58:46

#### Talishar Backend
- **Transição de Versão**: `6f6eaf26b` (2026-08-28) ➔ `fb56266f3` (2026-09-24)
- **Novos commits incorporados**: 658
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Banco fab_cards_db.json reindexado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `fb56266f3` (2026-09-24 por **PvtVoid**) — Add opt log icon
* `1992fcd59` (2026-09-24 por **PvtVoid**) — Update IARCards.php
* `f9e75a7b1` (2026-09-24 por **PvtVoid**) — Fix replays not showing your arsenal on hover
* `657e2c2f8` (2026-09-24 por **PvtVoid**) — More tiny php performance improvements
* `f42ea1007` (2026-09-24 por **PvtVoid**) — More php performance improvements
* `790cb7a79` (2026-09-24 por **PvtVoid**) — Improve autopitch performance
* `d34d97c71` (2026-09-24 por **PvtVoid**) — php performance improvements
* `a01b38d23` (2026-09-24 por **PvtVoid**) — PHP performance improvements
* `3ce31de6c` (2026-09-24 por **PvtVoid**) — Puzzle + snapshot feature
* `bb87d9657` (2026-09-24 por **PvtVoid**) — Prompt Update
* `e1b0f85e8` (2026-09-24 por **PvtVoid**) — Update IARShared.php
* `54ecb358f` (2026-09-23 por **PvtVoid**) — Revert "Fix for real shadow resist cards being howing a prompt when not taking damage"
* `0cd472224` (2026-09-23 por **PvtVoid**) — Fix for real shadow resist cards being howing a prompt when not taking damage
* `caecae1d5` (2026-09-23 por **PvtVoid**) — Revert "Fix shadow resist cards being howing a prompt when not taking damage"
* `ba8f4155c` (2026-09-23 por **PvtVoid**) — Fix shadow resist cards being howing a prompt when not taking damage
* `afdcdb0f2` (2026-09-23 por **PvtVoid**) — Puzzle updates
* `985369c92` (2026-09-23 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `52be1b492` (2026-09-23 por **Paul Gibby**) — turn on blood debt when levia redeemed is sleeping
* `ac5aaba48` (2026-09-23 por **PvtVoid**) — Add images to prompt
* `04086f520` (2026-09-23 por **PvtVoid**) — Add puzzle tab to mod page
* `30a31acf7` (2026-09-23 por **Paul Gibby**) — ensure the unique rule isn't a may
* `94f7d11e3` (2026-09-23 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `9d523151d` (2026-09-23 por **Paul Gibby**) — fix searching for runechants under amnesia
* `830d05d65` (2026-09-23 por **PvtVoid**) — Don't ask Vynnset prompt if the user is at 1 health
* `6eed69d7f` (2026-09-23 por **PvtVoid**) — Harvest puzzle to try to create daily puzzles
* `4706fd07b` (2026-09-23 por **PvtVoid**) — Review PromptLogs and update logic
* `c2361aaab` (2026-09-23 por **PvtVoid**) — Add default choices options ot Soul Harvest
* `c6c797457` (2026-09-23 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `51ed3f9de` (2026-09-23 por **PvtVoid**) — Only add graveyard if there is an arsenal to remove
* `e91714c71` (2026-09-22 por **Paul Gibby**) — Merge pull request #1419 from Talishar/redo-horror
* `5cd3038b8` (2026-09-22 por **Paul Gibby**) — Merge branch 'main' into redo-horror
* `9ffbeeab5` (2026-09-22 por **Paul Gibby**) — more efficient shadowrealm horror fix
* `42d5cde20` (2026-09-22 por **Paul Gibby**) — rework shadowrealm horror
* `841b077de` (2026-09-22 por **PvtVoid**) — Add a PromptStats to mod page for future analyzes
* `d3e0ba553` (2026-09-22 por **PvtVoid**) — Add auto-pitch with 1 card available + make it a opt out setting if people prefer
* `5d142349f` (2026-09-22 por **PvtVoid**) — Add Vynnset "always pay life" gem toggle option
* `4583344d6` (2026-09-22 por **PvtVoid**) — Skip Katsu popUp if he doesn't have 0 cost cards in hand
* `2b3d9879f` (2026-09-22 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `635559c17` (2026-09-22 por **Paul Gibby**) — fix mark of the funnel web
* `bb42be7e9` (2026-09-22 por **PvtVoid**) — Fix missing bans
* `305e2088c` (2026-09-22 por **PvtVoid**) — Update LinkDeckbuilderAPI.php
* `4e16b704a` (2026-09-22 por **PvtVoid**) — Fix Amulet of Ice ban missing pitch value
* `bd8aa17fa` (2026-09-22 por **PvtVoid**) — Fix fact_finding_mission cardID
* `49ed2efad` (2026-09-22 por **PvtVoid**) — golden_skull_red doesn't exist
* `271e0c46c` (2026-09-22 por **PvtVoid**) — Fix issue with apostrophes in the ban list. People could join with Krakens CC for example
* `05d464958` (2026-09-22 por **PvtVoid**) — Make Korshem not manual
* `5cc1bbe64` (2026-09-22 por **Paul Gibby**) — begin redoing shadowrealm horror
* `7e8ecdcea` (2026-09-22 por **Paul Gibby**) — re-add contracts completed
* `b55723012` (2026-09-22 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `581f7f25f` (2026-09-22 por **Paul Gibby**) — disable contract tracking for now
* `7d9c293b6` (2026-09-22 por **PvtVoid**) — Update StatFunctions.php
* `c8731afea` (2026-09-22 por **PvtVoid**) — Contract Completed Stats
* `3147616c2` (2026-09-22 por **PvtVoid**) — Refactor Talisman of Featherfoot trigger
* `030166343` (2026-09-22 por **PvtVoid**) — Rework Escalate Bloodshed as triggers
* `42eaef795` (2026-09-22 por **PvtVoid**) — Fix tokens going on top of deck not ceasing to exists
* `9086dfb38` (2026-09-21 por **Paul Gibby**) — refactor deadwood rumbler
* `7b619fcca` (2026-09-21 por **Paul Gibby**) — fix beaming bravado with goldfin harpoon
* `1f1572a1b` (2026-09-21 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `b2590046e` (2026-09-21 por **Paul Gibby**) — fix pulsewave harpoon interaction with diabolic offering
* `203218302` (2026-09-21 por **PvtVoid**) — Revert "Stop Arcane hit effects when game is over"
* `e860933d3` (2026-09-21 por **PvtVoid**) — Stop Arcane hit effects when game is over
* `bfd1e86eb` (2026-09-21 por **PvtVoid**) — Fix cachedPreBlockValue being overwritten for the attacking player
* `bf601be15` (2026-09-20 por **Paul Gibby**) — refactor bramble spark
* `76089b624` (2026-09-20 por **Paul Gibby**) — make restless templar trigger first
* `3a8eb1485` (2026-09-20 por **Paul Gibby**) — fix peak power with kayo
* `6fd284680` (2026-09-20 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `bca0c2bd5` (2026-09-20 por **Paul Gibby**) — refactor art of the dragon claw
* `01d353604` (2026-09-20 por **PvtVoid**) — More alt arts
* `28ce884df` (2026-09-20 por **PvtVoid**) — Add NoFirst option to stats so people can include turn 0 if they want
* `f0edf9610` (2026-09-20 por **PvtVoid**) — Refactor ApiBootstrap and MetafyQueries
* `88241901d` (2026-09-20 por **PvtVoid**) — Add ApplyBasePowerSetEffect so card that change base power at only hardcoded once
* `28101647f` (2026-09-20 por **PvtVoid**) — Reuse parsed cache fields
* `5d6b65985` (2026-09-19 por **Paul Gibby**) — update indicator for go again to work with hypothermia (and refactor razor reflex)
* `f25b59e59` (2026-09-19 por **Paul Gibby**) — disable baalghor while he's sleeping
* `6a4f4a0a6` (2026-09-19 por **Paul Gibby**) — fix checking for whether the ally target is still there when dealing damage
* `f28605235` (2026-09-19 por **Paul Gibby**) — fix headstrong stampede and kayo
* `8a301b9d8` (2026-09-19 por **Paul Gibby**) — fix meet madness roll
* `57aebcf00` (2026-09-18 por **Paul Gibby**) — add gem to hex gauntlet
* `70b506df8` (2026-09-18 por **Paul Gibby**) — update Deal2OrDiscard to be more obvious
* `71aad7820` (2026-09-18 por **PvtVoid**) — Fix cloacked equipments showing in pre-game
* `11c24e41b` (2026-09-18 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `e02db35e1` (2026-09-18 por **Paul Gibby**) — fix art of the dragon scale destroying equipment
* `e3ba0cbaa` (2026-09-18 por **PvtVoid**) — Refactor RecordReplayStep
* `54240b552` (2026-09-18 por **PvtVoid**) — Refactor WTR WeaponAttackTargetCards
* `d86924916` (2026-09-18 por **PvtVoid**) — Refactor conditional dominate cards and cards needing ash as target
* `52b5be5dd` (2026-09-18 por **PvtVoid**) — Remove duplicated Character class
* `1d408378e` (2026-09-18 por **PvtVoid**) — Refactor GetRelativeMZZone
* `681e25244` (2026-09-18 por **PvtVoid**) — Refactor BuildMyGamestate
* `a94a9edb1` (2026-09-18 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `4caab6133` (2026-09-18 por **Paul Gibby**) — move banish permission effect checking to be after the NAA shortcut
* `d607e7454` (2026-09-18 por **PvtVoid**) — Show equipped arena cards on hero + remove logs
* `2f0c54388` (2026-09-18 por **PvtVoid**) — Match capitalization to other labels
* `34f8917c4` (2026-09-18 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `be959ce55` (2026-09-18 por **Paul Gibby**) — mark blocking equippment in CHOOSEMULTIZONE
* `6c9fe7b75` (2026-09-18 por **PvtVoid**) — PHP performance improvement
* `637b7ca0b` (2026-09-18 por **PvtVoid**) — Darken Shuko when it's buff has been used
* `a5a4b3fb0` (2026-09-18 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `f0770b09b` (2026-09-18 por **PvtVoid**) — SettingValue functions
* `52ade737f` (2026-09-18 por **Paul Gibby**) — refactor moon wish
* `4dbe4323a` (2026-09-18 por **Paul Gibby**) — add log message for feeding blasmo
* `dadca3faa` (2026-09-18 por **Paul Gibby**) — fix Liars charm to not be subsequent
* `bf4ecf7a5` (2026-09-18 por **Paul Gibby**) — rework quicken to be a proper trigger
* `556aef89d` (2026-09-18 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `115dfa7ff` (2026-09-18 por **Paul Gibby**) — refactor art of the dragon scale with nitro mechanoid
* `95a5fa43a` (2026-09-18 por **PvtVoid**) — Don't WriteLog life lost if you didn't lose life
* `d8d44aac9` (2026-09-18 por **PvtVoid**) — Merge FormatName and FormatCode to 1 function
* `867ca5698` (2026-09-18 por **PvtVoid**) — Fix broken stale composer.lock
* `0aab8e3bf` (2026-09-18 por **PvtVoid**) — Update GetHeroMastery.php
* `b0a9359cf` (2026-09-18 por **PvtVoid**) — Update mastery in-game and lobby + subcards counters hidden
* `7f5dca5a4` (2026-09-17 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `d0a388424` (2026-09-17 por **Paul Gibby**) — fix where stolen allies go when they die
* `40efe1a4a` (2026-09-17 por **PvtVoid**) — Actually fix the stats recording for Shuko
* `2549fe704` (2026-09-17 por **PvtVoid**) — Add back stats for Shuko + fix typo
* `15042e484` (2026-09-17 por **Paul Gibby**) — rework tiger stripe shuko
* `d49e77850` (2026-09-17 por **Paul Gibby**) — more general fix for star struck
* `630976c31` (2026-09-17 por **Paul Gibby**) — fix star struck interaction with reality refractor
* `b4ab8f947` (2026-09-17 por **Paul Gibby**) — mark shadowrealm strength blues setid
* `db70f4815` (2026-09-17 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `61832b445` (2026-09-17 por **Paul Gibby**) — fix minerva themis
* `82a50a5b5` (2026-09-17 por **PvtVoid**) — Fix php error log
* `3c0656a81` (2026-09-17 por **PvtVoid**) — Update SubmitSideboard.php
* `97bd12054` (2026-09-17 por **Paul Gibby**) — mark IAR cards as legal
* `c56ff32c8` (2026-09-17 por **PvtVoid**) — Manual surge creation for Valda
* `a5f0fe421` (2026-09-17 por **PvtVoid**) — Hide deck tab on pre-selection
* `205fbf94e` (2026-09-17 por **PvtVoid**) — Update GetLobbyRefresh.php
* `d3d3b913a` (2026-09-17 por **PvtVoid**) — Dont update the arena cards with matchup button after locking it in
* `bab529fe0` (2026-09-17 por **PvtVoid**) — Update banned cards
* `86a209719` (2026-09-17 por **PvtVoid**) — New pre-game procedure
* `17bb2d8e1` (2026-09-16 por **Paul Gibby**) — fix cintari saber interaction with mirage
* `9c89914b3` (2026-09-16 por **Paul Gibby**) — fix IsWeaponAttack
* `b40176acc` (2026-09-16 por **Paul Gibby**) — explicitly set cleave the heavens effect source
* `1e9412aa2` (2026-09-16 por **Paul Gibby**) — redo glisten
* `ce312b9ea` (2026-09-16 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `fd8d356b7` (2026-09-16 por **Paul Gibby**) — refactor some evo cards to be attack triggers
* `64a678965` (2026-09-16 por **PvtVoid**) — ShowLayerGoAgain setting
* `90b12d759` (2026-09-16 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `37643372e` (2026-09-16 por **Paul Gibby**) — update repentance to have a gem
* `e5f491ab6` (2026-09-16 por **PvtVoid**) — Show go again on layer only on attacks
* `888e06d7e` (2026-09-16 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `2545e9504` (2026-09-16 por **PvtVoid**) — Fix HasBloodDebt flashing when under the effect of Levia Redeemed based on currentPlayer
* `f2bc49263` (2026-09-16 por **Paul Gibby**) — fix context on cleave
* `d33b767cc` (2026-09-16 por **Paul Gibby**) — clean up DRE to track banisher correctly
* `43d05a5a5` (2026-09-16 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `d53dfd3fb` (2026-09-16 por **Paul Gibby**) — allow quickdodge flexors under corrupt and conquer
* `b9f584b11` (2026-09-16 por **PvtVoid**) — minor php performance improvements
* `6eccc9628` (2026-09-16 por **PvtVoid**) — reapply with frontend
* `c268d4038` (2026-09-16 por **PvtVoid**) — Try to force refresh
* `c4fcad41e` (2026-09-16 por **PvtVoid**) — Revert "Add SettingsPieces to prevent error on settings during transfer"
* `363112673` (2026-09-16 por **PvtVoid**) — Add SettingsPieces to prevent error on settings during transfer
* `0ab0ed838` (2026-09-16 por **PvtVoid**) — Show go again on layer
* `310dfb756` (2026-09-16 por **PvtVoid**) — Add StripCardIDSuffix function
* `ad3cb7539` (2026-09-16 por **PvtVoid**) — Remove unused global variables
* `4545bc20c` (2026-09-15 por **PvtVoid**) — More performance improvements in BE
* `eb2e9b99a` (2026-09-15 por **PvtVoid**) — Improve altArt path performances
* `a8db8092c` (2026-09-15 por **PvtVoid**) — More loops performance improvements
* `ed4fa8688` (2026-09-15 por **PvtVoid**) — Another batch of moving functions out of loop or call them once instead of multiple times
* `4ebda11b1` (2026-09-15 por **Paul Gibby**) — fix potential errors in ShadowResist
* `9ae137c55` (2026-09-15 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `0ec940385` (2026-09-15 por **Paul Gibby**) — database update with error fixes
* `5372234cf` (2026-09-15 por **PvtVoid**) — More php improvements and functions out of loops
* `b5cf9df05` (2026-09-15 por **PvtVoid**) — Add Boltyn logic to the bots
* `ccb17c1d7` (2026-09-15 por **Paul Gibby**) — refactor soul harvest
* `61a55546e` (2026-09-15 por **Paul Gibby**) — fix meet madness to work with contracts
* `504f53987` (2026-09-15 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `c1bc430b8` (2026-09-15 por **Paul Gibby**) — really ddisable rally the shadow horde on past chain links
* `69021961b` (2026-09-15 por **PvtVoid**) — Move more stuff from loops for php performance improvements
* `96fb44c3d` (2026-09-15 por **PvtVoid**) — Revert "Make replay links more visually attractive"
* `b7e5e5c3d` (2026-09-15 por **PvtVoid**) — Make replay links more visually attractive
* `f98a1b4a1` (2026-09-15 por **PvtVoid**) — Make settings work across devices
* `7629741ce` (2026-09-15 por **PvtVoid**) — Allow users to turn on/off all gates/auras gems at once
* `1c948bf6c` (2026-09-15 por **PvtVoid**) — More PHP performance improvements
* `cd222aa5a` (2026-09-15 por **PvtVoid**) — Fix Headbanging
* `a5f1679e4` (2026-09-14 por **Paul Gibby**) — fix solforge gauntlet
* `fcb8740db` (2026-09-14 por **PvtVoid**) — Merge pull request #1417 from BennyTheMemer/log-hero-transforms
* `4b808fb40` (2026-09-14 por **PvtVoid**) — Php performance improvements
* `cf6e82d63` (2026-09-14 por **Bernardo Alves**) — log hero transforms in the card turn log
* `2f65648b8` (2026-09-14 por **Paul Gibby**) — disable past chain link activation for rally the shadow horde
* `9f458d17f` (2026-09-14 por **Paul Gibby**) — refactor breakwater undertow
* `7be32285c` (2026-09-14 por **Paul Gibby**) — fix diabolic offering
* `aea806d68` (2026-09-14 por **Paul Gibby**) — fix some more contract cards
* `76ecd70eb` (2026-09-14 por **Paul Gibby**) — add teammate to the Red Line
* `381f1c1ad` (2026-09-14 por **Paul Gibby**) — fix go again on midas touch played at instant speed
* `dc9d9e0f3` (2026-09-14 por **Paul Gibby**) — fix excessive bloodloss effect controller
* `e4b4280b7` (2026-09-14 por **Paul Gibby**) — fix viserai and amnesia
* `747ab65b8` (2026-09-14 por **PvtVoid**) — Fix turn 0 stats
* `75eceb237` (2026-09-14 por **PvtVoid**) — Update IARCards.php
* `936fad4a0` (2026-09-14 por **PvtVoid**) — Add module for paying for d.react (Ataya) for bot
* `ceb7e30c1` (2026-09-14 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `a17d5d38c` (2026-09-14 por **PvtVoid**) — Revert "Fix Tip the Barkeep always going to the bottom of the deck"
* `1c2e142e2` (2026-09-13 por **Paul Gibby**) — fix wind slicer
* `69943441f` (2026-09-13 por **Paul Gibby**) — give levia a new class state to track 6 power cards put into her banish
* `779e8a655` (2026-09-13 por **Paul Gibby**) — fix hiss red
* `6b90ce5d2` (2026-09-13 por **Paul Gibby**) — fix beckoning mistblade
* `833438d63` (2026-09-13 por **Paul Gibby**) — fix leave no witnesses banisher
* `30bdcc458` (2026-09-13 por **Paul Gibby**) — fix hit the gas with non-red hypepr drivers
* `67c804b92` (2026-09-13 por **Paul Gibby**) — fix contact banisher tracking
* `d5630d506` (2026-09-13 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `7cb584d95` (2026-09-13 por **Paul Gibby**) — fix interaction between red lure harpoon and levia's new cards
* `6a94b0d61` (2026-09-14 por **PvtVoid**) — Auto pass pay popUp (e.g. Grains of Bloodspill) if the user has no floating resources and no cards in hand
* `793963827` (2026-09-14 por **PvtVoid**) — Revert "An untapped Hook skips the destroy check entirely. Hard to reach today, but future proof"
* `4afa9eb9b` (2026-09-14 por **PvtVoid**) — An untapped Hook skips the destroy check entirely. Hard to reach today, but future proof
* `d23a67a9f` (2026-09-14 por **PvtVoid**) — Fix Throw Caution to the Wind giving negative prevention if revealing a goldfin harpoon
* `2cde32dbd` (2026-09-14 por **PvtVoid**) — Fix Chart the High Seas comparing an imploded string to an it. php warning
* `54975398f` (2026-09-14 por **PvtVoid**) — Move Jolly Bludger elseif ($from == "COMBATCHAINATTACKS") early. It was unreachable
* `3b05a31ff` (2026-09-14 por **PvtVoid**) — Make Cloud City Steamboat ability type works like Cogwerx Zeppelin and others like that
* `22edc9d4c` (2026-09-14 por **PvtVoid**) — Fix Tip the Barkeep always going to the bottom of the deck
* `cc38727c6` (2026-09-14 por **PvtVoid**) — Fix Money or Your Life if the opponent has 1 gold and you are a thief.
* `75dacaf83` (2026-09-13 por **Paul Gibby**) — fix permanent interment blue power
* `49b596a09` (2026-09-13 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `a3b3bfb63` (2026-09-13 por **Paul Gibby**) — fix meld cards interaction withh warmongers
* `bb3b7916a` (2026-09-13 por **PvtVoid**) — Add a "always wager" gem to Olympia
* `262de8753` (2026-09-13 por **PvtVoid**) — Put a empty deck guard on Scrub the Deck
* `7fb228a37` (2026-09-13 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `650b9e65a` (2026-09-13 por **Paul Gibby**) — fix wind cutter finding non-shuriken items
* `450f31011` (2026-09-13 por **PvtVoid**) — Add Manual Valiant Dynamo setting
* `87d1b47df` (2026-09-13 por **PvtVoid**) — Fix rematch in single player not working
* `c41518918` (2026-09-13 por **PvtVoid**) — Update IraCC.txt
* `7004cae18` (2026-09-13 por **PvtVoid**) — Properly skip rust counters against AI
* `475aed1ce` (2026-09-13 por **Paul Gibby**) — fix violent gusto interactions with sinchants
* `ae229a5b8` (2026-09-13 por **Paul Gibby**) — make grasp of the darknight not contingent on the opt
* `3c42ffaab` (2026-09-13 por **Paul Gibby**) — fix rake over the coals with shurikens
* `d264a74e9` (2026-09-13 por **Paul Gibby**) — remove debug line
* `11dbda17e` (2026-09-13 por **Paul Gibby**) — refactor prismatic leyline
* `6b9afa2a5` (2026-09-13 por **Paul Gibby**) — make spreading flames work with attacking items
* `7ebabb4b9` (2026-09-13 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `f740cde82` (2026-09-13 por **Paul Gibby**) — fix exposed to the elements
* `e5ad3717a` (2026-09-13 por **PvtVoid**) — Paris alt arts
* `ad7faebe1` (2026-09-13 por **PvtVoid**) — Hoarding of Denial counts the wrong cards
* `75d0edc25` (2026-09-13 por **PvtVoid**) — Daily Grind trigger once if there's two copies
* `3135113b3` (2026-09-13 por **PvtVoid**) — Fix Break Stature to work in current turn too
* `eac8fb8de` (2026-09-13 por **PvtVoid**) — Update Stack.php
* `67b0a449c` (2026-09-13 por **PvtVoid**) — Give sunkwater equipment +1 until the end of turn instead of only on the chainlink
* `f7a149d1e` (2026-09-13 por **PvtVoid**) — Add current turn to Annexation of all things in case of go again
* `3fd75720e` (2026-09-13 por **PvtVoid**) — Fix cards destroying auras not being able to target auras on the stack
* `d80f8f669` (2026-09-13 por **PvtVoid**) — Add missing player variable for Crash and Bash
* `cd4e143ba` (2026-09-13 por **PvtVoid**) — Fix Restless drawing if you have an empty hand
* `e5363e0a9` (2026-09-13 por **PvtVoid**) — Update IARCards.php
* `f71f01301` (2026-09-13 por **PvtVoid**) — Fix Head Banging being able to trigger twice a turn
* `e0522bd84` (2026-09-13 por **PvtVoid**) — Make all 3 marks use the same OriginUniqueID
* `af0a8579c` (2026-09-13 por **PvtVoid**) — Fix missing return
* `cca9d2907` (2026-09-13 por **PvtVoid**) — Fix index looking for string instead of int
* `cd0b155a4` (2026-09-13 por **PvtVoid**) — Fix missing parenthesis
* `65156d54d` (2026-09-13 por **PvtVoid**) — Fix suspense destroy trigger not re-checking counters on resolution
* `b0460fbd6` (2026-09-13 por **PvtVoid**) — RemoveSuspense mishandles combat-chain indices
* `b7b03df0a` (2026-09-13 por **PvtVoid**) — Who Blinks First should look at your own aura if you are a guardian hero
* `42e4ce0dc` (2026-09-13 por **PvtVoid**) — Pas proper layer to Not so Tuff
* `7bc45431c` (2026-09-13 por **PvtVoid**) — Fix Hit the Gas can re-flip already face-down Hyper Drivers
* `d3d2747c0` (2026-09-13 por **PvtVoid**) — Fix cards destroying tokens not checking your own
* `cd1afa463` (2026-09-13 por **PvtVoid**) — Fix Liars Charm context
* `a13c15f73` (2026-09-13 por **PvtVoid**) — Fix Unwavering Resolve checking for more than 3 instead of 3 or more
* `7107e6161` (2026-09-13 por **PvtVoid**) — Fix FIght Fair to check uniqueID
* `b051e1091` (2026-09-13 por **PvtVoid**) — Fix Kick the hornets typo
* `ee691d75c` (2026-09-13 por **PvtVoid**) — Fix Turn the Crowd Grateful booing instead of cheering
* `617df0fd5` (2026-09-13 por **PvtVoid**) — Fix Fight Dirty typo
* `e7e845acc` (2026-09-13 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `6bab5797d` (2026-09-13 por **PvtVoid**) — Fix Play () typo and refactor functions used multiple times
* `a3415645d` (2026-09-13 por **PvtVoid**) — Fix Play () typo
* `c953170bc` (2026-09-13 por **PvtVoid**) — Refactor isActivated from Play()
* `8dafdf859` (2026-09-13 por **PvtVoid**) — Fix php error logs
* `258df5e54` (2026-09-12 por **Paul Gibby**) — fix current effect damage prevention amount against heroes with non-physical damage
* `4b840e179` (2026-09-12 por **Paul Gibby**) — disable rally the coast/rearguard on past chain links for now
* `ffc38624e` (2026-09-12 por **Paul Gibby**) — split prevention amount between heroes and allies
* `9eb7ef60b` (2026-09-12 por **Paul Gibby**) — make liars charm discard more obvious
* `e03aebb31` (2026-09-12 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `83fda5b26` (2026-09-12 por **Paul Gibby**) — make enshrine sin not contingent on the opt
* `b5ccc8bc4` (2026-09-12 por **OotTheMonk**) — Return top spectators
* `71fded80a` (2026-09-12 por **Paul Gibby**) — disable limited macro
* `f904eaf26` (2026-09-12 por **Paul Gibby**) — change how physical prevention is tracked
* `893f4d721` (2026-09-12 por **Paul Gibby**) — generated database cleanup
* `5f44abd50` (2026-09-12 por **Paul Gibby**) — allow hooves of the shadow beast to trigger on either players' turn
* `a08dde0ea` (2026-09-12 por **Paul Gibby**) — fix (and refactor) arc ramp
* `51f2d57e7` (2026-09-12 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `8f6657741` (2026-09-12 por **Paul Gibby**) — manual stats for dark arcanite set
* `f92346195` (2026-09-12 por **PvtVoid**) — Fix php error logs
* `6d51d9f24` (2026-09-12 por **PvtVoid**) — Fix Leyline with the new Heave
* `9c51bfc92` (2026-09-12 por **PvtVoid**) — Become the bottle can name itself
* `529d43dd1` (2026-09-12 por **PvtVoid**) — Snarky Prick isn't optional
* `779f8305a` (2026-09-12 por **PvtVoid**) — Fix minor typo on Wind Cutter
* `520748800` (2026-09-12 por **PvtVoid**) — Remove May ability from Recede to Mistform
* `277f8ddaf` (2026-09-12 por **PvtVoid**) — Let Ransack and Raze target a landmark
* `e1b03086c` (2026-09-12 por **PvtVoid**) — Sigil of Silphiadae leave play wasn't passable
* `529936838` (2026-09-12 por **PvtVoid**) — Let you target a hero with Laden with Frost
* `b573a0103` (2026-09-12 por **PvtVoid**) — Make Teklo Trebuchet affecting the next attack even on a different combat chain
* `adfe381b7` (2026-09-12 por **PvtVoid**) — Move Verdant Tide below Ripple Away so Ripple Away can affect it
* `59a86fc0d` (2026-09-12 por **PvtVoid**) — Apply Herald of Victoria -1 to defending cards
* `6a4f7d1f3` (2026-09-12 por **PvtVoid**) — Put mbrio buff even if you activate it before blocking
* `f5c70cf7f` (2026-09-12 por **PvtVoid**) — Don't count facedown cards in banish for effect like Well Grounded, Decompose cards, etc. Now relevant with new Viserai card
* `fdab4abaa` (2026-09-12 por **PvtVoid**) — Fix Phoenix Bannerman not shuffling your deck on fail to find
* `67f9cea85` (2026-09-12 por **PvtVoid**) — Fix php warning on Conquer the Icy Terrain in case 2 of them hits
* `1ef0e3981` (2026-09-12 por **PvtVoid**) — Fix Dyed Silk Sleeves never clearing its effect
* `a272a76f5` (2026-09-12 por **PvtVoid**) — Fix auras using start of turn phase instead of the beginning action phase (Can hold priority)
* `7ba107e16` (2026-09-12 por **PvtVoid**) — Fix Farflight Longbow being usable while tapped
* `902fb1871` (2026-09-12 por **PvtVoid**) — Fix Tempest Dancers only triggering when destroyed (in case it gets banished)
* `f185909ff` (2026-09-12 por **PvtVoid**) — Fix Tentacular Toll cardID for yellow and blue
* `ca49cc5fb` (2026-09-12 por **PvtVoid**) — Fix Burnished Bunkerplate restriction
* `073e5acd9` (2026-09-12 por **PvtVoid**) — Fix Bolt'n Boots arrow restriction
* `e9a36482c` (2026-09-12 por **PvtVoid**) — Remove duplicated gloves_of_azure_waves class
* `2968bef7e` (2026-09-12 por **PvtVoid**) — Fix Gloves of Azure Waves typo
* `d71a47d27` (2026-09-12 por **PvtVoid**) — Fix Spellbane Trap yellow giving +3 instead of +2
* `d56941206` (2026-09-12 por **PvtVoid**) — Clean-up unused code
* `041962651` (2026-09-12 por **PvtVoid**) — Fix Arc Ramp typo
* `b0dd00c18` (2026-09-12 por **PvtVoid**) — Fix Omnious Excavation logs
* `8f088f3b2` (2026-09-12 por **PvtVoid**) — Voltbound Duality red was using a different damage source than yellow/blue
* `b4616c622` (2026-09-12 por **PvtVoid**) — Fix Caress the Reaper and Leech cards triggering on damage dealt to allies. Should be only when damage dealt to a hero
* `9cf020e6e` (2026-09-12 por **PvtVoid**) — Fix Glide Through Starlight not checking if the damage is unpreventable
* `cd3d78b9a` (2026-09-12 por **PvtVoid**) — Add missing check to Arcanic Reproach so it doesn't trigger on self inflicted damage
* `898338ec6` (2026-09-12 por **PvtVoid**) — Add Lightning check to Snap Fingers
* `169bc5c2e` (2026-09-12 por **PvtVoid**) — Fix Flow Through doing nothing when played on the layer step
* `4e11dc69e` (2026-09-12 por **PvtVoid**) — Add destroyedBy to aura being destroyed. Card like Astral Strike count if you destroyed you opponeng lightning flow and should be active instead of checking only your own you destroyed
* `19cee3510` (2026-09-12 por **PvtVoid**) — Fix Fortitude of Anvilheim loop variable being mixed up
* `df269c39b` (2026-09-12 por **PvtVoid**) — Fix Olde Leather counting attacks against allies as attacks against the hero
* `12ae11387` (2026-09-12 por **PvtVoid**) — Under Amnesia you cannot choose nameless cards from Lessons Learned
* `ad34fbb6a` (2026-09-12 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `274c77de1` (2026-09-12 por **PvtVoid**) — Fix Shove off to allow to return cards to hand from previous chain links
* `09b9cb55a` (2026-09-12 por **PvtVoid**) — Fix Twart fatal error on $Weapon->NumPowerCounters() if not blocking a weapon
* `b4e445faf` (2026-09-12 por **PvtVoid**) — Fix Twart fatal error on $Weapon->NumPowerCounters() if not blocking a weapon
* `2d588ed9a` (2026-09-12 por **PvtVoid**) — Fix Shove off to allow to return cards to hand from previous chain links
* `b536d8e0b` (2026-09-12 por **PvtVoid**) — Fix A Moment's Peace not letting the player attacking allies/spectra/etc
* `68a481a8a` (2026-09-12 por **PvtVoid**) — Fix Off Beat not letting your destroy tokens from opponents
* `94886e73d` (2026-09-12 por **PvtVoid**) — Fix Terms of Combat drawing you cards if the effect is active and you aren't attacking with a weapon.
* `22c903a50` (2026-09-12 por **PvtVoid**) — Fix Blunt Retort being a "may" effect and not mandatory
* `b56359288` (2026-09-12 por **PvtVoid**) — Update stats and remove sense weakness from dmg prevented
* `981711a19` (2026-09-12 por **PvtVoid**) — Fix lose health in stats
* `85b805fb4` (2026-09-12 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `d1a36bcef` (2026-09-11 por **Paul Gibby**) — step through realms block fix
* `0231047c0` (2026-09-11 por **Paul Gibby**) — fix devouring doomwake banishing cards into the wrong zone
* `971f6eacc` (2026-09-11 por **Paul Gibby**) — fix promise of power not removing
* `223f9d2f5` (2026-09-11 por **Paul Gibby**) — fix promise of power
* `73b7e6416` (2026-09-11 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `4ef98d370` (2026-09-11 por **PvtVoid**) — Don't close the game if someone is deck organizing
* `cf9de09b3` (2026-09-11 por **Paul Gibby**) — fix default banisher
* `1fefc7d9c` (2026-09-11 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `90c35f81b` (2026-09-11 por **Paul Gibby**) — allow defensive cards to be activated on past chain links
* `6254310e1` (2026-09-11 por **PvtVoid**) — Update BotLogic.php
* `2148d6b0f` (2026-09-11 por **PvtVoid**) — Some bot improvements/changes
* `b5118e1b8` (2026-09-11 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `18f77bb88` (2026-09-11 por **PvtVoid**) — New alt arts
* `1dd6851c0` (2026-09-11 por **PvtVoid**) — Fix combat dummy targeting
* `34b3ea716` (2026-09-11 por **Paul Gibby**) — consuming appetite go again fix
* `e7a51677d` (2026-09-11 por **Paul Gibby**) — remove go again from feasting shadowbeast
* `04395044b` (2026-09-11 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `a194da3a1` (2026-09-11 por **Paul Gibby**) — fix shadowrealm swiftness
* `b8c36cecf` (2026-09-11 por **PvtVoid**) — Rework the single player bots
* `652bd6324` (2026-09-11 por **Paul Gibby**) — clean up blasmo clearing interface
* `6413d5f32` (2026-09-11 por **Paul Gibby**) — remove debug lines
* `39b97a2f1` (2026-09-11 por **Paul Gibby**) — fix blasmo ability refreshing when you make a new blasmo
* `8fdc099dc` (2026-09-11 por **Paul Gibby**) — fix cleave the heavens block value
* `3f2114ba8` (2026-09-11 por **Paul Gibby**) — better fix for modifiedpowervalue
* `a5f5bdaf1` (2026-09-11 por **Paul Gibby**) — fix modified PowerValue with base checks
* `334818634` (2026-09-11 por **Paul Gibby**) — fix ingest the unknown
* `a5e66c977` (2026-09-11 por **PvtVoid**) — Fix Mutual Sacrifice wrong player ID, Apex Buster not re-checking its target on resolution and couple of cards not using ModifiedPowerValue
* `765ff7c05` (2026-09-11 por **Paul Gibby**) — Make devouring doomwake work on past link defending cards
* `d3681565f` (2026-09-11 por **Paul Gibby**) — include omn cards
* `73407869a` (2026-09-11 por **Paul Gibby**) — fix fresh from the forge
* `c501370c4` (2026-09-11 por **Paul Gibby**) — rework exposed to the elements and fix interaction with skullcap
* `1a7e1455a` (2026-09-11 por **PvtVoid**) — Permanent Interment fix
* `118dc08fa` (2026-09-11 por **PvtVoid**) — Dam the Shadowake bug fix
* `c6594cdf0` (2026-09-11 por **PvtVoid**) — Enshrine Sin
* `af15692ca` (2026-09-11 por **PvtVoid**) — Hoodwink, Fresh from the Forge, Wind Slicer and Permanent Interment
* `6dbcf446a` (2026-09-11 por **PvtVoid**) — Abyssal, i'Arathael, Whispers Within, Cogwerx Prong Bot and Favorable Winds
* `e9342844d` (2026-09-11 por **PvtVoid**) — Add Commit to Corruption block value
* `51d383de7` (2026-09-11 por **PvtVoid**) — Rise to the challenge and Rocktop Bellow
* `afc8c2938` (2026-09-11 por **PvtVoid**) — Step Through the Realms, Rally the Shadow Horde and Corpse Cover
* `a36da3564` (2026-09-11 por **PvtVoid**) — Shadowake GloomBlade
* `370002e32` (2026-09-11 por **PvtVoid**) — promise_of_power_yellow
* `1b9bcdff4` (2026-09-11 por **PvtVoid**) — More cards
* `139a0c4a0` (2026-09-11 por **PvtVoid**) — Reverse $amount and $player in GainRessources so it matches the order of other Gain/Lose functions
* `7abe30f86` (2026-09-11 por **PvtVoid**) — Shadow brute cards
* `a95b081e2` (2026-09-11 por **PvtVoid**) — Update docker-compose.yml
* `4cbd8fec9` (2026-09-11 por **PvtVoid**) — rumbling_hunger
* `bd55c7325` (2026-09-11 por **PvtVoid**) — banneret_of_swordsmanship_yellow
* `cb1645ef0` (2026-09-11 por **PvtVoid**) — Database update
* `e6b31c238` (2026-09-11 por **PvtVoid**) — Arcanite equipments
* `a275a0896` (2026-09-10 por **Paul Gibby**) — generated pull and cleanup
* `2bc0f0910` (2026-09-10 por **Paul Gibby**) — disable undo limit in bot games
* `f989dfb4d` (2026-09-10 por **Paul Gibby**) — make baalghor work for their opponent's stolen cards
* `0106532ec` (2026-09-10 por **PvtVoid**) — appalling_bearers display leftover prevention
* `f83f6fcd4` (2026-09-10 por **PvtVoid**) — Display how much is left of prevention on Fallen Herald
* `eb3f1c51f` (2026-09-10 por **Paul Gibby**) — rework diabolic offering
* `8e123d8e2` (2026-09-10 por **Paul Gibby**) — remove debug line
* `39429b0c4` (2026-09-10 por **Paul Gibby**) — refactor courage
* `ecb408ffd` (2026-09-10 por **PvtVoid**) — Add arcane threatened to allies in stats
* `8ce3d5f9a` (2026-09-10 por **PvtVoid**) — Add log and count to forbidden_harvest_yellow
* `ce68296fa` (2026-09-10 por **Paul Gibby**) — make bloodsong gloomblade targeting optional
* `dcaa56dad` (2026-09-10 por **Paul Gibby**) — fix shadow resist talent checking
* `6714230e2` (2026-09-10 por **Paul Gibby**) — remove error log message
* `d9cb56a32` (2026-09-10 por **Paul Gibby**) — add log message
* `d3a27bf62` (2026-09-10 por **Paul Gibby**) — better fix notice
* `27716bdc4` (2026-09-10 por **Paul Gibby**) — fix notice
* `5dd75c4cd` (2026-09-10 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `32dd19172` (2026-09-10 por **Paul Gibby**) — fix fallen herald blood debt
* `0fe0c784c` (2026-09-10 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `6ad61e120` (2026-09-10 por **PvtVoid**) — Couple minor changes
* `5d99baa76` (2026-09-10 por **Paul Gibby**) — shadow resist cards
* `6a5404df3` (2026-09-10 por **Paul Gibby**) — Merge branch 'main' into shadow-resist
* `5522b54fb` (2026-09-10 por **Paul Gibby**) — fix fallen herald talent
* `0f5d77e6f` (2026-09-10 por **Paul Gibby**) — add missing colors, fallen herald, organize armory deck cards
* `16ad96e05` (2026-09-10 por **PvtVoid**) — Fix php error logs
* `86330f9d2` (2026-09-10 por **PvtVoid**) — Fix deck organizer bug
* `9b0bd0935` (2026-09-10 por **PvtVoid**) — Remove ReissueUndoRequestWithReason
* `ee4ce3449` (2026-09-10 por **PvtVoid**) — Add manual mode options
* `8391ea7c6` (2026-09-09 por **Paul Gibby**) — Dam the Shadowake
* `fb57d4954` (2026-09-09 por **Paul Gibby**) — first attempt at making shadow resist work
* `ec10ccc84` (2026-09-09 por **Paul Gibby**) — fallen herald prototype
* `37ea8ac09` (2026-09-09 por **Paul Gibby**) — fix meet madness and open the gate
* `333155ee3` (2026-09-09 por **Paul Gibby**) — fix viserai and contracts
* `b3eb67db2` (2026-09-09 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `6a6732916` (2026-09-09 por **Paul Gibby**) — return if no ally is created
* `3fc860d2d` (2026-09-09 por **PvtVoid**) — Add AuraDefaultActiveState
* `b7d5db890` (2026-09-09 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `1474ec891` (2026-09-09 por **Paul Gibby**) — show targeted card in graveyard for invert existence
* `d45c0d93d` (2026-09-09 por **PvtVoid**) — Snapshot card to heave at the start of the endphase
* `058178567` (2026-09-09 por **PvtVoid**) — Disguise Heave as Arsenal
* `b0d416432` (2026-09-09 por **PvtVoid**) — Add gate defautl state
* `a01b38940` (2026-09-09 por **Paul Gibby**) — fix bloodfrenzy gloomblade go again
* `3bb973100` (2026-09-09 por **Paul Gibby**) — refactor murmuring gloomblade
* `3da813ac5` (2026-09-09 por **Paul Gibby**) — fix bloodfrenzy gloomblade pitch value
* `8a8ceb07a` (2026-09-09 por **Paul Gibby**) — fix warning in popup
* `f1073c6e3` (2026-09-09 por **Paul Gibby**) — fix warning
* `62fc73119` (2026-09-09 por **Paul Gibby**) — make corrosive space dust interact correctly with chromatic refinement
* `19a6d71e1` (2026-09-09 por **Paul Gibby**) — add malice precon
* `6e585d3fb` (2026-09-08 por **Paul Gibby**) — adding comment
* `39d91cdcc` (2026-09-08 por **Paul Gibby**) — fix rites of nightfall class
* `384cc89bf` (2026-09-08 por **Paul Gibby**) — AMA cards
* `48bbe90ce` (2026-09-08 por **Paul Gibby**) — fix hala with new base card update
* `dcbaf7b6f` (2026-09-08 por **Paul Gibby**) — update trade in to be cleaner
* `323211680` (2026-09-08 por **Paul Gibby**) — attempt to update card objects to better support base cards
* `de885221f` (2026-09-08 por **Paul Gibby**) — best fix for BanishFromHand
* `3bf89006b` (2026-09-08 por **Paul Gibby**) — fix figment of hope talent
* `5462dc414` (2026-09-08 por **PvtVoid**) — Remove more unused files and code
* `dbd8cf95e` (2026-09-08 por **Paul Gibby**) — better fix for shadowpede
* `c0e67a66e` (2026-09-08 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `866ea643e` (2026-09-08 por **Paul Gibby**) — fix BanishFromHand interaction with shhadowpede
* `13712814b` (2026-09-08 por **PvtVoid**) — Add equipment being destroy animation when blocking
* `015849aa7` (2026-09-08 por **Paul Gibby**) — update banish from hand to be more obvious
* `e0bd9768f` (2026-09-08 por **Paul Gibby**) — allow war cry of bellona to choose to banish 0 cards
* `cf8822dc9` (2026-09-08 por **PvtVoid**) — GameUID rematch test
* `9b428e0dc` (2026-09-08 por **PvtVoid**) — Make a checkpoint at start of your turn when you revert
* `d964ad270` (2026-09-08 por **PvtVoid**) — Remove unused code
* `f45e5b99a` (2026-09-08 por **Paul Gibby**) — working trade in refactor
* `bc4817dba` (2026-09-08 por **Paul Gibby**) — Revert "trade in refactor"
* `68abab57b` (2026-09-08 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `fd3844143` (2026-09-08 por **Paul Gibby**) — trade in refactor
* `66e3cce6f` (2026-09-08 por **PvtVoid**) — Remove all unused stuff / roguelike / legacy
* `d7b3d6649` (2026-09-08 por **PvtVoid**) — Refactor json_decode and http_response_code
* `acac59f2e` (2026-09-08 por **PvtVoid**) — Update GetLastActiveGame.php
* `bbc048ab6` (2026-09-08 por **PvtVoid**) — Don't wipe out players seat when games is finish and you refresh
* `ed6806ee1` (2026-09-08 por **PvtVoid**) — Update NetworkingLibraries.php
* `497ffbf7e` (2026-09-08 por **PvtVoid**) — Update manual mode to work with things like Snacth|2
* `cda8b9e7f` (2026-09-07 por **PvtVoid**) — Reduce the amount of "dead" call to APIs\GetLobbyRefresh.php
* `48ccfdcf7` (2026-09-07 por **PvtVoid**) — Refactor CombatChainState
* `37dca3bff` (2026-09-07 por **PvtVoid**) — Refactor GetDamagePreventionWarning
* `edbbf1321` (2026-09-07 por **Paul Gibby**) — add missing blood debt
* `1f15dcf9c` (2026-09-07 por **Paul Gibby**) — fix ripple away interaction with sinchants
* `d6d36e75b` (2026-09-07 por **Paul Gibby**) — more robust fix to mark of ushering
* `732679e23` (2026-09-07 por **PvtVoid**) — Fix Mark of Ushering not being affected by Ripple Away
* `bfcfcc25c` (2026-09-07 por **PvtVoid**) — Reapply "Some more cleanup of unused function_exists functions"
* `e4e01714e` (2026-09-07 por **PvtVoid**) — Fix the issue with previous push and php error logs
* `d665d257a` (2026-09-07 por **PvtVoid**) — Revert "Some more cleanup of unused function_exists functions"
* `b2cf2a12a` (2026-09-07 por **PvtVoid**) — Some more cleanup of unused function_exists functions
* `d65453e89` (2026-09-07 por **PvtVoid**) — Clean-up useless function_exists
* `35c620e76` (2026-09-07 por **PvtVoid**) — Remove Bonne Barrier visual effect
* `c61092f7e` (2026-09-07 por **Paul Gibby**) — bloodfrenzy gloomblade pitch value
* `f04717fd0` (2026-09-07 por **PvtVoid**) — Add a new version to replays to work better for future replays
* `27f081069` (2026-09-07 por **PvtVoid**) — Show attacking ally subcards on the combat chain if there are any
* `7ce6d1ca8` (2026-09-07 por **PvtVoid**) — More refactoring
* `19cbbe288` (2026-09-07 por **PvtVoid**) — Add log to Embraforge
* `97947048b` (2026-09-07 por **PvtVoid**) — Fix Glooblade
* `6edb87dbd` (2026-09-06 por **Paul Gibby**) — fix tome of necrosis with no allies
* `910636668` (2026-09-06 por **Paul Gibby**) — fix corrupted corpse dead threads interaction
* `c384477de` (2026-09-06 por **Paul Gibby**) — vis precon gloomblades
* `d50e861ed` (2026-09-06 por **Paul Gibby**) — fix cleave the heavens
* `4d7c85911` (2026-09-06 por **Paul Gibby**) — refactor draconic targeting attack triggers
* `8dc6fa434` (2026-09-06 por **Paul Gibby**) — fix shadowrealm bloodhound
* `297879adc` (2026-09-06 por **Paul Gibby**) — give shadowrealm cards blood debt
* `5982bcd02` (2026-09-06 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `91dbbea3a` (2026-09-06 por **Paul Gibby**) — gem pack cards
* `d46d49569` (2026-09-06 por **PvtVoid**) — Refactor duplicated SetCombatChainState, PayResourcesFromPool and TryPOSTData
* `239b28a38` (2026-09-06 por **PvtVoid**) — Add "attacking" label to your own allies
* `927849758` (2026-09-06 por **PvtVoid**) — I don't think it's needed from hand
* `82d50e871` (2026-09-06 por **PvtVoid**) — Add Gated label
* `ed57a7380` (2026-09-06 por **PvtVoid**) — Fix Geyser going negative for ever
* `2a45988ee` (2026-09-06 por **PvtVoid**) — Update AllAltArtVariations.php
* `0beadb116` (2026-09-06 por **PvtVoid**) — Show subcards in popups
* `6392b698c` (2026-09-06 por **PvtVoid**) — Show binds overlay in the playerInputPopUp
* `b332ae983` (2026-09-06 por **PvtVoid**) — Add border effect to Phoenix form when 3 phoenix are on the chain and active
* `564220aed` (2026-09-06 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `2f01f2f62` (2026-09-06 por **Paul Gibby**) — fix arknight descendancy power
* `8223a8ec6` (2026-09-06 por **PvtVoid**) — Fix SET_ShortcutAttackThreshold not being restarted properly for both players each turns
* `9e2909432` (2026-09-06 por **Paul Gibby**) — fix sonata dystopia off creepers
* `14ef84ba6` (2026-09-06 por **Paul Gibby**) — shadowrealm jabs
* `4519ef940` (2026-09-06 por **Paul Gibby**) — cleave the heavens prototype
* `99be36b49` (2026-09-06 por **Paul Gibby**) — headstrong stampede prototype
* `b690548f1` (2026-09-06 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `b6045bf4e` (2026-09-06 por **Paul Gibby**) — zombie jabs
* `20446393e` (2026-09-06 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `43ebb6dc8` (2026-09-06 por **PvtVoid**) — Fix binds subcards
* `639b6a4c1` (2026-09-06 por **Paul Gibby**) — breach flesh prototype
* `278d99a3d` (2026-09-06 por **Paul Gibby**) — corporeal chasm prototype
* `a2979466f` (2026-09-06 por **Paul Gibby**) — fix mark power modifiers
* `ad299031f` (2026-09-06 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `3e9426a67` (2026-09-06 por **Paul Gibby**) — forbidden harvest and arknight descendancy
* `bc9165aca` (2026-09-06 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `667c01684` (2026-09-06 por **PvtVoid**) — Update IARCards.php
* `1cbca8101` (2026-09-06 por **Paul Gibby**) — marks
* `f1ba9ab2b` (2026-09-06 por **Paul Gibby**) — brute cards
* `54e445921` (2026-09-06 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `11c89fb80` (2026-09-06 por **Paul Gibby**) — blessing of themis should not work on created cards
* `9aef09e4a` (2026-09-06 por **PvtVoid**) — Use CountAttackingTurns to count turn stats per players instead of currentTurn. Should fix the bugs related to having an extra turn
* `d82240259` (2026-09-06 por **PvtVoid**) — Use GeneratedHasFusion for HasFusion
* `ae751aba8` (2026-09-06 por **PvtVoid**) — Remplace the manually coded simple arcane barrier with the GeneratedArcaneBarrierAmount
* `734f531a0` (2026-09-06 por **PvtVoid**) — Refactor gem check to do all zone in GetLayerGemStatus
* `40d61260e` (2026-09-06 por **PvtVoid**) — Fix art_of_the_dragon_fire_red targeting
* `898b3527f` (2026-09-06 por **PvtVoid**) — Fix Red Hot targeting
* `4215b97ee` (2026-09-06 por **PvtVoid**) — Fix php error logs
* `6cf11db82` (2026-09-05 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `ff5bb3626` (2026-09-05 por **Paul Gibby**) — fix star struck and attack queue attacks
* `c1d9a377e` (2026-09-05 por **PvtVoid**) — Minor logs fixes
* `f6b95c4f1` (2026-09-05 por **PvtVoid**) — channel_stormgarden_yellow hasFlowCounters
* `216208539` (2026-09-05 por **PvtVoid**) — Fix preview.talishar issues
* `26417dc20` (2026-09-05 por **PvtVoid**) — Downgrade minerva
* `dd9452615` (2026-09-05 por **Paul Gibby**) — shadowrealm bloodhound prototype
* `084c0f6e0` (2026-09-05 por **Paul Gibby**) — peak power prototype
* `62cbe4f64` (2026-09-05 por **Paul Gibby**) — downshift the hand that pulls the strings
* `aba3076e7` (2026-09-05 por **Paul Gibby**) — restless templar, looter, and tome
* `798e37ad3` (2026-09-04 por **Paul Gibby**) — fix cheaters charm in the layer step
* `4ce9b1d90` (2026-09-04 por **PvtVoid**) — Make the auto pass feature opt-in
* `63238e35c` (2026-09-04 por **Paul Gibby**) — boneseer skullcap
* `e937c3c06` (2026-09-04 por **Paul Gibby**) — better handle dig for souls with x=1 and missing a zombie
* `c1b4775bb` (2026-09-04 por **Paul Gibby**) — fix astral ambience fragment trigger
* `e81b6620c` (2026-09-04 por **Paul Gibby**) — give doomwake blood debt
* `6aef1dc77` (2026-09-04 por **Paul Gibby**) — devouring doomwake prototype
* `a538efc38` (2026-09-04 por **Paul Gibby**) — exorcism and violent gusto
* `a7e5c86bc` (2026-09-04 por **PvtVoid**) — Fix players sometime note being able to click first/second
* `e9e9a3345` (2026-09-04 por **PvtVoid**) — Improve Bound performances passing from O(allies × n) to O(allies + n) check instead
* `fbd82dbfd` (2026-09-04 por **PvtVoid**) — Try to fix undo breaking replays
* `33d6e5a0d` (2026-09-04 por **PvtVoid**) — Only shuffle once
* `79dd41360` (2026-09-04 por **PvtVoid**) — Fix Phoenix Flame being auto selected by the wrong effect
* `968f5e15f` (2026-09-03 por **Paul Gibby**) — restless looter prototype
* `acadd5817` (2026-09-03 por **Paul Gibby**) — tome of necrosis prototype
* `7009ab075` (2026-09-03 por **Paul Gibby**) — 9/3 database pull
* `da52d6e62` (2026-09-03 por **Paul Gibby**) — fix darkest hour alt cost while a shadow attack is active
* `339f256d7` (2026-09-03 por **PvtVoid**) — Option to disable auto-pass
* `a6cb9f9ce` (2026-09-03 por **Paul Gibby**) — violent gusto prototype
* `d5e3ef4b0` (2026-09-03 por **Paul Gibby**) — display bound auras as subcards
* `ef9cddc9b` (2026-09-03 por **Paul Gibby**) — all 3 mark prototypes ready
* `26e4c5cbb` (2026-09-03 por **Paul Gibby**) — Merge pull request #1415 from Talishar/binds-with
* `11c9819f8` (2026-09-03 por **Paul Gibby**) — add comment
* `d29407cee` (2026-09-03 por **Paul Gibby**) — finish prototype of mark of ushering
* `ed67154fe` (2026-09-03 por **Paul Gibby**) — first steps at implementing bound auras
* `dbf7da239` (2026-09-03 por **Paul Gibby**) — properly benched ira
* `9a4843831` (2026-09-03 por **Paul Gibby**) — refactor tome of duplicity
* `08ff093ad` (2026-09-03 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `0bc816024` (2026-09-03 por **Paul Gibby**) — prototype restless templar
* `1c577fd5d` (2026-09-03 por **PvtVoid**) — More alt arts
* `5d3c35658` (2026-09-03 por **PvtVoid**) — New alt arts
* `262cfcc44` (2026-09-03 por **Paul Gibby**) — add a comment to bounding demigon
* `63b17f2d6` (2026-09-03 por **Paul Gibby**) — fix bounding demigon go again
* `96ab8f7c9` (2026-09-03 por **PvtVoid**) — Make the pass button do more (hold to pass priority until end of turn for everything)
* `9688b764a` (2026-09-03 por **PvtVoid**) — Update ELERanger.php
* `827e67d1a` (2026-09-03 por **PvtVoid**) — Put spoilers cards live
* `1f499a648` (2026-09-03 por **PvtVoid**) — zzImageConverter update
* `7c2867b12` (2026-09-03 por **PvtVoid**) — Simplify AND fusions
* `b1a187705` (2026-09-02 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `01d25db65` (2026-09-02 por **Paul Gibby**) — refactor bounding demigon
* `5fa75cae9` (2026-09-02 por **PvtVoid**) — Fix php error logs
* `abea3d040` (2026-09-02 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `a56349335` (2026-09-02 por **Paul Gibby**) — handle case of 2 traverse triggers on the stack
* `a496d7f56` (2026-09-02 por **PvtVoid**) — Make accepting a friend request is atomic leaving "pending" instead of empty
* `9487ef935` (2026-09-02 por **PvtVoid**) — Write a warning before a stale game (5min+ on the live server will close)
* `6d8bcc7f4` (2026-09-02 por **PvtVoid**) — Removed the unused connection from PasswordLogin().
* `d961dcb33` (2026-09-02 por **Paul Gibby**) — add a comment
* `bc873547e` (2026-09-02 por **Paul Gibby**) — make sure exorcism works with kiss of death
* `39de6675a` (2026-09-02 por **Paul Gibby**) — exorcism prototype
* `9c4e87ac9` (2026-09-02 por **Paul Gibby**) — channel stormgarden prototype
* `ee356301d` (2026-09-02 por **Paul Gibby**) — generated pull 9/2
* `e9572ac95` (2026-09-01 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `9be75905c` (2026-09-01 por **Paul Gibby**) — add log message for circlet
* `27c478579` (2026-09-01 por **PvtVoid**) — Move arsenal check up
* `eceded252` (2026-09-01 por **PvtVoid**) — Load zone lazily so we can return early without watching ressources
* `098e37315` (2026-09-01 por **PvtVoid**) — Add more player macros to skip popup (e.g. prizeworn_pathfinders, staunch_response, song of sinew, and other cards that leave you with 1 choice to put back on top of your deck for example
* `b807295fd` (2026-09-01 por **PvtVoid**) — Update list of cards with automatic choice if all options are the same card ID and mandatory effect
* `e275174c2` (2026-09-01 por **Paul Gibby**) — bravery of the blade prototype
* `81fa2c2a3` (2026-09-01 por **Paul Gibby**) — blessing of suraya prototype
* `bf4882196` (2026-09-01 por **Paul Gibby**) — fix astral ambience and end of turn aura untapping
* `2afa87b3e` (2026-09-01 por **Paul Gibby**) — Reach of the Abyss
* `9b2a2c4e3` (2026-09-01 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `6590ab6a5` (2026-09-01 por **Paul Gibby**) — don't count weapons with headbanging chorus
* `edef7d098` (2026-09-01 por **PvtVoid**) — Couple more minor UI changes
* `45727ae63` (2026-09-01 por **PvtVoid**) — Fix couple of logs and minor typo's
* `6f53ef487` (2026-09-01 por **PvtVoid**) — Create IsCardSpecificPitchRestricted and add AoW Phoenix to prevent players from pitching their single Phoenix Flame
* `7c8279037` (2026-09-01 por **PvtVoid**) — Prevent players from pitching their only zombie while paying for Undead Grasp
* `9b34eefcb` (2026-09-01 por **PvtVoid**) — Update IARCards.php
* `b9334aab3` (2026-09-01 por **PvtVoid**) — Auto choose for Dirge if all auras are the same
* `b8ffbfa1d` (2026-09-01 por **PvtVoid**) — Revert "Reimplement link auth key to players account"
* `d25feee04` (2026-08-31 por **Paul Gibby**) — uncomment gesture of goodwill
* `cd35358d5` (2026-08-31 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `750fa0eb4` (2026-08-31 por **Paul Gibby**) — fix oasis respite targeting of past chain links
* `417ce4929` (2026-08-31 por **PvtVoid**) — Allow users to delete replays
* `994f47468` (2026-08-31 por **PvtVoid**) — Match capitalization to the rest of the $labels
* `e84021888` (2026-08-31 por **PvtVoid**) — Update BuildPlayerInputPopup.php
* `67f44726d` (2026-08-31 por **Paul Gibby**) — update usurp handling to use $label
* `61c0bbd24` (2026-08-31 por **Paul Gibby**) — prototype allowing usurps to be re-ordered
* `382613401` (2026-08-31 por **Paul Gibby**) — mark consuming appetite as implemented
* `6c35c4963` (2026-08-31 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `415544fc4` (2026-08-31 por **Paul Gibby**) — ominous toll, embrace ursur, sonsuming appetite
* `4aecabe2f` (2026-08-31 por **PvtVoid**) — Standardize the border-radius
* `34c0e1068` (2026-08-31 por **PvtVoid**) — Reimplement link auth key to players account
* `4122d2f58` (2026-08-31 por **PvtVoid**) — Give 10 replay saved by default to contributor instead of the 3
* `a5f4527fa` (2026-08-31 por **PvtVoid**) — Fix replay not properly displaying both players name
* `cd6239503` (2026-08-31 por **PvtVoid**) — Fix log not showing player name due to typo
* `0db86240d` (2026-08-31 por **PvtVoid**) — Fix turn 0 post-game stats
* `45b84f2fb` (2026-08-31 por **PvtVoid**) — Fix php error logs
* `944adc2d2` (2026-08-31 por **PvtVoid**) — Yellow and Blue Omnious Toll + Embrace of Ursur
* `ab09b60f1` (2026-08-30 por **Paul Gibby**) — reach of the abyss prototype
* `044bbcb0f` (2026-08-30 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `4f5db2ed4` (2026-08-30 por **Paul Gibby**) — remove unneccessary includes after reverting
* `00c8bcb1f` (2026-08-30 por **Paul Gibby**) — Revert "Improve GameLogic.php with too many includes to improve performances"
* `fc153207c` (2026-08-30 por **PvtVoid**) — Revert "Link auth key to players account so we can join back our games from different browser or if we lose our authKey cookie"
* `3116a8f69` (2026-08-30 por **Paul Gibby**) — consuming appetite gives blasmo go again
* `4fb4d2a4f` (2026-08-30 por **Paul Gibby**) — chains of consecration
* `f25887584` (2026-08-30 por **Paul Gibby**) — astral ambience + sigil of the muse
* `80f83fd25` (2026-08-30 por **Paul Gibby**) — consuming appetite prototype
* `9f12a9c42` (2026-08-30 por **Paul Gibby**) — always include sets under active development
* `4b1ac5bf0` (2026-08-30 por **Paul Gibby**) — consuming appetite starter
* `f1eb5ff4b` (2026-08-30 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `1981af625` (2026-08-30 por **Paul Gibby**) — refactor ironsong versus and beckoning light
* `7698e93d4` (2026-08-30 por **PvtVoid**) — Merge branch 'main' of https://github.com/Talishar/Talishar
* `8a14e07cc` (2026-08-30 por **PvtVoid**) — Revert "More backend php performance improvements"
* `17bc6c426` (2026-08-30 por **Paul Gibby**) — disable embrace ursur until image
* `85b561e55` (2026-08-30 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `b0e2ff934` (2026-08-30 por **Paul Gibby**) — embrace ussur prototype
* `c5fe99e6f` (2026-08-30 por **PvtVoid**) — Link auth key to players account so we can join back our games from different browser or if we lose our authKey cookie
* `4278f0450` (2026-08-30 por **PvtVoid**) — More backend php performance improvements
* `0a14d6f4e` (2026-08-30 por **PvtVoid**) — Improve GameLogic.php with too many includes to improve performances
* `9388d589c` (2026-08-30 por **PvtVoid**) — Make some replay UI changes
* `c42c4675d` (2026-08-29 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `1befbbb81` (2026-08-29 por **Paul Gibby**) — ominous toll prototype
* `78b29ab65` (2026-08-29 por **PvtVoid**) — Build alt arts without the implode/explode round trip
* `23bcfbde1` (2026-08-29 por **PvtVoid**) — Fix Lesson Learned
* `9ef129701` (2026-08-29 por **Paul Gibby**) — remove debug line
* `22197cd3b` (2026-08-29 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `8e24fe1c9` (2026-08-29 por **Paul Gibby**) — fix lessons learned
* `51b260be5` (2026-08-29 por **PvtVoid**) — Revert "remove RemoveCardSameNames from lessons learned"
* `60d8d1e41` (2026-08-29 por **Paul Gibby**) — remove RemoveCardSameNames from lessons learned
* `3e197bd3e` (2026-08-29 por **Paul Gibby**) — astral ambience prototype
* `702080f08` (2026-08-29 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `1f205d60e` (2026-08-29 por **Paul Gibby**) — echoing trap stoke vengeance deadly spinneret
* `9463a4b05` (2026-08-29 por **PvtVoid**) — Talent and Class contains refactor and performance improvements
* `500b5d4d1` (2026-08-29 por **PvtVoid**) — Another batch of php performance improvements
* `3029efc41` (2026-08-28 por **Paul Gibby**) — fix vox necropolis with stolen corpses
* `4a8cb336d` (2026-08-28 por **Paul Gibby**) — rush of knowledge
* `afe0975c7` (2026-08-28 por **Paul Gibby**) — Merge branch 'main' of https://github.com/Talishar/Talishar into main
* `5680f2bd9` (2026-08-28 por **Paul Gibby**) — switch scorpio to tap for cost
* `504aaadbc` (2026-08-29 por **PvtVoid**) — Backend performance improvements
* `ed4b52b2d` (2026-08-28 por **Paul Gibby**) — sigil of the muse prototype
* `b36c5e4fa` (2026-08-28 por **Paul Gibby**) — make deadly spinneret interact correctly with ripple away
* `1de44a18e` (2026-08-28 por **Paul Gibby**) — deadly_spinneret prototype

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `.github/workflows/ci.yml`
- `.gitignore`
- `.htaccess`
- `AI/AIDebugger.php`
- `AI/AIHelpers.php`
- `AI/BotLogic.php`
- `AI/CardBehaviors.php`
- `AI/CombatDummy.php`
- `AI/EncounterAI.php`
- `AI/EncounterPlayLogic.php`
- `AI/EncounterPriorityLogic.php`
- `AI/EncounterPriorityValues.php`
- `AI/PlayerMacros.php`
- `APIs/APIParseGamefile.php`
- `APIs/AddFavoriteDeck.php`
- `APIs/BlockedUsersAPI.php`
- `APIs/ChangeDisplayNameAPI.php`
- `APIs/CheckPatreonAPI.php`
- `APIs/ChooseFirstPlayer.php`
- `APIs/CreateGame.php`
- *(e mais 383 arquivos...)*

</details>

#### Talishar Frontend
- **Transição de Versão**: `fa97acc11` (2026-09-12) ➔ `13afdb7b3` (2026-09-24)
- **Novos commits incorporados**: 87
- **Ações automáticas executadas**: Código upstream atualizado via fast-forward, Templates customizados reaplicados, Frontend Vite recompilado

<details>
<summary><b>Clique para ver a lista de commits incorporados</b></summary>

* `13afdb7` (2026-09-24 por **PvtVoid**) — Update ReplayPanel.module.css
* `53628a8` (2026-09-24 por **PvtVoid**) — Fix hand tap on preview
* `4506cfb` (2026-09-24 por **PvtVoid**) — Fix missing DFC
* `59979b4` (2026-09-24 por **PvtVoid**) — Fix duplicate of equipments in lobby being double selected
* `1ac2907` (2026-09-24 por **PvtVoid**) — Show error in the lobby if we can't confirm
* `7ba4be5` (2026-09-24 por **PvtVoid**) — Show manual button in dev mode
* `ee22e55` (2026-09-24 por **PvtVoid**) — Puzzle + snapshot feature
* `5564094` (2026-09-24 por **PvtVoid**) — Prompt Update
* `e654c10` (2026-09-24 por **PvtVoid**) — Drop the source image
* `3bfe460` (2026-09-23 por **PvtVoid**) — Don't show warning about not having equipment if there is no such equipment in the deck
* `f50656c` (2026-09-23 por **PvtVoid**) — Hide manual mode panel/toggle in private game
* `69e3ae0` (2026-09-23 por **PvtVoid**) — Add images to prompt + puzzle frontend update for mod page + Add Viserai Usurper back marvelmarvel match
* `bdd18fb` (2026-09-23 por **PvtVoid**) — Add puzzle tab to mod page
* `eed45e1` (2026-09-23 por **PvtVoid**) — Sort choosemultizone and other popUp + make the popUp fit 3 row
* `46525a6` (2026-09-22 por **PvtVoid**) — Add a PromptStats to mod page for future analyzes
* `ec792bd` (2026-09-22 por **PvtVoid**) — Add Vynnset gem
* `8cf21cf` (2026-09-22 por **PvtVoid**) — Update to remove ads links
* `d3df542` (2026-09-22 por **PvtVoid**) — Add ad rails to navigation pages
* `20c5d51` (2026-09-22 por **PvtVoid**) — Fix ads not showing in the EndGameStats anymore
* `12defb3` (2026-09-22 por **PvtVoid**) — Fix userDropdownMenu anchor so they all match. Looks cleaner
* `c4b4965` (2026-09-22 por **PvtVoid**) — Update loadingTrivia.ts
* `689d22b` (2026-09-22 por **PvtVoid**) — Update LandmarkZone.module.css
* `8c6ad41` (2026-09-22 por **PvtVoid**) — Contracts Completed Stat
* `e77a3d9` (2026-09-22 por **PvtVoid**) — Undo tilt change
* `4064dde` (2026-09-22 por **PvtVoid**) — Add purple to displays on the website as a valid pitch color/value
* `7029ecc` (2026-09-22 por **PvtVoid**) — Add purple to purple cards + fix tilt on current turn effects
* `76c99f1` (2026-09-21 por **PvtVoid**) — Don't make the whole div clickable in the end game stats
* `3dba91a` (2026-09-21 por **PvtVoid**) — Fix label test missing a color
* `134f7e2` (2026-09-20 por **PvtVoid**) — Don't show manual mode if it was open in a previous game where it was legal
* `6a57cdb` (2026-09-20 por **PvtVoid**) — Try to fix equipping modular on mobile on chrome/Safari
* `76432b5` (2026-09-20 por **PvtVoid**) — Add NoFirst option to stats so people can include turn 0 if they want
* `9b0235e` (2026-09-20 por **PvtVoid**) — Merge both PlayerGrid into 1 component + refactor descriptions
* `bda38bc` (2026-09-19 por **PvtVoid**) — Update optionsSlice.ts
* `bdbac0e` (2026-09-19 por **PvtVoid**) — Clean FE stuff
* `5f961de` (2026-09-19 por **PvtVoid**) — Refactor zones, toast style, toggles and much more duplicated code
* `c16a251` (2026-09-19 por **PvtVoid**) — Hide Ad Blocked Detected for supporters
* `5a94fc5` (2026-09-18 por **PvtVoid**) — Small /Premium fix
* `463a73e` (2026-09-18 por **PvtVoid**) — Update Premium.tsx
* `a8d3880` (2026-09-18 por **PvtVoid**) — Refactoer RemoveAdsLink and duplicated settings tabBody
* `4f76bb6` (2026-09-18 por **PvtVoid**) — Update performanceMetrics.ts
* `6e087f2` (2026-09-18 por **PvtVoid**) — Fix issue with video ad not showing
* `6eccb69` (2026-09-18 por **PvtVoid**) — More frontend refactors
* `1d0411e` (2026-09-18 por **PvtVoid**) — Refactors our three charts in EndGameStats
* `2c10371` (2026-09-18 por **PvtVoid**) — Refactor floating pop ups into one component
* `ce80994` (2026-09-18 por **PvtVoid**) — Refactor all equipment zones from one component copied four times
* `0c150b7` (2026-09-18 por **PvtVoid**) — Refactor RearrangeTopInput and TriggerOrderInput being the same code almost
* `bca49ee` (2026-09-18 por **PvtVoid**) — Show equipped arena cards on hero + remove logs
* `7b7b27b` (2026-09-18 por **PvtVoid**) — Update labels css
* `e1804e7` (2026-09-18 por **PvtVoid**) — Remove primary borders
* `54e31db` (2026-09-18 por **PvtVoid**) — Fix typo
* `e57edb7` (2026-09-18 por **PvtVoid**) — Refactor new pre-game functions to one unready(action, failureKey).
* `9480495` (2026-09-18 por **PvtVoid**) — Remove unreachable early return in Lobby
* `c286d57` (2026-09-18 por **PvtVoid**) — Update HeroVsHeroIntro.tsx
* `f304861` (2026-09-18 por **PvtVoid**) — Update InProgressGame.module.scss
* `4b42437` (2026-09-18 por **PvtVoid**) — Update mastery in-game and lobby + subcards counters hidden
* `fed3ad8` (2026-09-18 por **PvtVoid**) — Hide collumns with 0 everywhere in End Game stats
* `fe58e06` (2026-09-18 por **PvtVoid**) — Arena -> Equipment wording
* `599daaf` (2026-09-17 por **PvtVoid**) — Help users with new lobby presence
* `dc4d503` (2026-09-17 por **PvtVoid**) — Remove useless tooltip
* `119a12b` (2026-09-17 por **PvtVoid**) — Manual surge creation for Valda setting
* `0ade972` (2026-09-17 por **PvtVoid**) — Hide deck tab on pre-selection
* `28dc0e0` (2026-09-17 por **PvtVoid**) — Show first player without checking chat
* `5e3d6f9` (2026-09-17 por **PvtVoid**) — Update Lobby.tsx
* `91cc715` (2026-09-17 por **PvtVoid**) — Fix pre-game procedure
* `e511c24` (2026-09-17 por **PvtVoid**) — New pre-game procedure
* `6c04c17` (2026-09-16 por **PvtVoid**) — ShowLayerGoAgain setting
* `3134735` (2026-09-16 por **PvtVoid**) — Fix Keyword + CardPortal inconsistency
* `1395429` (2026-09-16 por **PvtVoid**) — Fix frontend going without value in settings
* `3092028` (2026-09-16 por **PvtVoid**) — Show go again on layer
* `3a4f5e2` (2026-09-16 por **PvtVoid**) — Fix mobiles issues
* `6336a0c` (2026-09-15 por **PvtVoid**) — Leaving a lobby is silent again instead of error "0"
* `8264edc` (2026-09-15 por **PvtVoid**) — Update SettingsPanel.module.css
* `bc92e10` (2026-09-15 por **PvtVoid**) — Revert "Make replay links more visually attractive"
* `6fe10ae` (2026-09-15 por **PvtVoid**) — Make replay links more visually attractive
* `3218af9` (2026-09-15 por **PvtVoid**) — Make settings work across devices + rework settings UI
* `d6eb15c` (2026-09-15 por **PvtVoid**) — Allow users to turn on/off all gates/auras gems at once
* `a363a4c` (2026-09-14 por **PvtVoid**) — Add Patreon to isSupporter on profile page
* `07b1ac6` (2026-09-14 por **PvtVoid**) — Fix timers in private game
* `0d95506` (2026-09-13 por **PvtVoid**) — Add a "always wager" gem to Olympia
* `a2be6b6` (2026-09-13 por **PvtVoid**) — Fix mouse hovering issue
* `4e49fc9` (2026-09-13 por **PvtVoid**) — Add Manual Valiant Dynamo setting
* `75d08fb` (2026-09-13 por **PvtVoid**) — Fix mobile issue in lobby to unequip cards
* `b4c93a3` (2026-09-13 por **PvtVoid**) — Fix equipment not unequiping on mobile
* `524f05d` (2026-09-13 por **PvtVoid**) — Update GridBoard.module.css
* `40b05d7` (2026-09-13 por **PvtVoid**) — Remove unused processinputs
* `f2dd2ea` (2026-09-12 por **OotTheMonk**) — Merge pull request #798 from Talishar/show-top-spectators
* `c8e00d6` (2026-09-12 por **OotTheMonk**) — Show top spectators

</details>

<details>
<summary><b>Arquivos principais alterados upstream</b></summary>

- `index.html`
- `public/locales/en/translation.json`
- `public/locales/fr/translation.json`
- `public/locales/ja/translation.json`
- `public/locales/zh/translation.json`
- `scripts/backend-keyword-map-generator.js`
- `scripts/cr-text-generator.js`
- `scripts/keyword-map-generator.js`
- `src/app/GameStateHandler.test.tsx`
- `src/app/GameStateHandler.tsx`
- `src/app/ParseGameState.test.ts`
- `src/app/ParseGameState.ts`
- `src/appConstants.test.ts`
- `src/appConstants.ts`
- `src/components/AdBlockingRecovery/AdBlockingRecovery.tsx`
- `src/components/ImageSelect/ImageSelect.tsx`
- `src/components/LanguageSelector/LanguageSelector.module.css`
- `src/components/LanguageSelector/LanguageSelector.tsx`
- `src/components/RemoveAdsLink/RemoveAdsLink.module.css`
- `src/components/RemoveAdsLink/RemoveAdsLink.tsx`
- *(e mais 191 arquivos...)*

</details>