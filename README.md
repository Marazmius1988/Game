# Проклятье Страда — top-down RPG (simplified D&D)

Репозиторий для **ревью механик и дальнейшей проработки требований**.  
**Этот README — источник правды для людей и агентов:** перед работой прочитай целиком, после значимых решений обновляй Status / Decisions / Next / Review focus.

> **Правовой note:** структура кампании вдохновлена *Curse of Strahd* (Wizards of the Coast). Текст и PDF официального модуля **не копируются** в git. Диалоги и описания — свои формулировки / stub.

## Vision

- **Кампания:** готический ужас Баровии по каркасу глав CoS (не RAW-клон модуля).
- Вид: **top-down 2D** + боковые спрайты героя.
- Жанр: исследование локаций + **походовый тактический бой** (сетка).
- Правила: **упрощённый D&D 5e SRD MVP** (не полный 5e).
- Стек: **Python 3.11+**, **pygame**, **pytest**, контент в `data/*.json`.

### Сюжетный каркас

1. Герой — чужак, затянутый **туманами** (`hook`: `creeping_mist`).
2. Старт: пролог **Дом смерти** (`use_prologue: true`) → побег в **деревню Баровия**.
3. Дальше (ещё без карт): Валлаки, Костедробилка, Крезк, … → **Замок Равенлофт**.
4. Артефакты / Тарокка — заложены в данных, механика не реализована.
5. Прокачка: предпочтительно **вехи** (`milestone_leveling`).
6. Финал со Страдом — не реализован.

## Quick start (Windows)

