# Running discovery with four roles

**Using Review, Dot and two developer chats?** Follow the [five-minute relay guide](REVIEW_DOT.md) instead of scheduling the coordinator below. Review combines research and decision-making. Dot handles delivery. Keep one schedule per queue.

**Recommended setup** — Keep one persistent coordinator chat and delegate three worker roles. You can ask Codex to use [subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents), or open four named chats yourself. In either setup the owner works through the coordinator. Only the coordinator advances the queue.

| Role and reusable prompt | Stages | Deliverable |
| --- | --- | --- |
| [Coordinator](../templates/roles/coordinator.md) | All | One active assignment, checked submission, work log and stop decision |
| [Researcher](../templates/roles/researcher.md) | `propose` | One distinct hypothesis and a test that could disprove it |
| [Checker](../templates/roles/checker.md) | `expect`, `check`, `review` | Expectations recorded first, then separate verdicts on mechanics and development results |
| [Implementer](../templates/roles/implementer.md) | `implement`, `evaluate` | Synthetic results first, then development evidence and score |

The CLI manages tasks and decisions. It does not open chats, send messages or create a schedule. If your environment cannot delegate, relay the current assignment and its result manually. A [local worker program](LOOP.md) can also drive the queue without chats.

## 1. Prepare a private workspace

Open the root of your own private copy in the desktop app. Keep the local `study/` folder backed up. Git ignores it by default, so a new checkout or worktree usually cannot see the ongoing study. Keep reserved validation data outside the workers' accessible environment.

Follow the [quickstart](../START_HERE.md) to initialize a study once. Use the [loop guide](LOOP.md) to complete a private copy of the [blank search plan](../templates/discovery/plan.json). Define the objective, permitted inputs, comparison rule, time limit and search budget. You can begin discovery before freezing a complete strategy design.

## 2. Rehearse one candidate

Use a disposable copy, manufactured inputs throughout and a one-candidate budget. From that project root, start the approved plan and inspect the queue.

```sh
python -m lab loop start study/work/plan.json
python -m lab loop status
```

Paste the [coordinator prompt](../templates/roles/coordinator.md) into the main chat. For each stage, the coordinator claims the task once and sends its owner the role prompt, task ID, permitted inputs, deadline and a fresh output directory. Use the [task form](../templates/workflow/task.md) if you need a written handoff. In separate chats, paste the assignment alongside the role prompt.

The worker returns evidence to the coordinator. The coordinator checks it, prepares the [required JSON](LOOP.md) in a unique file, submits it under the original task ID and checks status before the next assignment. Neither a worker nor a second scheduler should claim the same task.

For a manual relay, issue `python -m lab loop claim` once. When the worker returns, replace `TASK_ID` and the submission path below with those for the active task.

```sh
python -m lab loop submit TASK_ID study/work/result.json
python -m lab loop status
```

**Independence has limits.** Separate chats can share files, code or conversation context. Before implementation, save the checker's expectations and their checksum. Withhold those answers from the implementer. Disclose shared inputs and report dependent comparisons as `CROSS_CHECK`. For a genuinely blind check, use access controls or separately prepared input bundles. A workflow status alone cannot prove independence.

Before scheduling, pause after a claim and resume from a fresh conversation. Confirm the coordinator can identify the pending task without issuing another claim. Test a failed check and a valid result below the threshold. A broken calculation may need correction. A correctly measured weak candidate should yield to a new proposal if budget remains.

## 3. Choose one way to continue

- **Manual.** Ask the coordinator to advance one eligible stage at a time.
- **Scheduled chat.** After the disposable rehearsal, use a fresh study for the actual plan. Configure an [in-chat scheduled task](https://learn.chatgpt.com/docs/automations#schedule-a-task-inside-a-chat) for the coordinator only. A 15-minute interval is a starting suggestion. Keep the computer on and the desktop app running for local work. Use the same project directory each time.
- **Local program.** If you have a trusted offline worker, follow [the runner instructions](LOOP.md). Do not run it alongside a chat coordinator for the same queue.

### Prompt for a scheduled coordinator

> Resume this private study. Read AGENTS.md and docs/LOOP.md. Check both STOP markers, the latest work log, the plan's limits and python -m lab loop status. Exit if another coordinator is active. If a task is pending, retrieve it with python -m lab loop task and reconcile it with the original worker. Never claim or dispatch it again while it may still be running. If ownership is uncertain, report the blocker and yield.
>
> Advance at most one eligible stage using the corresponding role prompt in templates/roles/. Validate the evidence and submit only for the matching task ID. Preserve all attempts and record the next action. Use only approved synthetic and development data. Do not access reserved data, accounts or external trading systems.
>
> Report new decisions or blockers. Stop if work is paused, blocked, expired, exhausted or a finalist is ready. Never start another plan automatically. On a terminal outcome, pause this schedule if supported or tell the owner to pause it.

## 4. Close or recover

An overdue worker might still be running. Confirm it has stopped, preserve partial output and follow [task recovery](LOOP.md) before reassignment. A STOP marker cannot cancel a separate chat or independently launched process already in flight.

At `FINALIST`, preserve the selected proposal and all prior trials. Complete and freeze the design before a separate [independent validation](METHODS.md#6-protect-independent-validation). At `EXHAUSTED`, record that no candidate qualified within budget. A search can end without a baseline. Check that the external schedule has stopped too.
