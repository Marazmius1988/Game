# Game — top-down RPG (simplified D&D)

Личный приватный проект. **Этот README — источник правды для людей и агентов:** перед работой прочитай целиком, после значимых решений обновляй разделы Status / Decisions / Next.

## Vision

- Вид: **top-down 2D** (камера сверху).
- Жанр: RPG с исследованием карты и **походовым боем**.
- Правила: **упрощённый D&D** (способности, d20, AC, HP, initiative) — не полный 5e.
- Язык: **Python 3.11+**, рендер/ввод: **pygame**.
- Контент (предметы, монстры, карты) — в `data/` как JSON, не хардкодить в логике без нужды.

## Quick start

```bash
cd D:\python\Game
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
python main.py
pytest
```

Управление (прототип): Enter/Space — старт, WASD/стрелки — движение, Esc — назад в boot.

## Git workflow

| Ветка | Назначение |
|--------|------------|
| `main` | стабильная; **только через Pull Request** |
| `dev-1`, `dev-2`, `dev-3`, … | рабочие ветки; каждая фича/задача — новая ветка с **следующим** номером |

Правила для агентов:

1. Перед работой: `git fetch` → `git checkout main` → `git pull` → создать следующую ветку `dev-N`.
2. Имя следующей ветки: посмотреть remote-ветки `dev-*`, взять **max(N)+1**. Если веток ещё нет — `dev-1`.
3. Не переиспользовать имена. Не пушить в `main`. В `main` — только через PR (`dev-N` → `main`).
4. Старая ветка `develop` устарела (уже влита в `main` как PR #1); новые задачи в неё не коммитить.

- Remote: `https://github.com/Marazmius1988/Game` (private).
- На GitHub Free для private **нет** серверной branch protection → локальный `.git/hooks/pre-push` запрещает прямой push в `main`.
- Не коммить `.venv/`, `saves/*.sav`, секреты.

## Layout

```
Game/
  main.py                 # точка входа
  requirements.txt
  README.md               # этот файл — handoff для агентов
  game/                   # пакет игры
    app.py                # pygame loop, смена сцен
    config.py             # константы окна, tile, пути
    core/dice.py          # d20, NdM+K, модификаторы характеристик
    combat/rules.py       # атака vs AC, урон, initiative, proficiency
    characters/stats.py   # AbilityScores, CharacterSheet
    entities/             # Entity, Player (overworld)
    world/map.py          # TileMap stub (позже — загрузка JSON)
    scenes/               # BootScene → WorldScene (+ позже CombatScene)
    ui/                   # HUD / меню (пока пусто)
  data/                   # контент
    items.json
    monsters.json
    maps/starter.json
  assets/                 # спрайты, звуки (пока пусто)
  saves/                  # сохранения игрока (не в git)
  tests/                  # pytest; держать покрытие формул боя
```

## Architecture

- **Scene-based loop** (`game/app.py`): текущая сцена обрабатывает events → update(dt) → draw. Смена сцены = вернуть новый `Scene`.
- **Overworld** (`WorldScene`): движение по тайловой карте; столкновения/камера — ещё не сделаны.
- **Combat** (планируется): отдельная сцена; формулы только в `game/combat/rules.py` + `game/core/dice.py`.
- **Data-driven content**: правки баланса — в JSON; код читает id и поля.
- **Character sheet** отделён от overworld-спрайта: `CharacterSheet` в `characters/`, `Player` в `entities/`.

### Simplified D&D (MVP rules)

Зафиксировано для агентов — менять осознанно и писать в Decisions:

| Тема | Правило MVP |
|------|-------------|
| Характеристики | STR DEX CON INT WIS CHA, мод = `(score - 10) // 2` |
| Проверка | `d20 + modifier >= DC` |
| Атака | `d20 + attack_bonus` vs AC; nat 20 — hit+crit, nat 1 — miss |
| Урон | `NdM+K`; crit = два броска кубов + мод один раз |
| Proficiency | `2 + (level - 1) // 4` |
| Initiative | `d20 + DEX mod` |
| Пока нет | advantage, spell slots, full multiattack, conditions, death saves |

Реализация: `game/core/dice.py`, `game/combat/rules.py`, тесты в `tests/test_dice.py`.

## Conventions for agents

1. Работай в ветке **`dev-N`** (см. Git workflow). В `main` — только через PR.
2. После архитектурных или правил-решений **обнови этот README** (Status / Decisions / Next).
3. Новые формулы боя — в `combat/rules.py` / `dice.py` + тест.
4. Новый контент — JSON в `data/`, затем тонкий загрузчик.
5. Не тащи тяжёлые фреймворки без обсуждения; стек = pygame + stdlib + pytest.
6. Коммиты: коротко, по смыслу («почему»), на английском или русском — единообразно в серии.
7. Не коммить бинарные ассеты огромного размера без нужды; прототип может рисовать примитивы.

## Status (2026-12-15)

**Сделано**

- Репозиторий private; `main` через PR; схема веток `dev-1`, `dev-2`, …
- PR #1 (`develop` → `main`) влит.
- Каркас pygame: boot → world, движение игрока, placeholder tilemap.
- Кости / упрощённый combat math + pytest.
- JSON-заготовки items / monsters / starter map.
- Этот handoff-README.

**Не сделано (ожидаемо)**

- Загрузка карт из `data/maps/*.json`.
- Коллизии, камера, следование за игроком.
- Сцена боя, initiative order, UI боя.
- Инвентарь, экипировка, лут.
- NPC / диалоги / квесты.
- Сохранения в `saves/`.
- Настоящие спрайты в `assets/`.

## Decisions

| Дата | Решение | Почему |
|------|---------|--------|
| 2026-12-15 | pygame + scene loop | Простой 2D top-down без лишней абстракции |
| 2026-12-15 | Контент в JSON под `data/` | Другие агенты/баланс без правки кода |
| 2026-12-15 | Упрощённый D&D, не полный 5e | Быстрый MVP, формулы в одном месте |
| 2026-12-15 | Ветка develop → MR → main | Стабильный main при соло-разработке |
| 2026-12-15 | Рабочие ветки `dev-1`, `dev-2`, … → PR → `main` | Нумерованные ветки вместо одной `develop` |

## Next (suggested order)

1. Загрузчик `TileMap` из `data/maps/starter.json` + коллизии по тайлам.
2. Камера, центрированная на игроке.
3. Триггер encounter → `CombatScene` (ход: initiative → атака/движение-заглушка → урон).
4. Привязка `CharacterSheet` + оружие из `items.json` к игроку и гоблину из `monsters.json`.
5. HUD: HP, ход, лог бросков.
6. Минимальный inventory / equip.

## Open questions (for the human)

- Тон: фэнтези классика / мрачнее / комедия?
- Один герой или партия?
- Сетка боя = та же tile-map или отдельная арена?
- Разрешение / ретро-пиксель vs гладкий 2D?

Пока не отвечено — делать нейтральное фэнтези, **один герой**, бой на упрощённой сетке/списке целей.
