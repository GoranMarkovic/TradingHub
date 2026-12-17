"""Fixed upside participation rules compared with both V5 baselines."""
from rebound_study import arguments, rebound, run

STRONG_PAIR = ("V6-StrongPair", "V6-StrongPair-Cost", "V6-StrongPair-Lag")
CONTROLS = ("V6-Strong", "V6-Strong-Cost", "V6-Strong-Lag", "V6-Slow-Cost", "V6-Slow-Lag", *STRONG_PAIR)
PROFILES = ("V6", "V6-Fast", "V6-Slow", "V6-Reduced", "V6-Cost", "V6-Lag", *CONTROLS,
            "V6-StandardBase", "V5-Shared", "V5", "Recovery-Three")


def rally(profile="V6"):
    if profile not in PROFILES:
        raise ValueError("Unknown rally profile")
    if not profile.startswith("V6"):
        return rebound(profile)
    b = rebound("V5" if profile=="V6-StandardBase" else "V5-Shared")
    b.update(Strategy="Rally", Fee=.2 if profile.endswith("-Cost") else .1, DelayEntry=profile.endswith("-Lag"))
    pair_signal = profile.startswith("V6-Slow") or profile in STRONG_PAIR
    b["Parameters"].update(RallyMode=1 if profile=="V6-Fast" else 3 if pair_signal else 2,
                           RallyMin=6 if profile.startswith("V6-Strong") else 3,
                           RallyHours=48 if profile=="V6-Fast" else 168,
                           RallyTarget=8 if profile=="V6-Fast" else 12,
                           RallyRisk=.2 if profile=="V6-Reduced" else .5)
    return b


if __name__ == "__main__":
    run(arguments(), PROFILES, rally, 6)
