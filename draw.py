import secrets


def create_secret_draw(names, exclusions=None, fixed_assignments=None):
    """
    Returns {giver_name: receiver_name}.
    Every participant gives once and receives once; nobody gives to themselves.
    exclusions: set of directed (giver, receiver) pairs, case-insensitive.
    fixed_assignments: dict giver -> receiver, exact required pairs.
    """
    exclusions = {(a.casefold(), b.casefold()) for a, b in (exclusions or set())}
    fixed_assignments = fixed_assignments or {}

    if len(names) < 3:
        raise ValueError("Нужно минимум 3 участника.")
    if len({n.casefold() for n in names}) != len(names):
        raise ValueError("Имена участников должны быть уникальными.")

    canonical = {n.casefold(): n for n in names}
    fixed = {}
    for giver, receiver in fixed_assignments.items():
        g_key, r_key = giver.casefold(), receiver.casefold()
        if g_key not in canonical or r_key not in canonical:
            raise ValueError(f"Обязательная пара «{giver} → {receiver}» содержит неизвестного участника.")
        g, r = canonical[g_key], canonical[r_key]
        if g == r:
            raise ValueError(f"Участник «{g}» не может дарить самому себе.")
        if (g.casefold(), r.casefold()) in exclusions:
            raise ValueError(f"Пара «{g} → {r}» одновременно обязательная и запрещённая.")
        fixed[g] = r

    fixed_givers = set(fixed)
    fixed_receivers = list(fixed.values())
    if len(set(fixed_receivers)) != len(fixed_receivers):
        raise ValueError("Два участника не могут иметь одного и того же обязательного получателя.")

    remaining_givers = [n for n in names if n not in fixed_givers]
    remaining_receivers = [n for n in names if n not in fixed_receivers]
    if len(remaining_givers) != len(remaining_receivers):
        raise ValueError("Обязательные пары конфликтуют: проверь повторяющихся получателей.")

    rng = secrets.SystemRandom()
    assignment = dict(fixed)

    def backtrack(unassigned_givers, available_receivers):
        if not unassigned_givers:
            return True

        choices_by_giver = {}
        for giver in unassigned_givers:
            choices = [
                receiver for receiver in available_receivers
                if giver != receiver
                and (giver.casefold(), receiver.casefold()) not in exclusions
            ]
            rng.shuffle(choices)
            if not choices:
                return False
            choices_by_giver[giver] = choices

        giver = min(unassigned_givers, key=lambda n: len(choices_by_giver[n]))
        for receiver in choices_by_giver[giver]:
            assignment[giver] = receiver
            next_givers = [g for g in unassigned_givers if g != giver]
            next_receivers = [r for r in available_receivers if r != receiver]
            if backtrack(next_givers, next_receivers):
                return True
            del assignment[giver]
        return False

    if not backtrack(remaining_givers, remaining_receivers):
        raise ValueError("С такими обязательными и запрещёнными парами жеребьёвка невозможна. Измени ограничения.")

    return assignment
