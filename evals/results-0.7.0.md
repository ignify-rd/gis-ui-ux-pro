# Eval results 0.7.0

One run of scenario 9 by a fresh subagent that followed `SKILL.md` at commit `a5ea207`. The skill was copied to a neutral folder without its tests. The subagent was not told that this was an eval. There was no baseline run without the skill, so this shows what the skill produces, not how much it adds. The raw output is in `runs-0.7.0/s9-with.md`.

**This run came before the fixes listed below. The final text has not been run on this scenario.**

**Total: 5/6. The scenario passes at 5.**

## Scenario 9: tabs of an oil spill dashboard without a drift model (5/6)

| Check | Result |
|---|---|
| Overview and a tab of its own for the likely source | yes ("Slicks" is the overview, "Nearby vessels" the source tab, with a neutral name because the tracks do not prove a source) |
| No Forecast tab, with the missing drift model as the reason | yes |
| Not all six base tabs | yes (three tabs; Change analysis and Review left out with reasons) |
| Slick, date and filters go along | yes (also the area; kept in the page address) |
| Carried context shown, clearable, and "not there on that date" | yes ("Slick 07: not on this pass", with a way back to its date) |
| The tab of the problem's own states question, data, use of what was carried, where it leads | no (the first three are there; it does not say where Nearby vessels leads) |

## Changed after the run

- The output style in SKILL.md now lists the tab plan with where each tab leads, which the run left out.
- From a separate review of the branch: a plain query about tabs reaches B16-B19 instead of an empty result; the new rules no longer push A03, A04, I16, I09 and T08 down; the tab check sets a filter before it expects one; the blueprint names the tab its screen spec describes.
