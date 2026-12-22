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

## Fixes made after the run

- Severe is now defined by four cases (contradiction, hidden, too small, false lead). An explanation the page does not give no longer lowers the grade.
- Scores in the examples and the anchors now agree.
- The agents say where to look for the scripts, and what to do when they are not found.

## Second page

One run by a fresh subagent (model Sonnet) on a live wind dashboard that is not among the calibration examples. It used the complete reviewer text at commit `dbb9728`, with the fixes above, the page at three sizes and the data behind it. There was no mockup. After this run, one line was added about "Other" as the largest part.

**Verdict of the agent: FAIL.** Scores: design 2, distinctness 3, craft 2, usability 2. It reported 13 findings: 4 severe, 8 moderate, 1 minor.

The four severe findings:

- The legend and the timeline cover the study area at every size.
- The study area takes 37% of the map's width and 46% of its height.
- In a bar chart of the share of strong wind, the line for the selected day has the colour of the bars and full height. It reads as a peak of 28% on a day with the value 0. The real maximum is 25.7%, on another day.
- The timeline counts 38 dates. The period has 30 days, 29 of them with data: radar days are counted twice.

Checked by hand: all four severe findings and five of the moderate ones, on the 1440x900 shot, against the data, or both. No false finding was seen among them. Not confirmed by hand: three moderate findings and the minor one, which are judgements that the shot supports. One machine finding about keyboard focus stays open, because a screenshot cannot settle it.

Covered and too small study areas were graded severe this time. On the first page the small area was moderate.

## Limits

- One run per page, so how often the agent agrees with itself is unknown.
- Both pages were poor. Whether the agent passes a good page is still untested.
