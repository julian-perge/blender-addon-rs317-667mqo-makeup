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
- The task issue holds a review decision whose `Reviewed head:` is the head of the pull request ([review a pull request](../review-pull-request/SKILL.md)).
- No choice waits for the user.

This repo runs no CI on a pull request, so the gate is these lines.

## Merge

```bash
gh pr merge <pr> --repo julian-perge/blender-addon-rs317-667mqo-makeup --merge --delete-branch
```

Then move the checkout to the base branch, pull it, and remove the worktree of the branch when it had one (`git worktree remove <path>`).

GitHub closes an issue after a closing keyword in the pull request body. It does not close a parent when its last sub-issue closes: close the source issue by hand when no sub-issue stays open.
