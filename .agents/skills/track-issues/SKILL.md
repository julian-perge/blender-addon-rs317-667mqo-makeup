---
name: track-issues
description: Create, label, split and claim the GitHub issues that hold the tasks of this repo, with the gh CLI.
---

# Track issues

Tasks are GitHub issues of `julian-perge/blender-addon-rs317-667mqo-makeup`. Pass `--repo julian-perge/blender-addon-rs317-667mqo-makeup` on every write: in a fork with an `upstream` remote, a bare `gh` can target the parent repo. Write a multi-line body with `--body-file -`.

## Labels

| Label | Meaning |
| --- | --- |
| `needs-triage` | Nobody has judged the issue yet. |
| `needs-info` | The issue waits for an answer from its reporter. |
| `ready-for-agent` | One task with acceptance criteria. An agent can build it unattended. |
| `ready-for-human` | The work needs the user's hands or judgment. |
| `wontfix` | The issue will not be done. |

An open issue carries exactly one of these. Change a label only when the user approves it.

## A task

One task is one issue, one branch and one pull request. An issue that is one task with acceptance criteria needs no plan.

The body of a task has these parts: `Parent`, `Spec` (the path of the spec file), `What to build`, `Acceptance criteria` (tick boxes) and `Verification` (the exact command). A task body names no blocker, because a list in the body goes stale.

## Split an issue into tasks

- Publish each task as a sub-issue of the source issue: `gh issue create --repo julian-perge/blender-addon-rs317-667mqo-makeup --parent <parent> ...`, or `gh issue edit <parent> --repo julian-perge/blender-addon-rs317-667mqo-makeup --add-sub-issue <child>` afterwards.
- Give every item of a spec's list to one task. A review of each task alone misses an item that two tasks share.
- Record what blocks a task as a native dependency, which is the only record of blocking:

  ```bash
  gh api --method POST repos/<owner>/<repo>/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>
  ```

  `<blocker-db-id>` is the numeric database id of the blocker (`gh api repos/<owner>/<repo>/issues/<n> --jq .id`), not its number.
- Label each task `ready-for-agent`.

## Pick and claim a task

The next task of a source issue is its lowest open sub-issue that has the `ready-for-agent` label, no open blocker and no assignee.

```bash
gh issue list --repo julian-perge/blender-addon-rs317-667mqo-makeup --state open --json number,title,labels
gh issue view <n> --repo julian-perge/blender-addon-rs317-667mqo-makeup --json subIssues,blockedBy,assignees,labels
```

Claim it as the first write of the session: assign it to yourself and make the branch from the default branch.

```bash
gh issue edit <n> --repo julian-perge/blender-addon-rs317-667mqo-makeup --add-assignee @me
git fetch origin
git switch -c <type>/<n>-<slug> --no-track origin/main
```

## Decisions

Post every decision that the user makes in a session, and every guess and gap that you accepted, as one comment on the task issue. Post it on the source issue when later tasks need it. Mark a guess as a guess. A decision that stays in the chat, a commit message or a git-ignored file is lost to the next session.
