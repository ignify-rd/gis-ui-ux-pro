# Oil spill dashboard: tabs and selection

Use three tabs: **Slicks, Nearby vessels and History**. A selected slick stays selected on all three, and each tab answers a different question about it. There is no Forecast tab, because without a drift model nothing could ever fill it.

## The tabs

| Tab | Question | Shows |
|---|---|---|
| **Slicks** (opens first, on the latest pass) | Is there a possible spill on this pass, and how sure is it? | The image with slick outlines. List: area, length, confidence, review status |
| **Nearby vessels** | Which vessels were near this slick in the 24 hours before the image? | The slick, the tracks and a 24-hour slider. List: vessel, closest distance, hours before the image |
| **History** | Have slicks appeared here before? | Outlines from earlier passes, and a chart of slicks per pass |

All tabs share one frame: pass picker on top, map in the centre, list on the right. The bottom strip holds the slider on Nearby vessels and the chart on History.

## Changing tab with a slick selected

The slick, its pass, the area and the confidence filter all move with you. A chip under the tab bar shows the selection on every tab: **Slick 07 · 12 Mar 2026, 05:42 UTC ✕**. Active filters get their own chips.

| You open | What happens to Slick 07 |
|---|---|
| **Slicks** | It is highlighted on the image and in the list, with its details open |
| **Nearby vessels** | The map frames it with the tracks that came within the search distance, and the list shows only those vessels |
| **History** | Its outline stays as the reference, earlier slicks near that place are highlighted, and its pass is marked on the chart |

The less obvious cases:

- **Going back:** each tab remembers its own map position and list order. The selection is part of the page address, so the browser's Back button and shared links restore it.
- **No slick selected:** Nearby vessels lists the slicks on this pass and asks you to pick one. It never picks for you.
- **Changing the pass:** a slick belongs to one pass. The chip changes to "Slick 07: not on this pass", with a button back to 12 Mar. If the new image missed that place, it says "place not imaged". The dashboard never switches to the nearest slick, because that would claim they are the same oil.
- **Picking an earlier slick in History:** its details open first. An "Open this pass" button then moves all three tabs to that slick and pass.
- **A filter that excludes the slick:** the slick stays drawn, and its chip adds "outside filter".
- **A new pass arrives:** a "New pass, 17:20 UTC" button appears. Your view does not move until you press it.
- **A selected vessel:** it is still open when you return to Nearby vessels. Clearing the slick clears the vessel too.

## Showing vessels without a drift model

This tab is the easiest to misread, because the slick's position is known only at the moment of the image.

- **The slick does not move with the slider.** Only the vessels do. The slick is labelled "as seen 05:42 UTC".
- **Distance and time sit side by side.** Oil moves, so a vessel 1 km away 20 hours earlier is weaker evidence than one 1 km away 1 hour earlier. Do not merge the two into a "likely source" score.
- **The search limits are visible and adjustable**, for example "within 5 km, 24 h before image".
- **Gaps in a track stay gaps**, with no line joining them.
- **An empty list reads "No tracks within 5 km"**, with a button to widen the search. It should not say "no vessels", since some may not transmit.
- **The label is "nearby vessel"**, never "suspect" or "source".

## Slicks and History

- **Slicks:** each row and its detail panel carry Confirm and Dismiss, with undo. The headline counts what is left, for example "3 possible slicks, 2 not reviewed". Confidence appears as a word or number as well as an outline style. An empty pass says either "No slicks found" or "Area not imaged", because these mean different things.
- **History:** the chart shows how much of the area each pass covered, so more imaging does not look like more spills. Repeated slicks in one place can point to a fixed source, such as a platform, wreck or natural seep, which vessel tracks would not reveal. Until there are three passes, the tab says how many it has and how many it needs.

## Tabs I left out

- **Forecast:** no drift cone, "at risk" coast or greyed-out tab.
- **Compare two passes:** a difference between passes cannot show whether oil moved, dispersed or is new. History covers recurrence.
- **Review:** this would repeat the Slicks list, so Confirm and Dismiss live there.

## Assumptions to check

- Slicks come as outlines, so area and length can be measured.
- Tracks come from vessel transponders (AIS).
- The analyst confirms or dismisses slicks before passing them on.
- Past passes are kept. If not, drop History and ship two tabs.
- You did not list wind data. Calm water can look like oil on radar images, so slicks stay "possible" until confirmed.

The 5 km distance and the three-pass minimum are starting values, not standards. Settle them with your analysts, using a few past cases where the source is known.
