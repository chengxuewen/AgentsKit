# Preset Provenance and Notices

The preset files under `packs/` are original or adapted content authored for AgentsKit, informed by the sources below. They are curated abstractions rather than wholesale copies; always verify current upstream versions and licenses before importing additional material.

## Community Projects and References

- **[Superpowers](https://github.com/obra/superpowers)** by Jesse Vincent / Prime Radiant (MIT License). Inspired the workflow skill set and process discipline (`using-skills`, `brainstorming`, `writing-plans`, `executing-plans`, `subagent-driven-development`, `dispatching-parallel-agents`, `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `requesting-code-review`, `receiving-code-review`, `using-git-worktrees`, `finishing-a-development-branch`, `writing-skills`). AgentsKit versions are condensed/adapted for the `.agents/` pack format and project constraints.
- **[Anthropic Agent Skills](https://github.com/anthropics/skills)** and the Agent Skills specification/best practices. Informed skill structure, trigger-rich descriptions, progressive disclosure and `frontend-design`/`skill-creator` concepts. Upstream per-folder licenses apply; no upstream files are bundled.
- **[agency-agents](https://github.com/msitarzewski/agency-agents)** (MIT License). Informed role/persona organization and broad specialist coverage.
- **[wshobson/agents](https://github.com/wshobson/agents)** and **[VoltAgent/awesome-claude-code-subagents](https://github.com/VoltAgent/awesome-claude-code-subagents)** (MIT License). Informed plugin/category grouping, role boundaries and orchestration patterns.
- **[addyosmani/agent-skills](https://github.com/addyosmani/agent-skills)** (MIT License). Inspired spec-driven development, doubt/constraint-driven workflows, accessibility/observability/deprecation/shipping skills, output contracts and anti-rationalization/verification structure.
- **[mattpocock/skills](https://github.com/mattpocock/skills)** (MIT License). Inspired domain modeling, grilling/interviewing, deep module design, research/prototype/handoff/retro workflows and composable small skills.
- **[EveryInc/compound-engineering-plugin](https://github.com/EveryInc/compound-engineering-plugin)** (MIT License). Inspired the brainstorm -> plan -> work -> compound knowledge-capture loop and doc/handoff/retro practices.
- **[Trail of Bits Skills](https://github.com/trailofbits/skills)** (CC BY-SA 4.0). Referenced as a model for future optional security-audit packs; no Trail of Bits content is bundled in the default core. Respect the upstream share-alike and attribution terms if adopting optional material.
- Local workspace `.agents/` governance trees (MediaServo, PolyOrch, VisiaEngine, AUDESYS, weftik, ms_rtc, MSRCS-HUB and others) provided the rule layering, language packs, common engineering skills and agent/team patterns generalized here.
- WorkBuddy / CodeBuddy expert teams (`ui-design-fullstack-team`, `mn-team-lunwen`, `fbsir-eight-seat-board`) informed the declarative team model (lead/members/handoff/exit criteria).

## License Note

AgentsKit itself is released under the MIT License (Copyright (c) 2026 chengxuewen; see root `LICENSE`). The third-party projects listed above remain under their respective licenses; their notices are retained for provenance and attribution.

Superpowers is distributed under the MIT License (Copyright (c) Jesse Vincent), and addyosmani/agent-skills, mattpocock/skills, EveryInc/compound-engineering-plugin, agency-agents and wshobson/agents are MIT-licensed. Their concepts and process structures were adapted; if you redistribute substantial portions of upstream text, retain the upstream copyright and permission notices. Anthropic skills are licensed per folder (many Apache-2.0); Trail of Bits skills use CC BY-SA 4.0. Consult each upstream repository for exact terms before adding optional packs.
