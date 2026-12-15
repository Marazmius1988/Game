"""Interior maps: layouts, objects, enter/exit."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import pygame

from game import config
from game.gfx.fonts import get_font
from game.gfx.interiors import bake_interior


# Legend for layout strings
# # wall  . floor  , carpet  = furniture(solid)  D door/exit  ~ grave soil

CHAR_TILE = {
    "#": 1,
    ".": 0,
    ",": 3,
    "=": 4,
    "D": 2,
    "~": 5,
}


@dataclass(frozen=True)
class InteriorObject:
    id: str
    kind: str  # npc | item | prop | hazard | portal
    name: str
    x: int
    y: int
    item_id: str = ""
    examine: str = ""
    blocks: bool = False
    portal_to: str = ""


@dataclass
class InteriorMap:
    id: str
    name: str
    style: str
    width: int
    height: int
    tiles: list[list[int]]
    spawn: tuple[int, int]
    objects: list[InteriorObject] = field(default_factory=list)
    building_id: str = ""
    _baked: pygame.Surface | None = field(default=None, repr=False)

    def blocks(self, tx: int, ty: int) -> bool:
        if tx < 0 or ty < 0 or tx >= self.width or ty >= self.height:
            return True
        tile = self.tiles[ty][tx]
        if tile in {1, 4}:
            return True
        for obj in self.objects:
            if obj.blocks and obj.x == tx and obj.y == ty:
                return True
        return False

    def is_exit(self, tx: int, ty: int) -> bool:
        if tx < 0 or ty < 0 or tx >= self.width or ty >= self.height:
            return False
        return self.tiles[ty][tx] == 2

    def object_at(self, tx: int, ty: int, radius: int = 1) -> InteriorObject | None:
        best = None
        best_d = 99
        for obj in self.objects:
            d = abs(obj.x - tx) + abs(obj.y - ty)
            if d <= radius and d < best_d:
                best = obj
                best_d = d
        return best

    def spawn_pixels(self) -> tuple[float, float]:
        return (
            self.spawn[0] * config.TILE_SIZE + config.TILE_SIZE / 2,
            self.spawn[1] * config.TILE_SIZE + config.TILE_SIZE / 2,
        )

    def ensure_baked(self) -> pygame.Surface:
        if self._baked is None:
            self._baked = bake_interior(self).convert()
        return self._baked

    def draw(self, surface: pygame.Surface, camera_x: float, camera_y: float) -> None:
        from game.gfx.interiors import draw_interior_object

        baked = self.ensure_baked()
        src = pygame.Rect(int(camera_x), int(camera_y), surface.get_width(), surface.get_height())
        src = src.clip(baked.get_rect())
        if src.width > 0 and src.height > 0:
            surface.blit(baked, (src.x - int(camera_x), src.y - int(camera_y)), src)

        # Live pickups: not baked, so removing from self.objects hides them at once.
        font = get_font("consolas", 11)
        ts = config.TILE_SIZE
        for obj in self.objects:
            if obj.kind != "item":
                continue
            draw_interior_object(
                surface, obj, self.style, ts, font, camera_x=camera_x, camera_y=camera_y
            )


def _parse_layout(rows: list[str]) -> tuple[list[list[int]], int, int]:
    height = len(rows)
    width = max(len(r) for r in rows)
    tiles: list[list[int]] = []
    for row in rows:
        line = row.ljust(width, "#")
        tiles.append([CHAR_TILE.get(ch, 1) for ch in line])
    return tiles, width, height


def _obj(**kwargs) -> InteriorObject:
    return InteriorObject(**kwargs)


def _make(
    id: str,
    name: str,
    style: str,
    layout: list[str],
    spawn: tuple[int, int],
    objects: list[InteriorObject],
    building_id: str = "",
) -> InteriorMap:
    tiles, w, h = _parse_layout(layout)
    return InteriorMap(
        id=id,
        name=name,
        style=style,
        width=w,
        height=h,
        tiles=tiles,
        spawn=spawn,
        objects=objects,
        building_id=building_id or id,
    )


@lru_cache(maxsize=1)
def all_interiors() -> dict[str, InteriorMap]:
    data = {
        "bildrath": _make(
            "bildrath",
            "Лавка Бильдрата",
            "shop",
            [
                "##############",
                "#............#",
                "#.==....==...#",
                "#.==....==...#",
                "#............#",
                "#....==......#",
                "#............#",
                "#......D.....#",
                "##############",
            ],
            spawn=(7, 6),
            objects=[
                _obj(id="bildrath_npc", kind="npc", name="Бильдрат Кантемир", x=3, y=2, blocks=True,
                     examine="Хозяин лавки. Цены ×10, без торга: «Если нужно — заплатите»."),
                _obj(id="parriwimple", kind="npc", name="Парривимпл", x=10, y=3, blocks=True,
                     examine="Племянник и силач на складе. Предан дяде, простоват, но опасен в драке."),
                _obj(id="shop_rope", kind="item", name="Верёвка", x=3, y=4, item_id="shop_rope",
                     examine="Верёвка 50 футов. У Бильдрата — вдесятеро дороже обычной цены."),
                _obj(id="shop_torch", kind="item", name="Факелы", x=5, y=4, item_id="shop_torch",
                     examine="Связка факелов. В лавке берут десятикратную цену."),
                _obj(id="shop_rations", kind="item", name="Пайки", x=9, y=4, item_id="shop_rations",
                     examine="Сухие пайки на полке. Дороже некуда — конкурентов в деревне нет."),
            ],
        ),
        "blood_of_vine": _make(
            "blood_of_vine",
            "Таверна «Кровь виноградной лозы»",
            "tavern",
            [
                "################",
                "#,,,,,,,,,,,,,,#",
                "#,==,,==,,==,,,#",
                "#,,,,,,,,,,,,,,#",
                "#,,,,====,,,,,,#",
                "#,,,,,,,,,,,,,,#",
                "#,,==,,,,,,==,,#",
                "#,,,,,,,,,,,,,,#",
                "#.......D......#",
                "################",
            ],
            spawn=(8, 7),
            objects=[
                _obj(id="arik", kind="npc", name="Арик Лоренск", x=8, y=4, blocks=True,
                     examine="Бармен безжизненно протирает кружки по кругу. Принимает заказ на вино и снова молчит."),
                _obj(id="ismark", kind="npc", name="Исмарк Младший", x=3, y=6, blocks=True,
                     examine="Сын бургомистра в углу с вином. Просит защитить приёмную сестру Ирину и проводить её в Валлаки."),
                _obj(id="vistani_1", kind="npc", name="Аленка (вистани)", x=12, y=2, blocks=True,
                     examine="Одна из хозяек таверны. Следит, чтобы платили по счетам."),
                _obj(id="vistani_2", kind="npc", name="Мирабель (вистани)", x=13, y=2, blocks=True,
                     examine="Вистани у входного стола. Может посоветовать гадание у Мадам Евы."),
                _obj(id="vistani_3", kind="npc", name="Сорвия (вистани)", x=14, y=3, blocks=True,
                     examine="Третья хозяйка. К чужакам холодна, пока те не с вистани."),
                _obj(id="wine_cup", kind="item", name="Бокал вина", x=7, y=4, item_id="barovian_wine_cup",
                     examine="Маленький бокал — 1 мм."),
                _obj(id="wine_jug", kind="item", name="Кувшин вина", x=9, y=4, item_id="barovian_wine_jug",
                     examine="Кувшин вина — 1 см."),
                _obj(id="hearth", kind="prop", name="Очаг", x=8, y=1, blocks=True,
                     examine="Единственный тёплый свет на площади — колонна огня в тумане таверны."),
            ],
        ),
        "mad_mary": _make(
            "mad_mary",
            "Дом Безумной Мэри",
            "mad_mary",
            [
                "############",
                "#..........#",
                "#..==..==..#",
                "#..........#",
                "#....==....#",
                "#..........#",
                "#....D.....#",
                "############",
            ],
            spawn=(5, 5),
            objects=[
                _obj(id="mad_mary_npc", kind="npc", name="Безумная Мэри", x=5, y=2, blocks=True,
                     examine="Сидит на полу спальни со сломанной куклой. Говорит только с тем, кто мягок с ней. Дочь Гертруда пропала."),
                _obj(id="blinsky_doll", kind="item", name="Сломанная кукла", x=6, y=2, item_id="blinsky_doll",
                     examine="Кукла в мешковине со злобным взглядом. Бирка: «Нет веселья без Блинского!»"),
                _obj(id="barricade", kind="prop", name="Баррикада", x=2, y=4, blocks=True,
                     examine="Дом забит изнутри. Мэри прятала дочь здесь всю её жизнь."),
            ],
        ),
        "burgomaster": _make(
            "burgomaster",
            "Особняк бургомистра",
            "mansion",
            [
                "##################",
                "#,,,,,,,,,,,,,,,,#",
                "#,==,,,,==,,,,==,#",
                "#,,,,,,,,,,,,,,,,#",
                "#,,,,======,,,,,,#",
                "#,,,,,,,,,,,,,,,,#",
                "#,,==,,,,,,==,,,,#",
                "#,,,,,,,,,,,,,,,,#",
                "#........D.......#",
                "##################",
            ],
            spawn=(9, 7),
            objects=[
                _obj(id="ireena", kind="npc", name="Ирина Коляна", x=4, y=6, blocks=True,
                     examine="Приёмная дочь бургомистра. Дважды укушена Страдом. Не уйдёт, пока отца не похоронят."),
                _obj(id="kolyan_coffin", kind="item", name="Гроб Коляна", x=9, y=4, item_id="kolyan_coffin", blocks=True,
                     examine="Простой деревянный гроб на полу гостиной. Колян Индирович мёртв три дня."),
                _obj(id="flowers", kind="item", name="Увядшие цветы", x=10, y=4, item_id="wilted_flowers",
                     examine="Цветы вокруг гроба уже теряют запах."),
                _obj(id="symbol_1", kind="item", name="Святой символ", x=3, y=2, item_id="morninglord_symbol",
                     examine="Деревянный солнечный символ Утреннего Владыки на стене."),
                _obj(id="symbol_2", kind="item", name="Святой символ", x=14, y=2, item_id="morninglord_symbol",
                     examine="Ещё один святой символ — в каждой комнате особняка."),
                _obj(id="boards", kind="prop", name="Заколоченные окна", x=1, y=3, blocks=True,
                     examine="Окна забиты досками. Снаружи — следы когтей и волчьи тропы."),
            ],
        ),
        "church": _make(
            "church",
            "Церковь",
            "church",
            [
                "################",
                "#......,,......#",
                "#..==,,,,,,==..#",
                "#......,,......#",
                "#..==,,,,,,==..#",
                "#......,,......#",
                "#....======....#",
                "#..............#",
                "#......D.......#",
                "################",
            ],
            spawn=(7, 7),
            objects=[
                _obj(id="donavich", kind="npc", name="Донавич", x=7, y=6, blocks=True,
                     examine="Священник читает молитвы. Похоронит Коляна на рассвете и просит увезти Ирину далеко от замка."),
                _obj(id="altar", kind="prop", name="Алтарь Утреннего Владыки", x=7, y=1, blocks=True,
                     examine="Потрёпанный алтарь. Свет едва пробивается сквозь дыры в крыше."),
                _obj(id="symbol_sun", kind="item", name="Символ-солнце", x=8, y=1, item_id="morninglord_symbol",
                     examine="Деревянный святой символ в форме солнца."),
                _obj(id="hatch", kind="item", name="Люк в подвал", x=12, y=7, item_id="church_hatch_lock", blocks=True,
                     examine="Люк на цепи и замке. Ключ потерян. Из подвала — нечеловеческий крик (Дору)."),
                _obj(id="lamp", kind="item", name="Масляная лампа", x=3, y=3, item_id="oil_lamp",
                     examine="Лампа из спальни Донавича, ещё горит."),
                _obj(id="pew", kind="prop", name="Скамья", x=3, y=4, blocks=True,
                     examine="Старые церковные скамьи, пыль и плесень."),
            ],
        ),
        "cemetery": _make(
            "cemetery",
            "Кладбище",
            "cemetery",
            [
                "##############",
                "#~~~~~~~~~~~~#",
                "#~..=....=..~#",
                "#~~~~~~~~~~~~#",
                "#~....=.....~#",
                "#~~~~~~~~~~~~#",
                "#~..=....=..~#",
                "#~~~~~~D~~~~~#",
                "##############",
            ],
            spawn=(7, 6),
            objects=[
                _obj(id="grave_1", kind="item", name="Надгробие", x=4, y=2, item_id="grave_marker", blocks=True,
                     examine="Старый камень, полустёртое имя."),
                _obj(id="grave_2", kind="item", name="Надгробие", x=9, y=2, item_id="grave_marker", blocks=True,
                     examine="Кривой крест во мху."),
                _obj(id="grave_plot", kind="prop", name="Место для Коляна", x=7, y=4, blocks=True,
                     examine="Свободный участок. Сюда Донавич похоронит бургомистра на рассвете."),
                _obj(id="iron_gate", kind="prop", name="Железная ограда", x=1, y=1, blocks=True,
                     examine="Ограда с острыми пиками. Ночью отсюда уходит безмолвная процессия к замку."),
            ],
        ),
        "zombie_house_w": _zombie("zombie_house_w", "Заражённый дом (запад)", variant=0),
        "zombie_house_n": _zombie("zombie_house_n", "Заражённый дом (север)", variant=1),
        "zombie_house_e": _zombie("zombie_house_e", "Заражённый дом (восток)", variant=2),
    }
    from game.world.death_house import death_house_interiors

    data.update(death_house_interiors())
    return data


def _zombie(id: str, name: str, variant: int) -> InteriorMap:
    layouts = [
        [
            "##########",
            "#........#",
            "#.==.....#",
            "#........#",
            "#....==..#",
            "#...D....#",
            "##########",
        ],
        [
            "##########",
            "#..=..=..#",
            "#........#",
            "#.======.#",
            "#........#",
            "#....D...#",
            "##########",
        ],
        [
            "##########",
            "#........#",
            "#...==...#",
            "#........#",
            "#.==..==.#",
            "#..D.....#",
            "##########",
        ],
    ]
    spawns = [(4, 4), (5, 4), (2, 3)]
    zombie_pos = [(2, 2), (7, 2), (5, 3)]
    return _make(
        id,
        name,
        "zombie",
        layouts[variant],
        spawn=spawns[variant],
        objects=[
            _obj(
                id=f"strahd_zombie_{variant}",
                kind="hazard",
                name="Зомби Страда",
                x=zombie_pos[variant][0],
                y=zombie_pos[variant][1],
                blocks=True,
                examine="Труп шевелится. Вонь смерти. Он уже идёт на вас.",
            ),
            _obj(
                id=f"rot_{variant}",
                kind="prop",
                name="Гниль",
                x=1,
                y=1,
                examine="Дом заражён. Открытые ставни и двери зовут зомби Страда.",
            ),
        ],
        building_id=id,
    )


def get_interior(interior_id: str) -> InteriorMap:
    interiors = all_interiors()
    if interior_id not in interiors:
        raise KeyError(f"Unknown interior: {interior_id}")
    # Return a shallow copy-ish fresh bake state: use cached definition but allow per-visit bake
    base = interiors[interior_id]
    return InteriorMap(
        id=base.id,
        name=base.name,
        style=base.style,
        width=base.width,
        height=base.height,
        tiles=[list(row) for row in base.tiles],
        spawn=base.spawn,
        objects=list(base.objects),
        building_id=base.building_id,
    )


def has_interior(interior_id: str) -> bool:
    return interior_id in all_interiors()
