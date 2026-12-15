"""Player-facing help text for combat actions (UI-only)."""

from __future__ import annotations

from combat_engine.models import Action, ActionType, DamageType


_DAMAGE_RU = {
    DamageType.SLASHING: "рубящий",
    DamageType.PIERCING: "колющий",
    DamageType.BLUDGEONING: "дробящий",
    DamageType.FIRE: "огонь",
    DamageType.COLD: "холод",
    DamageType.THUNDER: "гром",
    DamageType.POISON: "яд",
    DamageType.NECROTIC: "некротика",
    DamageType.FORCE: "сила",
    DamageType.PSYCHIC: "психический",
    DamageType.NONE: "",
}


def format_action_help(action: Action) -> tuple[str, str, str]:
    """
    Return (title, meta_line, description) for HUD / briefing.

    meta_line is a short mechanical summary; description is the flavor/how-to.
    """
    bits: list[str] = []
    if action.action_type is ActionType.BONUS_ACTION:
        bits.append("бонусное действие")
    else:
        bits.append("действие")

    is_heal = (
        (not action.is_attack)
        and action.damage_type is DamageType.NONE
        and not action.is_aoe
        and not action.has_tag("dash")
        and not action.has_tag("disengage")
        and not action.has_tag("dodge")
    ) or action.has_tag("second_wind") or action.has_tag("heal")

    if action.has_tag("dash"):
        bits.append("+движение")
    elif action.has_tag("disengage"):
        bits.append("без атак по возможности")
    elif action.has_tag("dodge"):
        bits.append("помеха атакам по вам")
    elif is_heal:
        bits.append(f"лечение {action.damage_formula}")
        if action.range_cells <= 0:
            bits.append("на себя")
        else:
            bits.append(f"до {action.range_cells} кл")
    elif action.is_aoe:
        bits.append(f"зона r{action.aoe_radius}")
        bits.append(f"урон {action.damage_formula}")
        if action.save_ability is not None:
            bits.append(f"спас. {action.save_ability.value.upper()}")
    elif action.is_attack:
        kind = "дальняя" if action.range_cells > 1 else "ближняя"
        bits.append(f"{kind} атака {action.range_cells} кл")
        bits.append(f"урон {action.damage_formula}")
        dtype = _DAMAGE_RU.get(action.damage_type, "")
        if dtype:
            bits.append(dtype)
        if action.apply_condition is not None:
            bits.append(f"+{action.apply_condition.value}")
    else:
        if action.damage_formula and action.damage_formula != "0":
            bits.append(action.damage_formula)

    desc = (action.description or "").strip()
    if not desc:
        if action.has_tag("dash"):
            desc = "Потратьте действие, чтобы пройти дальше в этот ход."
        elif action.has_tag("disengage"):
            desc = "Отойдите от врага: он не получит атаку по возможности."
        elif action.has_tag("dodge"):
            desc = "До вашего следующего хода враги бьют по вам хуже (помеха)."
        elif action.is_attack:
            desc = "Выберите врага в пределах дистанции и атакуйте (ЛКМ)."
        elif is_heal:
            desc = "Восстановите хиты (себе или союзнику по правилам умения)."

    how = ""
    if action.is_attack and not action.is_aoe:
        how = " ЛКМ по врагу."
    elif action.is_aoe:
        how = " ЛКМ по клетке зоны."
    elif is_heal and action.range_cells == 0:
        how = " ЛКМ по себе или кнопка умения."
    elif action.has_tag("dash") or action.has_tag("disengage") or action.has_tag("dodge"):
        how = " Кнопка / Q·E·X или ЛКМ по пустой клетке при выбранном умении."

    if how and how.strip() not in desc:
        desc = (desc + how).strip()

    return action.name, " · ".join(bits), desc
