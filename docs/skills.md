# Development references

- [Cursor deslop](https://github.com/cursor/plugins/blob/main/cursor-team-kit/skills/deslop/SKILL.md) is installed in the project. The installer recorded the upstream revision in skills-lock.json.
- Matt Pocock’s two supplied links end in an ellipsis. The working interpretation was [grill-me](https://github.com/mattpocock/skills/blob/main/skills/productivity/grill-me/SKILL.md) for shaping scope and [improve-codebase-architecture](https://github.com/mattpocock/skills/blob/main/skills/engineering/improve-codebase-architecture/SKILL.md) for keeping retrieval and generation independently testable.
- [Jakub Krehel’s layout guidance](https://github.com/jakubkrehel/skills/blob/main/skills/better-layout/SKILL.md) informed the grouping of park selection, evidence and source links.
- [Emil Kowalski’s design engineering guidance](https://github.com/emilkowalski/skills/blob/main/skills/emil-design-eng/SKILL.md) informed immediate feedback, button states and restrained motion.

## Publication review

The public app and repository are both shareable. The hosted app uses the same question-and-answer interface as the local CLI. The hosting change reuses the pinned model downloader so the first visitor gets the same BGE model. The Mac launcher owns its loopback settings and the hosted app takes its network settings from its host.

The interface keeps the question, answer and expandable source in reading order. Keyboard focus has a visible outline, the ask button has immediate feedback, and reduced-motion preferences are respected. Source links use descriptive text. The final cleanup removed unused styling and a duplicate model-loading indicator.
