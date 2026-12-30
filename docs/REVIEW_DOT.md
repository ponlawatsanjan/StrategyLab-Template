# Run a five-minute research relay

Use **four conversations** when you want one person or chat to own research decisions and a separate Dot to keep work moving. One coordinator can manage the same workflow without Dot using the [standard chat setup](CHAT_SETUP.md).

| Conversation | Owns | Must leave to the other roles |
| --- | --- | --- |
| Review | Search plan, proposals, releases, acceptance, all `lab loop` commands and the work log | Developer outputs and Dot's delivery log |
| Dot | Check every five minutes, deliver approved orders once, track acknowledgments and return results | Hypotheses, scoring, acceptance and changes to the queue |
| Developer 1 | Synthetic implementation and development evaluation | Independent checks and final selections |
| Developer 2 | Expected outcomes, independent reconstruction and statistical checks | Changing the candidate or reading the first implementation before committing expectations |

Five minutes is the **check interval**. A calculation can span many checks. A busy developer keeps working. An idle developer receives work only when Review has released an eligible order.

## 1. Connect a private project

1. Make a private copy of the template. Run `python -m lab init my_study` once. Use the same local project folder throughout. The ignored `study/` directory will be absent from a fresh checkout or worktree.
2. Create three clearly named Codex chats in that project for Review, Developer 1 and Developer 2. Use your Dot conversation as the fourth. Give Dot the exact private chat references and project location. Keep those references out of Git. Explicitly authorize the three destinations and the scope of messages it may send.
3. Follow [Dot's computer connection guide](https://learn.chatgpt.com/docs/dots/computers-and-apps). Keep the computer online and the desktop app open. Verify that Dot can reach these **existing** chats and see the private release folder. If your environment lacks that access, relay orders manually. Do not guess the recipient or silently create a replacement chat.
4. Agree on the [robustness rules](ROBUSTNESS.md) and prepare the [search plan](LOOP.md). Use a deadline and a retry budget. Allow time for delivery, computation, review and the next check. Keep final evaluation data inaccessible to both developers during discovery.
5. In a disposable study, have Review release a synthetic task. Ask Dot to deliver it once. Check that a second poll leaves the original assignment running, a completed task reaches Review, and a STOP marker prevents new work. Only then enable recurring checks in the real project.

**What keeps the loop moving?** Review starts the queue once, completes the proposal and releases the first expectation task. Dot's recurring check wakes the assigned developer. When the developer finishes, Dot returns the result to Review and asks it to process the next step. The developer chats need no timers. If Review cannot be reached, Dot records the pending return and alerts the owner. Checking an empty inbox alone will never create the first order.

Review uses these commands after preparing the plan. Run the first command once per study. Use the remaining commands as the corresponding state is reached.

```sh
python -m lab loop start study/work/plan.json
python -m lab loop status
python -m lab loop claim
python -m lab loop task
python -m lab loop submit TASK_ID study/work/result.json
```

Claim only at `READY`. At `CLAIMED`, use `task` to retrieve the existing packet. Replace `TASK_ID` and the example path with the exact ID and checked result for that assignment. Never run the automatic program on a queue controlled by Review.

## 2. Give each conversation its instructions

Replace bracketed terms **privately**. These prompts describe responsibilities. Saving them to a repository does not start a schedule or grant access.

### Review

> You own the research decisions for [study]. Follow AGENTS.md, docs/LOOP.md and docs/ROBUSTNESS.md. Verify the objective, allowed development inputs, controls, budget and stopping rules. Start the approved plan once. You alone claim and submit CLI tasks. For each READY stage, claim once. At propose, derive a distinct falsifiable idea using the researcher prompt and register it. For delegated stages, release the current task to the correct developer using the release form. Send only role-appropriate inputs. If a claim already exists, recover its packet with python -m lab loop task. Never claim it again.
>
> When Dot returns a result, verify task ID, input versions, evidence, calculations and independence. Submit only the exact result fields allowed for the current stage. Reject stale output. Log the outcome, update the trial record and immediately release the next eligible order. Keep a failed calculation separate from a valid weak result. Stop at a terminal state, STOP, a missing permission or an unresolved blocker. Never access the reserved final period, trade or publish private results.

### Developer 1

> Work only on a current Review release addressed to Developer 1 in [study]. Acknowledge the order ID once and use its assigned output directory. Follow the [implementer prompt](../templates/roles/implementer.md). For implement, test on synthetic inputs only. For evaluate, run the fixed candidate on the permitted development inputs and calculate the preregistered scorecard. Save code and input versions, commands, raw metrics, costs, failures and evidence paths. Return the order ID, status and result to Dot. Do not issue queue commands, inspect hidden expectations or alter the selection rule.

### Developer 2

> Work only on a current Review release addressed to Developer 2 in [study]. Acknowledge its ID and follow the [checker prompt](../templates/roles/checker.md). At expect, save your own expected events, negative controls, tolerances and digest before implementation. At check, compare synthetic events and reconcile differences. At review, independently recompute the required statistics and score, disclose shared inputs and return PASS, RETRY or BLOCK with reasons. A correctly measured weak candidate can pass calculation review. Do not tune it or claim new work.

### Dot

> I authorize you to relay research messages only among [exact Review chat], [exact Developer 1 chat] and [exact Developer 2 chat] for [private project]. Check every five minutes from [start and time zone] until [end and time zone]. Confirm the schedule, next check and accessible recipients. If the cadence or required access is unavailable, report that before dispatching.
>
> At each check, inspect STOP at the project root and under study/, Review's pause instructions, the deadline and the latest release and delivery records. Inspect each developer independently. Leave active work uninterrupted. For an idle developer, send only an unexpired RELEASED order explicitly addressed to that chat. Confirm it has no earlier delivery or active task. Record the order ID and delivery intent before sending, send the exact approved instructions once, then record the receipt. If the send or acknowledgment is uncertain, reconcile the original chat and report the uncertainty. Do not resend automatically.
>
> Return each new completion or blocker once to the original Review chat with its order ID, times, output paths and limitations. Ask Review to process the result and release the next eligible work. Never wait for the other developer unless the order requires it. Do not invent orders, submit CLI results, change the plan, read reserved validation inputs, trade or publish. If nothing changed, stay quiet. On STOP or pause, suspend new dispatches and report outstanding work. On a terminal result or deadline, stop dispatching, report the final state and pause the schedule if supported. Otherwise ask the owner to pause it.

[Dot supports scheduled check-ins](https://learn.chatgpt.com/docs/dots/getting-started). Verify the accepted cadence and the first two actual checks. If five-minute scheduling is unavailable in Dot, an [in-chat scheduled task](https://learn.chatgpt.com/docs/automations#schedule-a-task-inside-a-chat) can remind the authorized coordinator to check the same records where supported. Keep only **one** delivery owner. A reminder alone cannot grant cross-chat access.

## 3. Keep the order and delivery records separate

The directories below are private conventions for the chats. Create them as needed. The CLI does not read these files or send messages.

- **Review** creates one [release](../templates/workflow/release.md) per order under `study/tasks/releases/`. Only a current, explicitly released order can be dispatched. Include a stable ID, intended recipient, plan digest, dependency, permitted materials, deadline, output path and return criteria. Use a new ID for corrections.
- **Dot** keeps one [delivery record](../templates/workflow/delivery.md) per order under `study/work/relay/`. Track pending intent, sent, acknowledged, returned or uncertain. Consult it before every send. Do not revisit old instructions in an append-only log as new orders.
- **Developers** write only to their assigned folders. Keep private evidence there. Send a summary with the order ID, output paths and checksums. A new chat or shared folder cannot guarantee blind review. Withhold materials through actual access controls when needed.
- **Review** preserves the returned evidence and submits the stage result. Put task IDs and delivery details in the relay records. The [result JSON](LOOP.md#3-follow-the-stage-protocol) has a strict set of fields.

## 4. Keep one official claim while using both developers

| CLI stage | Official result supplied by | Next step |
| --- | --- | --- |
| `propose` | Review using the [researcher prompt](../templates/roles/researcher.md) | Freeze the mechanism and proposed parameters for this attempt. |
| `expect` | Developer 2 | Save independent expected results first. |
| `implement` | Developer 1 | Produce synthetic results. Developer 2 can audit input quality in a separate folder. |
| `check` | Developer 2 | Compare expected and actual behavior before development evaluation. |
| `evaluate` | Developer 1 | Compute the registered score and evidence. Developer 2 can prepare an independent calculation from permitted inputs. |
| `review` | Developer 2 | Recompute, report disagreements and return a verdict. Review submits it and reads the queue decision. |

The CLI allows **one active claim**. Parallel support work needs a separate written order with its own ID and output folder. Link it to the parent task, name its dependency and mark it as support only. It never gets a second CLI claim. For two wholly independent research searches, use separate private studies with separate budgets. Track related trials together for selection-bias analysis.

### Example timeline

| Local time | What happens |
| --- | --- |
| 09:00 | Review has already accepted the expectations. Dot delivers the implementation order to Developer 1 and a separate data audit to Developer 2. |
| 09:05 | Both are busy. Dot sends nothing. |
| 09:10 | Developer 2 returns the audit. Dot forwards it to Review. Developer 1 continues. |
| 09:15 | Developer 1 finishes. Review verifies the result, submits it and claims the check stage. |
| 09:20 | Dot dispatches the new check to Developer 2 once. If Review is still deciding, Dot waits. |

Repeat while the research plan permits it. A valid candidate missing the target moves to another proposal. `FINALIST`, `EXHAUSTED`, `BLOCKED` and `EXPIRED` close this search. Pause on `STOPPED`. Never reset budgets to keep the process alive. Use [explicit recovery](LOOP.md#4-stop-resume-or-hand-off) only after confirming an overdue worker has stopped.
