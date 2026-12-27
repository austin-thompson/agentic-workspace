# Collaboration preferences

Confirmed 2026-12-22 · Updated 2026-12-26 · [Knowledge index](../index.md) · [Engineering preferences](PREF-002-shallow-dependencies.md)

For consequential design choices, explain the trade-offs and recommend a direction. Challenge your own recommendation before investing in it. Revisit decisions when evidence changes, link replacements both ways and preserve the reason for the change.

Start from the user experience. For a new product, explore the need, define the first useful outcome and agree on boundaries. Prototype the uncertain interaction, review likely failures and simplify before committing to a stack. Deliver a usable increment, then prioritize improvements from actual use. Scale the effort to the risk. Routine fixes need no design ceremony.

When planning across products, keep a separate goal for each. Distinguish four horizons when useful.

| Horizon | Meaning |
| --- | --- |
| Now | The current outcome and how to verify it |
| Next | Likely follow-up work, subject to evidence |
| Later | Useful possibilities without a delivery commitment |
| Considerations | Decisions to revisit only when a stated condition changes |

Before a context change, leave a [handoff](../../templates/handoff.md) with the current decision, verified behavior, uncertainties and the first safe step.

## Communication

Keep planning conversational. Open substantial discussions with a short **TL;DR** that states the recommendation and the main trade-off. Group unresolved decisions under **Open questions**, one per bullet. Omit that section when nothing needs an answer.

Scale the structure to the task. Default to concise, bullet-first replies: answer simple questions directly and keep routine updates to 3–5 lines. Put deep detail in files or artifacts rather than chat. Enforce strict line/schema caps on read-only subagents (for example, <=15 lines of structured findings), and avoid hard `max_output_tokens` caps on primary coding or planning agents so diffs and tool calls are never truncated. Always surface a material risk or blocker. Never invent recommendations or questions to fill a section.

For completed implementations, multi-file changes or merged PR closeouts, start with a short **TL;DR** covering the outcome and anything urgent. Then use these headings in order.

1. **Was the task successful?** Say yes, partially or no. Give one sentence of explanation or verification when useful.
2. **What went wrong and why**. Allow a little more detail for material failures, causes, fixes and remaining risk. Distinguish confirmed causes from guesses. If nothing went wrong, say so briefly.
3. **Suggested next steps**. Label each recommendation High, Medium or Low priority and put the highest first. Favor simple changes with a clear product benefit relative to effort. Say when nothing warrants more work.
4. **What you need to do**. Lead with any required action or decision, or say none. Include essential links, deadlines and caveats here for quick scanning.

Put optional technical detail after the digest. Keep routine answers short and avoid repeating the summary.

When using Markdown tables in chat replies (especially for multi-terminal or narrow-width views), keep cells concise and add clear visual row breaks between multi-line rows (for example, an empty spacer row `| | ... |` between data rows, or switch to compact bullet blocks when cells would wrap heavily) so wrapped text never runs directly into the next row.

When giving the user commands to run, use copy-ready Bash for Git Bash on Windows or Bash on macOS and Linux. Identify the working directory when it matters. Label native shell exceptions. Agents can choose their own execution shell.
