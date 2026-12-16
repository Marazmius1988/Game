"""
Village of Barovia NPC dialogues (plot-aligned, original wording).

Node fields:
  text, choices[{text, next, require_*, hide_if_*}], actions[]
Actions: remember, set_flag, start_quest, set_quest_stage, complete_quest,
         give_item, open_shop, add_companion, remove_companion, end
Visibility: hide_if_companion, hide_if_party_full, require_not_companion, …
"""

from __future__ import annotations

DIALOGUES: dict[str, dict] = {
    "ismark": {
        "title": "Исмарк Младший",
        "start": "root",
        "nodes": {
            "root": {
                "text": (
                    "Исмарк кивает на свободный стул. «Садитесь. Вино за мой счёт — "
                    "если выслушаете. Мою сестру, Ирину, преследует сам хозяин этих земель. "
                    "Мне нужна ваша защита.»"
                ),
                "choices": [
                    {"text": "Расскажи подробнее.", "next": "explain"},
                    {"text": "Мы поможем.", "next": "accept", "hide_if_quest_active": "escort_ireena", "hide_if_quest_done": "escort_ireena"},
                    {
                        "text": "Как продвигается дело?",
                        "next": "status",
                        "require_quest_active": "escort_ireena",
                        "hide_if_flag": "ireena_met",
                    },
                    {
                        "text": "Как продвигается дело?",
                        "next": "status_burial",
                        "require_quest_active": "escort_ireena",
                        "require_flag": "ireena_met",
                        "hide_if_flag": "kolyan_buried",
                    },
                    {
                        "text": "Как продвигается дело?",
                        "next": "status_ready",
                        "require_quest_active": "escort_ireena",
                        "require_flag": "kolyan_buried",
                    },
                    {"text": "Мы похоронили Коляна.", "next": "after_burial", "require_flag": "kolyan_buried", "hide_if_remembered": "ismark_reward"},
                    {
                        "text": "Присоединяйся к отряду.",
                        "next": "recruit",
                        "require_flag": "ismark_ally",
                        "hide_if_companion": "ismark",
                        "hide_if_party_full": True,
                    },
                    {"text": "До встречи.", "next": "END"},
                ],
            },
            "recruit": {
                "text": (
                    "Исмарк поправляет ножны. «Хорошо. Меч и щит — мои. "
                    "Пока Ирина в опасности, я иду с вами.»"
                ),
                "actions": [
                    {"op": "add_companion", "companion": "ismark"},
                    {"op": "set_flag", "flag": "ismark_in_party"},
                ],
                "choices": [{"text": "Добро пожаловать.", "next": "END"}],
            },
            "explain": {
                "text": (
                    "«Страд хочет Ирину. Наш отец, бургомистр, умер три дня назад под осадой нежити. "
                    "Ирина в особняке. Я хочу увезти её в Валлаки — там крепкие стены. "
                    "Сначала зайдите к ней. Без похорон отца она никуда не двинется.»"
                ),
                "actions": [{"op": "remember", "topic": "ismark_explain"}],
                "choices": [
                    {"text": "Принимаем поручение.", "next": "accept", "hide_if_quest_active": "escort_ireena"},
                    {"text": "Вернуться.", "next": "root"},
                ],
            },
            "accept": {
                "text": (
                    "«Спасибо. Найдите Ирину в особняке бургомистра. Скажите, что пришли от Исмарка. "
                    "Когда будете готовы выступать — я пойду с вами, но только после того, как она будет в безопасности.»"
                ),
                "actions": [
                    {"op": "start_quest", "quest": "escort_ireena", "stage": 1},
                    {"op": "remember", "topic": "ismark_accepted"},
                    {"op": "set_flag", "flag": "ismark_ally"},
                ],
                "choices": [{"text": "Отправимся к особняку.", "next": "END"}],
            },
            "status": {
                "text": "«Ирина в особняке бургомистра. Скажите, что вы от меня. Без похорон отца она никуда не пойдёт.»",
                "choices": [{"text": "К особняку.", "next": "END"}],
            },
            "status_burial": {
                "text": (
                    "«Вы видели Ирину — хорошо. Теперь гроб к Донавичу в церковь "
                    "или прямо на кладбище, к участку для Коляна. Пока отец не в земле — она не уйдёт.»"
                ),
                "choices": [{"text": "Сделаем.", "next": "END"}],
            },
            "status_ready": {
                "text": (
                    "«Колян похоронен. Ирина может идти. Дорога на Валлаки ещё закрыта туманом — "
                    "когда путь откроется, я пойду с вами. Пока держитесь вместе.»"
                ),
                "choices": [{"text": "Ждём пути.", "next": "END"}],
            },
            "after_burial": {
                "text": (
                    "Исмарк выдыхает с облегчением. «Вы сделали то, на что деревня не решилась. "
                    "Возьмите это — скромно, но честно. Когда выдвинемся к Валлаки, я буду рядом.»"
                ),
                "actions": [
                    {"op": "add_gold", "cp": 500},
                    {"op": "set_quest_stage", "quest": "escort_ireena", "stage": 3},
                    {"op": "remember", "topic": "ismark_reward"},
                    {"op": "set_flag", "flag": "ismark_rewarded"},
                ],
                "choices": [
                    {
                        "text": "Тогда иди с нами сейчас.",
                        "next": "recruit",
                        "hide_if_companion": "ismark",
                        "hide_if_party_full": True,
                    },
                    {"text": "Благодарим.", "next": "END"},
                ],
            },
        },
    },
    "arik": {
        "title": "Арик Лоренск",
        "start": "root",
        "nodes": {
            "root": {
                "text": "Арик смотрит сквозь вас и тихо произносит: «Вино?» Кружки он протирает по кругу без конца.",
                "choices": [
                    {"text": "Купить вино.", "next": "END", "actions": [{"op": "open_shop", "shop": "arik"}]},
                    {"text": "Спросить о деревне.", "next": "mute"},
                    {"text": "Отойти.", "next": "END"},
                ],
            },
            "mute": {
                "text": "Он кивает в пустоту и снова берётся за тряпку. Больше вы ничего не добьётесь.",
                "actions": [{"op": "remember", "topic": "arik_mute"}],
                "choices": [
                    {"text": "Всё же купить вино.", "next": "END", "actions": [{"op": "open_shop", "shop": "arik"}]},
                    {"text": "Уйти.", "next": "END"},
                ],
            },
        },
    },
    "vistani_1": {
        "title": "Аленка",
        "start": "root",
        "nodes": {
            "root": {
                "text": "Вистани у входного стола поднимает бровь. «Платите по счетам — и нам будет проще говорить.»",
                "choices": [
                    {"text": "Где искать ответы о судьбе?", "next": "eva"},
                    {"text": "До свидания.", "next": "END"},
                ],
            },
            "eva": {
                "text": (
                    "«Идите к Мадам Еве. Она гадает на картах тарокка. Лагерь вистани за деревней — "
                    "туман знает дорогу, если вы ей повинуетесь.»"
                ),
                "actions": [
                    {"op": "start_quest", "quest": "seek_madame_eva", "stage": 0},
                    {"op": "remember", "topic": "told_eva"},
                ],
                "choices": [{"text": "Запомним.", "next": "END"}],
            },
        },
    },
    "vistani_2": {
        "title": "Мирабель",
        "start": "root",
        "nodes": {
            "root": {
                "text": "«Мы хозяйки этой таверны. Чужим здесь не рады… если только вы не платите и не слушаете советов.»",
                "choices": [
                    {"text": "Посоветуйте, куда идти.", "next": "tip"},
                    {"text": "Уйти.", "next": "END"},
                ],
            },
            "tip": {
                "text": "«Спросите Аленку про Мадам Еву. А Исмарк Младший весь вечер один в углу — у него беда семейная.»",
                "actions": [{"op": "remember", "topic": "mira_tip"}],
                "choices": [{"text": "Спасибо.", "next": "END"}],
            },
        },
    },
    "vistani_3": {
        "title": "Сорвия",
        "start": "root",
        "nodes": {
            "root": {
                "text": "Сорвия молча считает монеты. «Говорите коротко.»",
                "choices": [
                    {"text": "Кто правит этой землёй?", "next": "strahd"},
                    {"text": "Молча уйти.", "next": "END"},
                ],
            },
            "strahd": {
                "text": "«Дьявол. Не произносите имя вслух, если хотите дожить до утра.»",
                "actions": [{"op": "remember", "topic": "sorvia_warning"}],
                "choices": [{"text": "…", "next": "END"}],
            },
        },
    },
    "bildrath_npc": {
        "title": "Бильдрат Кантемир",
        "start": "root",
        "nodes": {
            "root": {
                "text": (
                    "«Лавка Бильдрата. Товары — только то, что стоит до двадцати пяти золотых по старым прейскурантам. "
                    "Цена у меня — вдесятеро. Не торгуюсь. Если нужно — заплатите.»"
                ),
                "choices": [
                    {"text": "Показать товары.", "next": "END", "actions": [{"op": "open_shop", "shop": "bildrath"}]},
                    {"text": "Почему так дорого?", "next": "why"},
                    {"text": "Уйти.", "next": "END"},
                ],
            },
            "why": {
                "text": "«Конкурентов нет. Туман не отпускает. Спрос есть — цена есть. Парривимпл! Смотри за складом.»",
                "actions": [{"op": "remember", "topic": "bildrath_why"}],
                "choices": [
                    {"text": "Ладно, покажи товар.", "next": "END", "actions": [{"op": "open_shop", "shop": "bildrath"}]},
                    {"text": "Не буду покупать.", "next": "END"},
                ],
            },
        },
    },
    "parriwimple": {
        "title": "Парривимпл",
        "start": "root",
        "nodes": {
            "root": {
                "text": "Здоровяк улыбается простодушно. «Дядя сказал: чужих не бить, если они платят. Я Парривимпл.»",
                "choices": [
                    {"text": "Ты сильный. Не хочешь приключений?", "next": "adventure", "require_quest_active": "escort_ireena"},
                    {"text": "Береги лавку.", "next": "END"},
                ],
            },
            "adventure": {
                "text": (
                    "«В замок? Дядя не пустит… Но если надо спасать Ирину — она добрая — я подумаю. "
                    "Сначала скажи дяде. Он главный.»"
                ),
                "actions": [{"op": "remember", "topic": "parri_ireena"}],
                "choices": [{"text": "Хорошо.", "next": "END"}],
            },
        },
    },
    "mad_mary_npc": {
        "title": "Безумная Мэри",
        "start": "root",
        "nodes": {
            "root": {
                "text": "Женщина на полу сжимает куклу и тихо всхлипывает. Резкий тон её только глубже уводит в себя.",
                "choices": [
                    {
                        "text": "(Мягко) Кто причинил вам боль?",
                        "next": "gentle",
                        "hide_if_remembered": "mary_gentle",
                    },
                    {
                        "text": "О кукле и Гертруде…",
                        "next": "gentle_again",
                        "require_remembered": "mary_gentle",
                    },
                    {"text": "(Жёстко) Перестаньте рыдать и говорите!", "next": "harsh"},
                    {"text": "Оставить её.", "next": "END"},
                ],
            },
            "harsh": {
                "text": "Она только сильнее прижимает куклу и не отвечает ни слова.",
                "actions": [{"op": "remember", "topic": "mary_harsh"}],
                "choices": [{"text": "Уйти.", "next": "END"}],
            },
            "gentle": {
                "text": (
                    "«Гертруда… моя девочка. Я прятала её всю жизнь. Неделю назад ушла и не вернулась. "
                    "Возьмите куклу… если найдёте её — верните. Куклу сделал Блинский из Валлаки.»"
                ),
                "actions": [
                    {"op": "start_quest", "quest": "find_gertruda", "stage": 0},
                    {"op": "give_item", "item": "blinsky_doll"},
                    {"op": "remember", "topic": "mary_gentle"},
                    {"op": "set_flag", "flag": "has_blinsky_doll"},
                ],
                "choices": [{"text": "Мы поищем Гертруду.", "next": "END"}],
            },
            "gentle_again": {
                "text": "«Куклу я уже отдала. Найдите Гертруду… пожалуйста.»",
                "choices": [{"text": "Мы ищем.", "next": "END"}],
            },
        },
    },
    "ireena": {
        "title": "Ирина Коляна",
        "start": "root",
        "nodes": {
            "root": {
                "text": (
                    "Ирина стоит у заколоченных окон. «Если вы от Страда — уходите. "
                    "Если нет… Исмарк прислал вас?»"
                ),
                "choices": [
                    {
                        "text": "Да, Исмарк просил защитить вас.",
                        "next": "trust",
                        "require_quest_active": "escort_ireena",
                        "hide_if_remembered": "ireena_trust",
                    },
                    {"text": "Мы просто чужаки. Что случилось?", "next": "story"},
                    {
                        "text": "О гробе…",
                        "next": "coffin",
                        "hide_if_remembered": "took_coffin",
                        "hide_if_flag": "kolyan_buried",
                    },
                    {
                        "text": "Гроб у нас.",
                        "next": "have_coffin",
                        "require_remembered": "took_coffin",
                        "hide_if_flag": "kolyan_buried",
                    },
                    {
                        "text": "Колян похоронен.",
                        "next": "buried",
                        "require_flag": "kolyan_buried",
                        "hide_if_remembered": "ireena_after_burial",
                    },
                    {
                        "text": "Идите с нами — в отряд.",
                        "next": "recruit",
                        "require_flag": "ireena_ready",
                        "hide_if_companion": "ireena",
                        "hide_if_party_full": True,
                    },
                    {"text": "Прощайте.", "next": "END"},
                ],
            },
            "recruit": {
                "text": (
                    "Ирина кивает коротко. «Рапира у меня всегда при себе. "
                    "Ведите — но не смейте предавать.»"
                ),
                "actions": [
                    {"op": "add_companion", "companion": "ireena"},
                    {"op": "set_flag", "flag": "ireena_in_party"},
                ],
                "choices": [{"text": "Держитесь рядом.", "next": "END"}],
            },
            "trust": {
                "text": (
                    "Она ослабляет хватку на двери. «Тогда слушайте. Отец мёртв. Волки и мертвецы ломились ночами. "
                    "Я не уйду из деревни, пока его не похоронят у Донавича. Помогите — и я пойду с вами.»"
                ),
                "actions": [
                    {"op": "start_quest", "quest": "bury_kolyan", "stage": 0},
                    {"op": "set_quest_stage", "quest": "escort_ireena", "stage": 2},
                    {"op": "remember", "topic": "ireena_trust"},
                    {"op": "set_flag", "flag": "ireena_met"},
                ],
                "choices": [
                    {
                        "text": "Мы отнесём гроб к церкви.",
                        "next": "take_coffin",
                        "hide_if_remembered": "took_coffin",
                    },
                    {"text": "Сначала осмотримся.", "next": "END"},
                ],
            },
            "story": {
                "text": (
                    "«Меня дважды кусал он. Деревня боится меня. Исмарк — единственный, кто не отвернулся. "
                    "Отец лежит в гробу в гостиной.»"
                ),
                "actions": [{"op": "remember", "topic": "ireena_story"}],
                "choices": [{"text": "Понятно.", "next": "root"}],
            },
            "coffin": {
                "text": "«Это Колян Индирович. Отнесите его Донавичу. Больше никто не решится.»",
                "choices": [
                    {
                        "text": "Взять гроб с собой (в инвентарь).",
                        "next": "take_coffin",
                        "hide_if_remembered": "took_coffin",
                    },
                    {"text": "Позже.", "next": "END"},
                ],
            },
            "have_coffin": {
                "text": "«Вы уже несёте отца. К церкви — к Донавичу.»",
                "choices": [{"text": "Идём.", "next": "END"}],
            },
            "take_coffin": {
                "text": "Вы поднимаете простой деревянный гроб. Ирина кивает. «К церкви. Пожалуйста.»",
                "actions": [
                    {"op": "start_quest", "quest": "bury_kolyan", "stage": 0},
                    {"op": "give_item", "item": "kolyan_coffin"},
                    {"op": "set_quest_stage", "quest": "bury_kolyan", "stage": 1},
                    {"op": "set_flag", "flag": "carrying_kolyan"},
                    {"op": "remember", "topic": "took_coffin"},
                ],
                "choices": [{"text": "К Донавичу.", "next": "END"}],
            },
            "buried": {
                "text": (
                    "Ирина закрывает глаза. «Отец свободен от этой земли… насколько это возможно. "
                    "Теперь я готова идти. Валлаки — или куда скажет Донавич.»"
                ),
                "actions": [
                    {"op": "set_quest_stage", "quest": "escort_ireena", "stage": 3},
                    {"op": "complete_quest", "quest": "bury_kolyan"},
                    {"op": "remember", "topic": "ireena_after_burial"},
                    {"op": "set_flag", "flag": "ireena_ready"},
                ],
                "choices": [
                    {
                        "text": "Тогда идите с нами в отряд.",
                        "next": "recruit",
                        "hide_if_companion": "ireena",
                        "hide_if_party_full": True,
                    },
                    {"text": "Мы защитим вас.", "next": "END"},
                ],
            },
        },
    },
    "donavich": {
        "title": "Донавич",
        "start": "root",
        "nodes": {
            "root": {
                "text": (
                    "Священник прерывает молитву. Из-под пола снова доносится крик. "
                    "«Утренний Владыка… Чем могу помочь живым, пока мёртвые не спят?»"
                ),
                "choices": [
                    {
                        "text": "Мы принесли тело Коляна.",
                        "next": "burial",
                        "require_item": "kolyan_coffin",
                        "hide_if_flag": "kolyan_buried",
                    },
                    {
                        "text": "Гроб у вас. Готовы к обряду?",
                        "next": "ready_burial",
                        "require_flag": "kolyan_at_church",
                        "hide_if_flag": "kolyan_buried",
                    },
                    {
                        "text": "Что за крик внизу?",
                        "next": "doru",
                        "hide_if_any_flags": ["doru_defeated", "doru_locked"],
                    },
                    {
                        "text": "О Дору…",
                        "next": "doru_after_kill",
                        "require_flag": "doru_defeated",
                    },
                    {
                        "text": "О Дору…",
                        "next": "doru_after_lock",
                        "require_flag": "doru_locked",
                    },
                    {"text": "О похоронах / Ирине.", "next": "advice", "require_flag": "kolyan_buried"},
                    {"text": "Прощайте.", "next": "END"},
                ],
            },
            "doru": {
                "text": (
                    "Лицо Донавича темнеет. «Мой сын. Дору. Жажда взяла его раньше, чем молитвы. "
                    "Люк ведёт вниз. Если спуститесь — говорите с ним… или бейте. "
                    "Я уже не знаю, что милосерднее.»"
                ),
                "actions": [
                    {"op": "remember", "topic": "donavich_doru"},
                    {"op": "start_quest", "quest": "church_doru", "stage": 0},
                    {"op": "set_flag", "flag": "heard_doru_cry"},
                ],
                "choices": [
                    {"text": "Мы спустимся.", "next": "END"},
                    {"text": "Пока не готовы.", "next": "END"},
                ],
            },
            "doru_after_kill": {
                "text": (
                    "Донавич закрывает глаза. «Значит, сын мёртв во второй раз. "
                    "Пусть Утренний Владыка судит меня, а не вас. Спасибо, что кончили муку.»"
                ),
                "actions": [{"op": "remember", "topic": "donavich_doru_dead"}],
                "choices": [{"text": "Держитесь.", "next": "END"}],
            },
            "doru_after_lock": {
                "text": (
                    "«Вы заперли его… и оставили живым. Цепь снова держит. "
                    "Я буду молиться у люка каждую ночь. Это не победа — но и не убийство. Спасибо.»"
                ),
                "actions": [{"op": "remember", "topic": "donavich_doru_locked"}],
                "choices": [{"text": "Берегите засов.", "next": "END"}],
            },
            "burial": {
                "text": (
                    "«Наконец-то. На рассвете предадим его земле на кладбище. "
                    "Вы сделали доброе дело для этой проклятой долины.»"
                ),
                "actions": [
                    {"op": "set_flag", "flag": "kolyan_at_church"},
                    {"op": "set_quest_stage", "quest": "bury_kolyan", "stage": 2},
                    {"op": "remember", "topic": "coffin_received"},
                ],
                "choices": [
                    {"text": "Провести похороны сейчас (на кладбище).", "next": "do_burial"},
                    {"text": "Скоро вернёмся к обряду.", "next": "END"},
                ],
            },
            "ready_burial": {
                "text": "«Кладбище ждёт. Проведём обряд?»",
                "choices": [
                    {"text": "Да, хороним сейчас.", "next": "do_burial"},
                    {"text": "Ещё не сейчас.", "next": "END"},
                ],
            },
            "do_burial": {
                "text": (
                    "На кладбище Донавич читает молитвы Утреннему Владыке. Гроб опущен. "
                    "«Ирина должна уехать — в аббатство у Крезка или в Валлаки. Держите этот символ.»"
                ),
                "actions": [
                    {"op": "set_flag", "flag": "kolyan_buried"},
                    {"op": "set_flag", "flag": "carrying_kolyan", "value": False},
                    {"op": "complete_quest", "quest": "bury_kolyan"},
                    {"op": "set_quest_stage", "quest": "escort_ireena", "stage": 3},
                    {"op": "give_item", "item": "morninglord_symbol"},
                    {"op": "remember", "topic": "burial_done"},
                    {"op": "take_item", "item": "kolyan_coffin"},
                ],
                "choices": [{"text": "Скажем Ирине.", "next": "END"}],
            },
            "advice": {
                "text": "«Увезите Ирину далеко от замка. Валлаки крепок. Аббатство… когда-то было светочем. Будьте осторожны.»",
                "choices": [{"text": "Благословите нас.", "next": "END"}],
            },
        },
    },
    "rose": {
        "title": "Роза",
        "start": "root",
        "nodes": {
            "root": {
                "text": (
                    "Девочка поднимает лицо. «Пожалуйста… наш брат Вальтер в доме. "
                    "Там страшно. Мама и папа не спускаются. Вы поможете?»"
                ),
                "choices": [
                    {
                        "text": "Расскажи, что случилось.",
                        "next": "explain",
                        "hide_if_remembered": "rose_explain",
                    },
                    {
                        "text": "Мы войдём в дом.",
                        "next": "accept",
                        "hide_if_quest_active": "death_house",
                        "hide_if_quest_done": "death_house",
                    },
                    {
                        "text": "Мы уже внутри искали…",
                        "next": "status",
                        "require_quest_active": "death_house",
                        "hide_if_quest_done": "death_house",
                        "hide_if_flag": "death_house_ritual_seen",
                    },
                    {
                        "text": "Мы знаем правду о доме.",
                        "next": "farewell",
                        "require_flag": "death_house_ritual_seen",
                        "hide_if_quest_done": "death_house",
                    },
                    {"text": "Позже.", "next": "END"},
                ],
            },
            "explain": {
                "text": (
                    "«Вальтер плачет наверху… или внизу — дом путает. "
                    "Мы боимся монстра. Родители молятся в темноте и не открывают нам.»"
                ),
                "actions": [{"op": "remember", "topic": "rose_explain"}],
                "choices": [
                    {
                        "text": "Хорошо. Мы поможем.",
                        "next": "accept",
                        "hide_if_quest_active": "death_house",
                    },
                    {"text": "Мне нужно подумать.", "next": "END"},
                ],
            },
            "accept": {
                "text": (
                    "Роза кивает на тёмный особняк. «Дверь откроется для вас. "
                    "Обыщите этажи, чердак и подвал. Найдите Вальтера. Мы подождём у тропы.»"
                ),
                "actions": [
                    {"op": "start_quest", "quest": "death_house", "stage": 1},
                    {"op": "set_flag", "flag": "death_house_invited"},
                    {"op": "remember", "topic": "rose_accepted"},
                ],
                "choices": [{"text": "Идём к дому.", "next": "END"}],
            },
            "status": {
                "text": "__ROSE_STATUS__",
                "choices": [{"text": "Продолжим искать.", "next": "END"}],
            },
            "farewell": {
                "text": (
                    "Лицо Розы становится прозрачнее тумана. «Теперь вы видите. "
                    "Мы давно не из живых. Дневник, чердак и круг — вы собрали правду дома. "
                    "Вальтера вам не спасти так, как хотели мы. "
                    "Идите в деревню. Там ещё есть живые, которым нужна помощь.»"
                ),
                "actions": [
                    {"op": "complete_quest", "quest": "death_house"},
                    {"op": "set_flag", "flag": "death_house_escaped"},
                    {"op": "remember", "topic": "rose_farewell"},
                    {"op": "end_prologue", "location": "village_barovia"},
                ],
                "choices": [{"text": "Прощайте…", "next": "END"}],
            },
        },
    },
    "thorn": {
        "title": "Торн",
        "start": "root",
        "nodes": {
            "root": {
                "text": "Мальчик смотрит исподлобья. «Сестра скажет лучше. Но Вальтер… он маленький. Помогите.»",
                "choices": [
                    {
                        "text": "Мы поможем вашей семье.",
                        "next": "push_rose",
                        "hide_if_quest_active": "death_house",
                        "hide_if_quest_done": "death_house",
                    },
                    {
                        "text": "После подвала…",
                        "next": "after",
                        "require_flag": "death_house_ritual_seen",
                        "hide_if_quest_done": "death_house",
                    },
                    {"text": "Кивнуть и отойти.", "next": "END"},
                ],
            },
            "push_rose": {
                "text": (
                    "Торн кивает на особняк. «Дверь откроется. Обыщите дом сверху донизу. "
                    "Роза подождёт у тропы.»"
                ),
                "actions": [
                    {"op": "start_quest", "quest": "death_house", "stage": 1},
                    {"op": "set_flag", "flag": "death_house_invited"},
                    {"op": "remember", "topic": "thorn_accepted"},
                ],
                "choices": [{"text": "Идём к дому.", "next": "END"}],
            },
            "after": {
                "text": (
                    "Торн почти невидим. «Если видели дневник, чердак и круг — "
                    "скажите Розе правду. Туман отпустит.»"
                ),
                "choices": [{"text": "К Розе.", "next": "END"}],
            },
        },
    },
    "nursemaid": {
        "title": "Призрак няни",
        "start": "root",
        "nodes": {
            "root": {
                "text": (
                    "Холодный шёпот: «Дитя… дитя ушло туда, куда няне нельзя. "
                    "Хозяева звали тьму. Колыбель пуста с тех пор.»"
                ),
                "actions": [
                    {"op": "remember", "topic": "nursemaid_warn"},
                    {"op": "set_flag", "flag": "met_nursemaid"},
                ],
                "choices": [
                    {"text": "Где искать ответы?", "next": "hint"},
                    {
                        "text": "Мы знаем правду о детях.",
                        "next": "rest",
                        "require_flag": "found_children_truth",
                        "hide_if_flag": "nursemaid_laid_rest",
                    },
                    {"text": "Отступить.", "next": "END"},
                ],
            },
            "hint": {
                "text": (
                    "«Сначала слова хозяев — дневник на столе. Потом чердак: то, что осталось от детей. "
                    "Лишь затем подвал — алтарь и круг, которому они кланялись.»"
                ),
                "choices": [{"text": "Понятно.", "next": "END"}],
            },
            "rest": {
                "text": (
                    "Силуэт кивает — почти благодарно. «Тогда няне больше не за чем сторожить колыбель.» "
                    "Холод ослабевает."
                ),
                "actions": [
                    {"op": "set_flag", "flag": "nursemaid_laid_rest"},
                    {"op": "remember", "topic": "nursemaid_rest"},
                    {"op": "add_xp", "xp": 25},
                ],
                "choices": [{"text": "Покойтесь.", "next": "END"}],
            },
        },
    },
    "dh_ritual": {
        "title": "Ритуальный круг",
        "start": "root",
        "nodes": {
            "root": {
                "text": "Круг на камне. Свечи. Знак, от которого холодеет затылок. Воздух густеет.",
                "choices": [
                    {
                        "text": "Склониться к кругу.",
                        "next": "reveal",
                        "hide_if_flag": "death_house_ritual_seen",
                        "require_all_flags": [
                            "read_durst_journal",
                            "found_children_truth",
                            "examined_cult_altar",
                        ],
                    },
                    {
                        "text": "Попытаться склониться…",
                        "next": "blocked",
                        "hide_if_flag": "death_house_ritual_seen",
                        "hide_if_all_flags": [
                            "read_durst_journal",
                            "found_children_truth",
                            "examined_cult_altar",
                        ],
                    },
                    {
                        "text": "Круг уже открыл правду.",
                        "next": "again",
                        "require_flag": "death_house_ritual_seen",
                    },
                    {"text": "Отойти.", "next": "END"},
                ],
            },
            "blocked": {
                "text": "__RITUAL_BLOCK__",
                "choices": [{"text": "Искать дальше по дому.", "next": "END"}],
            },
            "reveal": {
                "text": (
                    "В памяти дома вспыхивает чужая воля: семья Дёрст звала Страда фон Заровича "
                    "как господина и гостя. То, что они сделали во имя его милости, "
                    "осквернило и детей, и Вальтера. Круг насытился вашей готовностью — "
                    "дом больше не станет притворяться гостеприимным."
                ),
                "actions": [
                    {"op": "set_flag", "flag": "death_house_ritual_seen"},
                    {"op": "set_quest_stage", "quest": "death_house", "stage": 5},
                    {"op": "remember", "topic": "ritual_seen"},
                ],
                "choices": [
                    {
                        "text": "К выходу — дом ещё ударит. Потом — правда Розе.",
                        "next": "END",
                    }
                ],
            },
            "again": {
                "text": (
                    "Круг уже сказал своё. У порога дом обрушит гнев — "
                    "железного стража и тень склепа. После победы скажите Розе правду."
                ),
                "choices": [{"text": "К выходу.", "next": "END"}],
            },
        },
    },

    "doru": {
        "title": "Дору",
        "start": "root",
        "nodes": {
            "root": {
                "text": (
                    "Цепь звенит. Юноша поднимает лицо — глаза голодные, губы дрожат. "
                    "«Отец… молится наверху. А я… я слышу кровь в ваших жилах. "
                    "Уйдите. Или убейте. Или… заприте дверь, если ещё можете смотреть на меня.»"
                ),
                "actions": [
                    {"op": "set_flag", "flag": "doru_met"},
                    {"op": "start_quest", "quest": "church_doru", "stage": 2},
                    {"op": "set_quest_stage", "quest": "church_doru", "stage": 2},
                ],
                "choices": [
                    {
                        "text": "Напасть на Дору.",
                        "next": "END",
                        "actions": [
                            {"op": "start_combat", "encounter": "doru_combat"},
                        ],
                    },
                    {
                        "text": "Успокоить и запереть в клетке (ХАР/МУД DC 13).",
                        "next": "locked",
                        "actions": [
                            {
                                "op": "ability_check",
                                "ability": "cha_or_wis",
                                "dc": 13,
                                "success": "locked",
                                "fail": "ambush",
                            }
                        ],
                    },
                    {
                        "text": "Отступить наверх и закрыть люк.",
                        "next": "retreat",
                    },
                ],
            },
            "locked": {
                "text": (
                    "Вы говорите тихо, как с испуганным ребёнком — и как со зверем. "
                    "Дору отступает в клетку сам. Засов падает. Жажда бьётся о прутья, но держит."
                ),
                "actions": [
                    {"op": "set_flag", "flag": "doru_locked"},
                    {"op": "set_flag", "flag": "doru_met"},
                    {"op": "complete_quest", "quest": "church_doru"},
                    {"op": "add_xp", "xp": 100},
                    {"op": "remember", "topic": "doru_locked"},
                ],
                "choices": [{"text": "Подняться к Донавичу.", "next": "END"}],
            },
            "ambush": {
                "text": (
                    "Слово срывается. Дору взвивается с пола — клыки, слёзы и удар в одном рывке. "
                    "Разговор кончен."
                ),
                "choices": [
                    {
                        "text": "К бою!",
                        "next": "END",
                        "actions": [{"op": "start_combat", "encounter": "doru_combat"}],
                    }
                ],
            },
            "retreat": {
                "text": "Вы пятитесь к лестнице. Люк закрывается над стоном. Крик останется ждать.",
                "choices": [{"text": "Наверх.", "next": "END"}],
            },
        },
    },
}

# Map interior / world object id -> dialogue id

NPC_DIALOGUE_ID = {
    "ismark": "ismark",
    "arik": "arik",
    "vistani_1": "vistani_1",
    "vistani_2": "vistani_2",
    "vistani_3": "vistani_3",
    "bildrath_npc": "bildrath_npc",
    "parriwimple": "parriwimple",
    "mad_mary_npc": "mad_mary_npc",
    "ireena": "ireena",
    "donavich": "donavich",
    "rose": "rose",
    "thorn": "thorn",
    "nursemaid": "nursemaid",
    "dh_ritual": "dh_ritual",
    "doru": "doru",
}
