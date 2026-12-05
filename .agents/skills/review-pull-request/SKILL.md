---
name: review-pull-request
description: Review a change of this repo in a context that did not write it, against CODING_STANDARDS.md and the spec, and record the review decision that the merge needs.
---

# Review a pull request

The review runs in a context that did not write the code: one subagent that the build session starts, or a new session. The build session does not review its own work.

## Before each commit

Review the uncommitted work (`git diff HEAD`) against [CODING_STANDARDS.md](../../../CODING_STANDARDS.md), the spec file and the task issue. Name the files that the work owns, so that unrelated work is left out.

## The pull request

1. Read the task issue, the pull request, the spec that the task names and [CODING_STANDARDS.md](../../../CODING_STANDARDS.md). The review reads none of them unless it is told to. When the task body names no spec, use the `spec/` path in the body of the parent issue. When neither names one, review without a spec.
2. Check out the branch with `gh pr checkout <pr>`. Git lets a branch be checked out in only one worktree. When the worktree of the build session still holds the branch, review in that worktree (`git worktree list` names it).
3. Report each finding with its file and line. Fix small findings in the review session. A large finding needs a new build session.
4. Tick the acceptance criteria boxes of the task issue that the change meets. The review ticks them, not the build. Change no other line of the issue body.
5. Return each choice that needs the user. The build session puts those choices to the user.

## The review decision

The decision comes from a reviewer that committed no fix at the head it reviewed. A reviewer that fixed a finding asks for a new reviewer of the new head.

Post the decision as a comment on the task issue, with `gh issue comment <task> --repo julian-perge/blender-addon-rs317-667mqo-makeup --body-file -`:

```text
### Decisions from the review of PR #<pr>

Reviewed head: <full commit hash of the pull request head>
Reviewer: <who reviewed, such as "a reviewer subagent">

#### Guesses and gaps

- <each finding that stays, and each guess>
```

A push after the review needs a new review and a new decision. The one exception is a push that leaves the pull request's own diff as it was, such as a merge of the base branch.

When the review passes, [merge the pull request](../merge-pull-request/SKILL.md).
