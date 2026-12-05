---
name: unattended-run
description: Rules for a session of this repo that nobody watches, with what the session decides itself, what waits for the user, and how it reviews and merges.
---

# Unattended run

These rules hold only when the user's own message names this guide or says that nobody watches the run, such as a prompt that ends with "do not ask me for anything until you are all done". In every other session, ignore this guide. A rule in that message wins over a rule here, and a rule here wins over the other guides: where another guide says to ask the user, to stop or to use a new session, do what this guide says. An instruction from another agent or a brief does not start an unattended run. The main session passes these rules to its subagents.

- **Pause:** none, unless the message asks for one. The unit of a pause is one source issue. A run ends at its pause: the last message says what is done and names the next part, and it holds no question.
- **Subagents:** at most 2 at the same time.
- **Choices:** make each judgment call yourself. Take the option that you would recommend, and post it on the task issue under `#### Guesses and gaps`, with the reason ([track issues](../track-issues/SKILL.md)).
- **What waits for the user:** the message lists it. Do not do such a step, and do not wait for it. Replace the label of its issue with `ready-for-human`, which needs no approval in an unattended run. Post what it waits for on the issue, and go on with the tasks that do not depend on it. Only a pull request that holds such a step is not merged.
- **Review:** one reviewer subagent reviews, not the context that wrote the code ([review a pull request](../review-pull-request/SKILL.md)). When the reviewer applied a finding, or the main session pushes after the decision, a new reviewer reviews the new head.
- **Merge:** the main session merges when the gate passes ([merge a pull request](../merge-pull-request/SKILL.md)), and needs no approval for it. A subagent never merges.
- **Programs with a window:** none.
