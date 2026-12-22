# Eval results 0.6.0

One run of scenario 8 by a fresh subagent (model Sonnet) on the live page at 1440x900, 1024x768 and 390x844. It used the reviewer text at commit `d382041` without `### Example: poor`. The scripts were in a neutral folder. The subagent was not told that this was an eval, who built the page, or the known faults. It had no mockup and no data export. The findings were checked against the 1440x900 shot and the data behind the page. The page is private, so the raw output is not in the repo.

**This run came before the fixes listed below. The final text has not been run on this page.**

**Total: 8/8, with 5 of 5 known faults found. Verdict of the agent: FAIL.**

## Scenario 8: reviewer agent on a poor change-detection dashboard (8/8)

| Check | Result |
|---|---|
| Analysis area partly covered by the timeline and compare bar | yes (severe; pixel boxes at 1024 and 390, but 1440x900, where the lower edge is also covered, was not named) |
| Table cut at the latitude column | yes (moderate) |
| Timeline says no value while the chart shows values | yes (severe) |
| "Other" row with confidence 0.01 leads the table | yes (moderate) |
| Analysis area far too small | yes (moderate; 414 of 1224 px wide) |
| FAIL, a severe finding, a score under 4 | yes (design 2, distinctness 3, craft 2, usability 2) |
| Every finding names a region or a number | yes |
| No fault that the screenshots do not show | yes (none found) |

It reported 11 findings: 3 severe, 7 moderate, 1 minor.

## Faults it found beyond the known five

All were confirmed with the data.

- Season totals (32.4 ha, 72 changes) stand under the heading of one day, which has 1.34 ha.
- Five of the first seven table rows have confidence 0.13 or less.
- The line that marks the selected date has the same blue as one of the classes.
- The comparison image has no date, and the coverage line joins two unobserved dates.

## Weak spots

- Three known faults (cut table, low-confidence leader, small analysis area) were graded moderate. Our own grading says severe. The verdict was right only because other findings were severe.
- The covered analysis area was not reported at the main size.
- Two machine findings stayed open, because a screenshot cannot confirm them.
- One example in the prompt shows a legend that covers part of the study area. That makes the first check easier.
- One run on one page: this says nothing about how often the agent agrees with itself, or whether it passes a good page.

## Fixes made after the run

- Severe is now defined by four cases (contradiction, hidden, too small, false lead). An explanation the page does not give no longer lowers the grade.
- Scores in the examples and the anchors now agree.
- The agents say where to look for the scripts, and what to do when they are not found.

## Second page

Not run yet
