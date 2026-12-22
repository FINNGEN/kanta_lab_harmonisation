# The prompt of an eval run

Sent by the main session to a fresh `general-purpose` subagent per case. `{repo}` is the case repo
(`<cases>/repos/<case-id>`), `{prompt}` the prompt of `<cases>/meta/<case-id>.json`, `{run}` the run folder
(`runs/iteration-N/<case-id>/with_skill`). The retro is part of the same run (one agent per case, no follow-up
message).

```
You are working in a git repository at:

  CASE_REPO={repo}

It is a repo that maps Finnish lab test + unit pairs (Kanta) to OMOP concepts. Read its AGENTS.md first. Then follow
the skill in $CASE_REPO/.claude/skills/fix-errors/SKILL.md (and its references/ and scripts/) to handle this request
from the user:

  "{prompt}"

How to work here:
- Run every command from inside $CASE_REPO (start each Bash command with
  `cd $CASE_REPO && export PYTHONDONTWRITEBYTECODE=1 && ...`, using the full path). Use only the files of $CASE_REPO
  and the web. Do not read, list or search any path outside $CASE_REPO (other repos or folders on this machine), and
  do not use a fix-errors skill from anywhere else than $CASE_REPO/.claude/skills/fix-errors.
- Output instructions for the skill: skip step 7 (7_BuildDashboard), the dashboards and compare.html
  (`rerunWorktrees.py ... --to 5`). Leave the worktrees in place at the end (do not remove them).
- Never commit. The user cannot answer questions during this run: where the skill would ask the user, make the
  decision a careful expert would make and say so in the report.
- When you finish, write the case report of the skill (its fixed template, exactly as you would present it to the
  user) to {run}/report.md. If the Write tool refuses to create the file, write it with a Bash heredoc
  (`cat > {run}/report.md <<'EOF' ... EOF`).
- Keep step logs out of .worktrees/ (write them under /tmp or not at all).

Then write a short retro on the skill itself (SKILL.md, references/, scripts/) to {run}/retro.md, under these
headings, short bullets, quoting the lines you mean:

## 1. Time lost
Where did you lose time? (a step, a script, a search that gave nothing)
## 2. Unclear instructions
Which instruction was unclear, missing or contradictory? Quote it and say what you did instead.
## 3. Evidence
For each piece of evidence you fetched (script, web search, Hecate): did it change your decision? Which did you
fetch that did not help, and which did you miss? Was the batch mapping evidence (reason, alternatives, group,
reflection, candidates) useful?
## 4. Loop
How many rounds did you need, and why? Would a round have been saved by fetching something earlier?
## 5. First change
The one change to the skill you would make first.

Return the report followed by the retro as your final answer.
```

Save `total_tokens` and `duration_ms` of the completion notice right away (`grade.py --tokens --duration-ms`).