Нужны **Python 3.11+** ([python.org](https://www.python.org/downloads/), галочка *Add python.exe to PATH*) и PowerShell / cmd.

```powershell
cd D:\python\Game
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -U pip
pip install -r requirements.txt
python main.py
```

| Команда | Что запускает |
|---------|----------------|
| `python main.py` | Кампания (основная игра) |
| `python play_pygame.py` | Отдельный конструктор тактического боя |
| `python demo.py` | Headless-демо `combat_engine` |
| `pytest` | Тесты (**159**) |

Повторный запуск (venv уже создан):

```powershell
cd D:\python\Game
.\.venv\Scripts\activate
python main.py
```

Linux/macOS: `source .venv/bin/activate` вместо `.\.venv\Scripts\activate`.

### Управление в кампании

| Клавиша | Действие |
|---------|----------|
| WASD | Ходьба |
| E | Войти / говорить / осмотреть / **начать бой с hazard** |
| F | **Напасть** (не на сюжетных НПС) |
| J | Журнал: **Tab/←→** Квесты · Инвентарь · Отряд (↑↓ · E/H зелье · D отпустить · Q экип.) |
| Esc | Пауза / выход из здания (в бою после конца — вернуться) |
| В бою | ЛКМ ход/атака · **ПКМ** осмотр · **%** наведение · 1–9 умения · наведение на кнопку = справка · **Q/E/X** тактика · **V** звук · Space ход · **Esc×2 / Бежать** (сюжетный бой) |

**Пролог «Дом смерти»:** Esc из особняка = на улицу у дома, не в деревню. После ритуала в подвале дом бьёт один раз (`house_wrath`); затем **E у Розы → «Мы знаем правду»** — телепорт в Баровию. Дневник / лента / маска — сюжетные улики (читаются в J), не ключи от дверей. Поднятый предмет пропадает с пола.

Старт потока: **меню** → вступление **Мастера** → раса/класс → Дом смерти → деревня. Внизу экрана — реплики Мастера.

## Git workflow

| Ветка | Назначение |
|--------|------------|
| `main` | стабильная; **только через Pull Request** |
| `dev-1`, `dev-2`, … | рабочие ветки |

1. `git fetch` → `checkout main` → `pull` → новая `dev-N`.
2. Не пушить напрямую в `main`. Не коммитить `.venv/`, `*.pdf`, `saves/*.sav`.

Remote: `https://github.com/Marazmius1988/Game` (**public** — для ревью и передачи требований).

## Layout

```
Game/
  main.py                 # кампания
  play_pygame.py          # standalone тактический UI
  demo.py                 # console demo combat_engine
  requirements.txt
  README.md
  combat_engine/          # headless бой — без pygame
    engine.py, models.py, events.py, dice.py, grid.py, loader.py
    tactics.py            # Dash / Disengage / Dodge
    ai.py                 # тактический ИИ врагов
    hit_chance.py         # read-only % попадания / SAVE DC для UI
  ui_pygame/              # pygame UI боя
    controller.py, renderer.py, vfx.py, initiative_bar.py
    inspector.py          # ПКМ-карточка осмотра бойца
    audio.py              # процедурный SFX (без .wav/.mp3 в git)
  game/
    app.py, config.py
    campaign/             # campaign.json + locations + intro
    characters/           # stats, catalog, builder
    combat/rules.py       # формулы adventure-слоя (не путать с combat_engine)
    gameplay/             # PartyState, квесты, диалоги, торговля, encounters,
                          # journal_panel, road_encounters, ability_checks
    scenes/               # Boot, Intro, Create, World, Interior, Combat,
                          # Dialogue, Shop, EncounterEvent
    world/                # map, interior, death_house
    gfx/                  # тайлы, здания, интерьеры, модели рас
  data/
    campaign.json, locations.json, game_master.json
    races.json, classes.json, items.json, monsters.json, companions.json
    characters.json           # каст сценария: раса/класс/внешность
    actions.json, templates.json, maps.json   # контент combat_engine
    maps/village_barovia.json, maps/death_house.json
  tests/                  # pytest (159)
  saves/                  # локальные сейвы (не в git)
```

## Architecture

### Два слоя боя

1. **`combat_engine/`** — чистая логика (инициатива, движение Чебышёв, атаки, OA, cover, тактика, AI, лечение, события). Без pygame.
2. **`ui_pygame/` + `game/scenes/combat_scene.py`** — отрисовка, ввод, VFX, инспектор, hit%, звук; в кампании — модальная сцена поверх World/Interior.

Связка сюжета с боем: `encounters.py` / `road_encounters.py` + `combat_bridge.py` (статы/награды/`PartyState`).
Награды монстров: `xp_reward`, `gold_reward`, `loot_table` в `data/monsters.json`.

### Сцены кампании

`BootScene` → `IntroScene` → `CharacterCreateScene` → `WorldScene` ⇄ `InteriorScene` ⇄ `DialogueScene` / `ShopScene` / `EncounterEventScene` / **`CombatScene`**.

### Контент

- Мастер: `data/game_master.json`.
- Диалоги: `game/gameplay/dialogue_data.py` (свои тексты).
- Шаблоны юнитов боя: `data/templates.json` + `data/actions.json`.
- Карты боя 10×10: `data/maps.json`.

### Simplified D&D (MVP)

| Тема | Правило MVP |
|------|-------------|
| Характеристики | мод = `(score - 10) // 2` |
| Расы (играбельные) | Человек, Тифлинг, Гном, Эльф, Дварф, Полуэльф, Полурослик |
| Классы (играбельные) | Маг, Воин, Плут, Жрец, Варвар, Следопыт |
| Каст НПС/враги | `data/characters.json` (раса/класс/статы/внешность) + спрайты |
| HP 1 ур. | `hit_die + CON mod` |
| Баровия | край карты = туман; milestone leveling в данных |
| Бой | 1 клетка = 5 фт, дистанция Чебышёв; action / bonus / movement |
| Маг | `fire_bolt`; AOE `burning_hands` / `thunderwave` + спасброски |
| Воин | `second_wind` (бонус, 1d10+ур., 1/бой) |
| Плут | `sneak_attack` при преимуществе или союзнике рядом |
| Death saves | Герои на 0 HP → `UNCONSCIOUS` + 1d20; монстры умирают сразу |

## Conventions for agents

1. Ветка **`dev-N`**, в `main` только PR.
2. Обновляй README после решений по кампании/механикам.
3. Локации/монстры/квесты — JSON; не цитировать модуль.
4. Новые области: `locations.json` + файл карты.
5. **Не** импортировать `pygame` внутрь `combat_engine/`.
6. Стек: pygame + stdlib + pytest.

## Status (2026-12-15)

**Сделано (актуальный `main` после merge `dev-combat-ux-audio`)**

*Кампания / мир*
- Каркас pygame, расы/классы, кости, готический UI; Quick start (Windows).
- CoS-структура: `campaign.json`, `locations.json`; пролог **Дом смерти** → **деревня Баровия** (E1–E6, интерьеры, НПС, торговля, похороны Коляна).
- Диалоги, память тем, unique-лут, сейвы; эскорт Ирины / Гертруда / Мадам Ева ждут следующих локаций.
- **Дору** (подвал церкви): бой / заточение DC13 / отступление; флаги `doru_*`; квест `church_doru`.
- **Дорожные встречи** на окраинах: волки / туманные зомби / патруль (~0.22 + кулдаун; скрытность ЛОВ DC12).
- **Метла Дома смерти:** карта `broom_closet` (ближний бой доступен); в сюжетном бою **Бежать (Esc×2 / кнопка)**.

*Партия*
- Спутники (до 4 в бою): найм Исмарка/Ирины; HUD «Отряд»; сейвы HP/состава/зелий.
- Журнал **J**: вкладки Квесты / Инвентарь / Отряд; зелье на члена отряда (`H`/`E`); отпуск спутника (`D`×2).

*Бой (`combat_engine` без pygame + `ui_pygame`)*
- Сетка, OA, Dash / Disengage / Dodge, Half Cover (+2 AC), death saves, AOE/сейвы, sneak attack, second wind.
- Тактический ИИ (`ai.py`); bridge PartyState ↔ CombatScene; Initiative Tracker; VFX.
- **UX:** ПКМ-инспектор; плашка `%` / SAVE DC / HEAL; процедурный звук (mute **V**).
- Тесты: **pytest 159**.

**Не сделано / слабые места**

- Лагерь Вистани / Мадам Ева / Тарокка; следующие карты глав.
- Спрайты спутников на World-карте; ¾ cover; mid-combat saves; volume UI.
- Межлокационные random encounters; полный 5e (слоты, реакции Shield/Ready).

## Review focus (механики — что просить дальше)

Используйте этот список как чеклист для ТЗ / user stories:

1. **Экономика действия** — OA + Dash/Disengage/Dodge + Half Cover + AI есть; дальше: ¾ cover, Ready, Shield?
2. **Партия** — спрайты спутников на карте; AI вне боя; экипировка спутников?
3. **Смерть и поражение** — death saves, TPK, «отступить», последствия для сюжета.
4. **Награды** — XP vs milestones; лут с трупов; привязка к квестам.
5. **Агро и инициация** — только scripted hazards vs свободный Attack на всех; репутация деревни.
6. **Магия** — слоты, cantrips, концентрация, списки по классам.
7. **Условия** — полный набор 5e vs текущий poisoned/prone/stunned.
8. **Тарокка / артефакты** — генерация мест vs фиксированный сценарий.
9. **Случайные встречи** — MVP на окраинах деревни есть; межлокационные переходы / ночной цикл — дальше.
10. **Сохранения** — что сохранять в бою / на этажах Дома смерти.

## Decisions

| Дата | Решение | Почему |
|------|---------|--------|
| 2026-12-15 | Кампания = структура Curse of Strahd | Ясный roadmap глав |
| 2026-12-15 | Не копировать текст/PDF модуля | Авторское право |
| 2026-12-15 | Хук `creeping_mist` | Простой вход в домен |
| 2026-12-15 | Туман = solid tile на краю | «Нельзя сбежать» на MVP |
| 2026-12-15 | Лидер ходит в World; спутники в бою | Упрощённый MVP исследования |
| 2026-12-15 | `use_prologue: true`, старт `death_house` | Пролог прил. B |
| 2026-12-15 | Мастер (DM) отдельно от меню | Погружение vs системное UI |
| 2026-12-15 | `combat_engine` без pygame | Тестируемое ядро + сменный UI |
| 2026-12-15 | Сюжетные НПС нельзя атаковать | Не ломать квестовые гейты |
| 2026-12-15 | Бой встраивается через `CombatScene` + флаги | Мост кампания ↔ тактика |
| 2026-12-15 | `combat_bridge`: PartyState → Entity и обратно с наградами | Единый источник правды по HP/луту/XP |
| 2026-12-15 | Макс. 4 бойца; найм Исмарка/Ирины через диалог | Партия CoS без отдельных World-спрайтов |
| 2026-12-15 | Каст в `characters.json`; спрайты процедурно по расе/классу | Не ограничиваться стартовыми 3×3; единый вид в мире и бою |
| 2026-12-15 | AOE/сейвы, sneak attack, second wind в `combat_engine` | Классовый MVP 5e без pygame в ядре |
| 2026-12-15 | Death saves только у героев (`uses_death_saves`) | Монстры умирают сразу; TPK по активным бойцам |
| 2026-12-15 | Initiative Tracker только в `ui_pygame` + read-only геттер в engine | Не тащить pygame в ядро; сетка сдвинута под полоску |
| 2026-12-15 | Пролог: выход в деревню только через Розу после ритуала; лут live | Не путать Esc из дома с побегом из долины; предметы не «залипают» на полу |
| 2026-12-15 | Полируем текущие локации; следующие — по мере продвижения | Не раздувать весь CoS сразу |
| 2026-12-15 | Квест-стадии только вперёд; shop-полки = prop; маска в инвентарь | Сюжет ↔ код без «бесплатного лута» и отката журнала |
| 2026-12-15 | Дору: три исхода (бой / заточение DC13 / отступление); дорожные встречи с кулдауном + скрытность DC12 | Закрыть сюжетные дыры главы 3 в деревне без копирования текста модуля |
| 2026-12-15 | OA / Dash/Disengage/Dodge; Half Cover; ИИ в `combat_engine/ai.py` | Тактика без pygame в ядре |
| 2026-12-15 | Журнал J: вкладка «Отряд»; зелье на спутника; отпуск с подтверждением | Управление партией вне боя без отдельного экрана |
| 2026-12-15 | Stash `wip-barovia-events` применён поверх тактики (`apply`, stash сохранён) | Не потерять WIP Баровии при слиянии веток |
| 2026-12-15 | Hit% в `combat_engine/hit_chance.py`; звук процедурно без бинарных ассетов | UI информативен; репозиторий лёгкий; ядро без pygame |
| 2026-12-15 | ПКМ-инспектор + mute V; SFX на Attack/AOE/Heal/End | Тактильный отклик без внешних .wav |
| 2026-12-15 | Метла: `broom_closet` вместо `narrow_bridge`; flee Esc×2 в embedded | `narrow_bridge` запирал мили без пути; soft hazard не должен softlock |
| 2026-12-16 | ЛКМ по врагу: сближение+атака; VFX ждёт ход ИИ; доспех AC14/HP14 | Молчаливый OutOfRange = «0 урона»; урон рисовался до анимации хода |
| 2026-12-16 | Builder: массив 15/14/13 + class kit первым; fire_bolt 1d10+3 | Flat 10s давали +2 to-hit; shortsword перекрывал longsword/fire_bolt |
| 2026-12-16 | Справка умения в логе + briefing карточка; house_wrath пояснён | Игрок не понимал кнопки и «кто напал у выхода» (это гнев дома) |

## Next (suggested order)

1. Плейтест свежего `main` (деревня: Дору / дороги / отряд J; бой: ПКМ / % / звук).
2. Следующая локация по одной: лагерь Вистани / Мадам Ева → Валлаки… (без «всего модуля сразу»).
3. ¾ cover / Ready / Shield; volume в меню; спрайты спутников на карте.

## Open questions

- Партия сразу или соло до Валлаки?
- Насколько близко к RAW 5e блоки монстров и заклинаний?
- Свободное нападение на жителей vs только scripted/hostile?
- Поражение в Доме смерти: reload / HP1 / сюжетный fail-forward?
