"""Short-horizon comparisons with fixed signals and matched baselines."""
from rally_study import arguments, rally, run

PROFILES = ("V7", "V7-Fast", "V7-Slow", "V7-Open", "V7-Direct", "V7-Cost", "V7-Lag",
            "V7-Open-Cost", "V7-Open-Lag", "V6-Slow", "V6", "V6-StandardBase",
            "V5-Shared", "Recovery-Three")


def pulse(profile="V7"):
    if profile not in PROFILES:
        raise ValueError("Unknown Pulse profile")
    if not profile.startswith("V7"):
        return rally(profile)
    bot = rally("V6-Slow")
    bot.update(Strategy="Pulse", Fee=.2 if profile.endswith("-Cost") else .1,
               DelayEntry=profile.endswith("-Lag"))
    bot["Parameters"].update(RallyHours={"V7-Fast":72, "V7-Slow":168}.get(profile,120),
                             DipRsi=50 if profile.startswith("V7-Open") else 45,
                             ConfirmVolume=int(profile!="V7-Direct"))
    return bot


if __name__ == "__main__":
    run(arguments(), PROFILES, pulse, 7)
