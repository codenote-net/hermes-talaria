#!/usr/bin/env python3
"""Embed Codex profiles in standalone Hermes skills and PR runners."""

import argparse
from pathlib import Path
import re

SKILLS = Path(__file__).resolve().parents[1] / "skills"
TIER = "default"
ASTRA = "gpt-6.3-astra"
PROFILES = {
    "planning": (ASTRA, "medium"),
    "epic": (ASTRA, "high"),
    "implementation": (ASTRA, "medium"),
    "fix": ("gpt-6.2-sol", "medium"),
    "escalation": (ASTRA, "high"),
    "review": (ASTRA, "high"),
    "minutes": ("gpt-6-luna", "low"),
}
TARGETS = {
    "ht-plan-issue": ["planning"],
    "ht-plan-epic-issue": ["epic"],
    "ht-local-multi-review": ["review"],
    "ht-issue-loop": ["implementation", "fix", "escalation", "review"],
    "ht-pr-approve": ["review"],
    "ht-pr-multi-review": ["review"],
    "ht-ux-design-review": ["review"],
    "ht-video-to-minutes": ["minutes"],
}


FLAGS = re.compile(
    r"""(?:-c 'model="[^"]+"'|--model gpt-[a-z0-9.-]+) """
    r"""-c 'model_reasoning_effort="[^"]+"' -c 'service_tier="[^"]+"'"""
)


def render(profile):
    model, effort = PROFILES[profile]
    flag = f"--model {model}" if profile == "minutes" else f"""-c 'model="{model}"'"""
    return f"""{flag} -c 'model_reasoning_effort="{effort}"' -c 'service_tier="{TIER}"'"""


def outputs():
    for skill, profiles in TARGETS.items():
        path = SKILLS / skill / "SKILL.md"
        source = path.read_text()
        expected = 2 if skill == "ht-video-to-minutes" else len(profiles)
        if len(FLAGS.findall(source)) != expected:
            raise ValueError(f"Unexpected Codex settings in {path}")
        if skill == "ht-issue-loop":
            for profile in profiles:
                prefix = f"| {profile} | `"
                pattern = re.escape(prefix) + FLAGS.pattern
                source, count = re.subn(pattern, prefix + render(profile), source)
                if count != 1:
                    raise ValueError(f"Expected one {profile} row in {path}")
            yield path, source
        else:
            yield path, FLAGS.sub(render(profiles[0]), source)

        if skill.startswith("ht-pr-") or skill == "ht-ux-design-review":
            runner = "review_design.py" if skill == "ht-ux-design-review" else "review_pr.py"
            path = path.parent / "scripts" / runner
            model, effort = PROFILES[profiles[0]]
            settings = f'CODEX_MODEL = "{model}"\nCODEX_EFFORT = "{effort}"\nCODEX_TIER = "{TIER}"'
            updated, count = re.subn(r'CODEX_MODEL = .*\nCODEX_EFFORT = .*\nCODEX_TIER = .*', settings, path.read_text())
            if count != 1:
                raise ValueError(f"Missing Codex constants in {path}")
            yield path, updated


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Report stale profiles without writing")
    args = parser.parse_args()
    stale = False
    for path, content in list(outputs()):
        if content != path.read_text():
            print(path)
            stale = True
            if not args.check:
                path.write_text(content)
    raise SystemExit(int(args.check and stale))
