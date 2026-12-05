---
name: merge-pull-request
description: Check the merge gate of a pull request of this repo, merge it, and clean up the branch and its worktree.
---

# Merge a pull request

## The gate

Merge only when every line holds. When one fails, merge nothing and say which.

- The pull request is not a draft, has no merge conflict and is not behind its base branch.
- The checkout is at the head commit of the pull request.
- `prek run --all-files` passes in that checkout.
- The task issue holds a review decision that covers the change at the head: its `Reviewed head:` is the head of the pull request, or a head with the same diff of the pull request ([review a pull request](../review-pull-request/SKILL.md)).
- No choice waits for the user.

This repo runs no CI on a pull request, so the gate is these lines.

## Merge

```bash
gh pr merge <pr> --repo julian-perge/blender-addon-rs317-667mqo-makeup --merge
```

GitHub deletes the branch of the pull request at the merge. Then clean up: run `git fetch --prune origin`, pull the base branch in the checkout that holds it, remove the worktree of the branch when it had one (`git worktree remove <path>`), and delete the local branch (`git branch -d <branch>`).

The merge closes each issue that the pull request body names after a closing keyword. Check that the task issue is closed, and the source issue too when the task was its last open sub-issue.
