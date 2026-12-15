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
| `pytest` | Тесты (~111) |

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
| J | Журнал + инвентарь (↑↓ · E осмотреть · Q экипировать оружие) |
| Esc | Пауза / выход из здания (в бою после конца — вернуться) |
| В бою | ЛКМ ход/атака · 1–9 умения · Space конец хода · Enter/M/R после боя — в мир |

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
  combat_engine/          # headless бой (dice, grid, engine, events, loader)
  ui_pygame/              # pygame UI боя + VFX (без импортов pygame в engine)
  game/
    app.py, config.py
    campaign/             # campaign.json + locations + intro
    characters/           # stats, catalog, builder
    combat/rules.py       # формулы adventure-слоя (не путать с combat_engine)
    gameplay/             # PartyState, квесты, диалоги, торговля, encounters
    scenes/               # Boot, Intro, Create, World, Interior, Combat, Dialogue, Shop
    world/                # map, interior, death_house
    gfx/                  # тайлы, здания, интерьеры, модели рас
  data/
    campaign.json, locations.json, game_master.json
    races.json, classes.json, items.json, monsters.json, companions.json
    characters.json           # каст сценария: раса/класс/внешность
    actions.json, templates.json, maps.json   # контент combat_engine
    maps/village_barovia.json, maps/death_house.json
  tests/
```

## Architecture

### Два слоя боя

1. **`combat_engine/`** — чистая логика (инициатива, движение Чебышёв, атаки, лечение, события). Без pygame.
2. **`ui_pygame/` + `game/scenes/combat_scene.py`** — отрисовка, ввод, VFX; в кампании открывается как модальная сцена поверх World/Interior.

Связка сюжета с боем: `game/gameplay/encounters.py` (энкаунтеры) + `game/gameplay/combat_bridge.py` (статы/награды/`PartyState`).
Награды монстров: `xp_reward`, `gold_reward`, `loot_table` в `data/monsters.json` (мм / XP).

### Сцены кампании

`BootScene` → `IntroScene` → `CharacterCreateScene` → `WorldScene` ⇄ `InteriorScene` ⇄ `DialogueScene` / `ShopScene` / **`CombatScene`**.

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

**Сделано**

- Каркас pygame, расы/классы, кости, готический UI.
- Кампания CoS-структуры: `campaign.json`, `locations.json`.
- Пролог **Дом смерти** (этажи, подвал, Роза/Торн, ритуал) → **деревня Баровия**.
- POI главы 3: **E1–E6** + заражённые дома; интерьеры, сюжетные предметы, НПС.
- Диалоги, память тем, журнал (J), unique-лут, торговля Бильдрат/Арик, сейвы в меню.
- **Headless `combat_engine`** + JSON loader + VFX-слой `ui_pygame`.
- **Бой в кампании:** hazards Дома смерти, засада в зомби-домах, гнев дома после ритуала; **F** — напасть (сюжетные НПС защищены).
- **Синхронизация `PartyState ↔ CombatScene`:** герой входит со статами/HP/оружием/зельями (`combat_bridge.py`); после победы — HP, XP, золото, лут, списание расходников; сводка на баннере.
- **Спутники:** `PartyState.companions` (до 4 бойцов), шаблоны `data/companions.json` (Исмарк / Ирина), найм в диалогах, сейвы, все члены партии в бою; HUD «Отряд» в World/Interior.
- **Каст и спрайты:** расширенные расы/классы; `data/characters.json` для НПС и врагов; процедурные спрайты по расе/классу/чертам (`character_sprites.py`) в мире, интерьерах и бою.
- **Классовые механики боя:** AOE + спасброски (Маг), Sneak Attack (Плут), Second Wind (Воин); превью зоны и VFX взрыва в `ui_pygame`.
- **Death saving throws:** герои на 0 HP → `UNCONSCIOUS` + броски 1d20; лечение поднимает; 3 провала / TPK; KO-индикатор и пипы в UI.
- **Initiative Tracker UI:** верхняя полоска раунда + карточки бойцов (`ui_pygame/initiative_bar.py`); hover sync на сетке + tooltip; цветные бейджи состояний у HP на клетке; геттер `CombatEngine.initiative_tracker()`.
- **Пролог UX:** журнал J с осмотром/экипировкой; сюжетные предметы с читаемыми notes; подсказки выхода через Розу; лут снимается с пола (live draw + persist в сейве).
- README: явный **Quick start (Windows)** для запуска кампании.
- **Спрайт героя в бою:** `visual_id=pc:race:class` (тифлинг и др. расы больше не сбрасываются в human).
- Тесты: **pytest** (вкл. `test_death_saves`, `test_initiative_ui`, `test_journal_panel`).

**Не сделано / слабые места для ревью требований**

- Лагерь Вистани / Мадам Ева / **Тарокка**.
- Случайные волки (`stray_wolves`, chance 0); Дору после люка.
- Спутники не ходят отдельными спрайтами в WorldScene (только лидер на карте; в бою — полный отряд).
- Остальные локации карт; Страд как сущность; полный список заклинаний/слотов 5e.
- Баланс энкаунтеров, AI врагов; death saves mid-combat в сейвах.
- Сохранения mid-combat; дальнейший UX боя (реакции, OA).

## Review focus (механики — что просить дальше)

Используйте этот список как чеклист для ТЗ / user stories:

1. **Экономика действия** — reactions, dash/disengage/dodge, opportunity attacks?
2. **Партия** — спрайты спутников на карте; увольнение / AI вне боя?
3. **Смерть и поражение** — death saves, TPK, «отступить», последствия для сюжета.
4. **Награды** — XP vs milestones; лут с трупов; привязка к квестам.
5. **Агро и инициация** — только scripted hazards vs свободный Attack на всех; репутация деревни.
6. **Магия** — слоты, cantrips, концентрация, списки по классам.
7. **Условия** — полный набор 5e vs текущий poisoned/prone/stunned.
8. **Тарокка / артефакты** — генерация мест vs фиксированный сценарий.
9. **Случайные встречи** — волки, ночь, дороги между локациями.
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

## Next (suggested order)

1. Зафиксировать требования по пунктам **Review focus** (выше).
2. Лагерь Вистани / Тарокка / Мадам Ева.
3. Случайные волки / Дору; сюжетные последствия TPK.
4. Reactions / opportunity attacks; полировка AI.

## Open questions

- Партия сразу или соло до Валлаки?
- Насколько близко к RAW 5e блоки монстров и заклинаний?
- Свободное нападение на жителей vs только scripted/hostile?
- Поражение в Доме смерти: reload / HP1 / сюжетный fail-forward?
