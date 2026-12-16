"""Quest journal."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class QuestDef:
    id: str
    title: str
    description: str
    stages: tuple[str, ...]


QUESTS: dict[str, QuestDef] = {
    "death_house": QuestDef(
        id="death_house",
        title="Дом на краю тумана",
        description=(
            "Роза и Торн зовут в дом Дёрстов: они просят о Вальтере, но дом хранит более тёмную правду. "
            "Нужно пройти особняк целиком — этажи, чердак, подвал культа — понять правду и уйти к живым."
        ),
        stages=(
            "Выслушать детей на тропе и войти в особняк.",
            "Обыскать первый и второй этажи; найти дневник семьи Дёрст.",
            "Подняться на чердак и узнать правду о Розе и Торне.",
            "Спуститься в подвал: ниши рода и алтарь культа.",
            "Завершить ритуал у круга (нужны дневник, правда чердака и алтарь).",
            "Выдержать гнев дома у порога, сказать Розе всю правду и уйти в деревню.",
        ),
    ),
    "escort_ireena": QuestDef(
        id="escort_ireena",
        title="Защитить Ирину",
        description="Исмарк просит защитить Ирину Коляна и увезти её из-под тени замка (цель — Валлаки).",
        stages=(
            "Поговорить с Исмарком и согласиться помочь.",
            "Встретить Ирину в особняке бургомистра.",
            "Похоронить Коляна, иначе Ирина не уйдёт.",
            "Дорога на Валлаки ещё закрыта туманом — ждите открытия пути (следующая локация).",
        ),
    ),
    "bury_kolyan": QuestDef(
        id="bury_kolyan",
        title="Похороны бургомистра",
        description="Ирина не покинет деревню, пока тело Коляна Индировича не предадут земле.",
        stages=(
            "Узнать о смерти Коляна в особняке.",
            "Взять гроб и доставить к Донавичу в церковь.",
            "Совершить обряд с Донавичем или на кладбище у участка для Коляна.",
        ),
    ),
    "find_gertruda": QuestDef(
        id="find_gertruda",
        title="Пропавшая Гертруда",
        description="Безумная Мэри ищет дочь Гертруду, сбежавшую неделю назад.",
        stages=(
            "Выслушать Мэри мягко и принять куклу как зацепку.",
            "След ведёт дальше по долине — поиск продолжится за пределами деревни.",
        ),
    ),
    "seek_madame_eva": QuestDef(
        id="seek_madame_eva",
        title="Гадание Мадам Евы",
        description="Вистани советуют погадать у Мадам Евы о судьбе в Баровии.",
        stages=(
            "Получить совет в таверне.",
            "Лагерь Мадам Евы — следующая локация после деревни (пока недоступен).",
        ),
    ),
    "church_doru": QuestDef(
        id="church_doru",
        title="Крик под алтарём",
        description=(
            "Из подвала церкви Баровии доносится голодный стон. "
            "Донавич молчит о сыне — Дору — пока вы сами не спуститесь."
        ),
        stages=(
            "Узнать у Донавича о крике под люком.",
            "Спуститься в подвал церкви.",
            "Решить судьбу Дору: бой, заточение или отступление.",
        ),
    ),
}


@dataclass
class QuestLog:
    # quest_id -> stage index; completed ids in done
    active: dict[str, int] = field(default_factory=dict)
    done: set[str] = field(default_factory=set)

    def has(self, quest_id: str) -> bool:
        return quest_id in self.active or quest_id in self.done

    def is_active(self, quest_id: str) -> bool:
        return quest_id in self.active

    def is_done(self, quest_id: str) -> bool:
        return quest_id in self.done

    def start(self, quest_id: str, stage: int = 0) -> str:
        if quest_id in self.done:
            return "Это дело уже завершено."
        if quest_id in self.active:
            return "Задание уже в журнале."
        if quest_id not in QUESTS:
            return "Неизвестное задание."
        self.active[quest_id] = stage
        q = QUESTS[quest_id]
        return f"Новое задание: {q.title}"

    def set_stage(self, quest_id: str, stage: int) -> str:
        """Advance only — never regress (prevents journal flicker after ritual)."""
        if quest_id not in self.active:
            return ""
        q = QUESTS[quest_id]
        stage = min(max(0, stage), len(q.stages) - 1)
        current = self.active[quest_id]
        if stage <= current:
            return ""
        self.active[quest_id] = stage
        return f"Обновление: {q.title} — {q.stages[stage]}"

    def complete(self, quest_id: str) -> str:
        self.active.pop(quest_id, None)
        self.done.add(quest_id)
        q = QUESTS.get(quest_id)
        title = q.title if q else quest_id
        return f"Задание выполнено: {title}"

    def lines(self) -> list[str]:
        lines: list[str] = []
        for qid, stage in self.active.items():
            q = QUESTS[qid]
            stage = min(stage, len(q.stages) - 1)
            lines.append(f"[ ] {q.title}: {q.stages[stage]}")
        for qid in sorted(self.done):
            q = QUESTS[qid]
            lines.append(f"[x] {q.title}")
        return lines
