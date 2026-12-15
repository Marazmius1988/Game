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
        description="Дети Роза и Торн просят спасти младшего брата Вальтера в старом доме Дёрстов.",
        stages=(
            "Выслушать Розу и Торна на тропе.",
            "Обыскать дом Дёрстов — этажи и комнаты.",
            "Узнать правду семьи: чердак, дневник, подвал.",
            "Коснуться ритуального круга в подвале.",
            "Вернуться к детям и выйти из тумана к деревне.",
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
            "Отправиться с Ириной к Валлаки (позже).",
        ),
    ),
    "bury_kolyan": QuestDef(
        id="bury_kolyan",
        title="Похороны бургомистра",
        description="Ирина не покинет деревню, пока тело Коляна Индировича не предадут земле.",
        stages=(
            "Узнать о смерти Коляна в особняке.",
            "Доставить гроб к Донавичу в церковь.",
            "Похоронить на кладбище на рассвете.",
        ),
    ),
    "find_gertruda": QuestDef(
        id="find_gertruda",
        title="Пропавшая Гертруда",
        description="Безумная Мэри ищет дочь Гертруду, сбежавшую неделю назад.",
        stages=(
            "Выслушать Мэри мягко.",
            "Искать следы Гертруды в долине (замок Равенлофт — позже).",
        ),
    ),
    "seek_madame_eva": QuestDef(
        id="seek_madame_eva",
        title="Гадание Мадам Евы",
        description="Вистани советуют погадать у Мадам Евы о судьбе в Баровии.",
        stages=(
            "Получить совет в таверне.",
            "Найти лагерь Мадам Евы (позже).",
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
        if quest_id not in self.active:
            return ""
        self.active[quest_id] = stage
        q = QUESTS[quest_id]
        stage = min(stage, len(q.stages) - 1)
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
