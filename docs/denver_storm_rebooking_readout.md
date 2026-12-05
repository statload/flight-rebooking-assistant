# **Denver Storm Rebooking Analysis**

**Sources:** 60 Denver Storm Rebooking Call Logs (CL-001 to CL-060; 15–18 Nov 2026\) and Rosalind Mkhize’s interview (INT-ROSALIND-01; 17 Nov 2026).

## **Average minutes per rebooking step — measured**

| Step | Avg minutes | Valid records | Missing timings | Share of step time |
| :---- | :---: | :---: | :---: | :---: |
| Find Open Flights | 5.42 | 58 | none | 38% |
| Check Waiver Rules | 3.02 | 57 | CL-022 | 21% |
| Reseat Party | 2.18 | 58 | none | 15% |
| Confirm And Notify | 1.97 | 58 | none | 14% |
| Document Booking | 1.81 | 57 | CL-041 | 13% |

58 non-abandoned calls are included; CL-029 and CL-055 are excluded. Missing timings are omitted from each step’s average, while recorded zeros are retained. Rounded shares total 101%.

**CL-038:** Steps sum to 13.9 minutes versus 16.9 minutes of total handle time: a 3.0-minute reconciliation gap. The session-drop note may explain it, but the logs do not establish which timing is incomplete or incorrect.

## **Passenger groups — measured**

| Group | Calls | Find (min) | Waiver (min) | Reseat (min) | Handle (min) | Hold (min) | Screens |
| :---- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Party of 1 | 26 | 4.62 | 2.99 | 0.05 | 11.38 | 1.92 | 7.4 |
| Party of 2 | 21 | 5.45 | 3.14 (n=20) | 2.26 | 14.50 | 2.98 | 11.2 |
| Party of 3+ | 11 | 7.26 | 2.87 | 7.05 | 21.56 | 8.22 | 19.8 |
| of which split across flights | 6 | 7.50 | 2.88 | 7.58 | 22.40 | 8.83 | 20.7 |
| Waiver eligible | 46 | 5.51 | 2.60 (n=45) | 2.51 | 14.52 | 3.64 | 11.3 |
| Waiver ineligible | 12 | 5.09 | 4.58 | 0.91 | 14.12 | 2.96 | 10.4 |

All time columns are averages in minutes. Handle denotes total handle time. Hold is shown separately and is not added to total handle time. Split-party calls are a subset of parties of 3+; waiver groups overlap party-size groups.

# 

# **One-page readout**

**Find Open Flights is the largest step on average, at 5.42 minutes.** Large-party calls average 21.6 minutes of total handle time and report 8.2 minutes of hold time. Hold is shown separately and is not added to total handle time.

## **Three bottlenecks**

**1\. Find Open Flights is the largest step on average, at 5.42 minutes.** Search averages 4.62 minutes for solo passengers and 7.26 for parties of 3+. Notes describe paging through sold-out flights (CL-016, CL-026, CL-054). Rosalind describes one-flight-at-a-time search \[00:01:09\] and estimates 6–7 minutes \[00:02:06\], versus 5.29 across her 10 logged calls; different call mixes may contribute to this difference.

**2\. Check Waiver Rules: ineligible fares take about two minutes longer.** Eligible calls average 2.60 minutes (45 valid timings), versus 4.58 for ineligible calls (12). Fare disputes prompted supervisor escalations (CL-013, CL-042). Rosalind describes rereading the waiver \[00:06:42\] and an extra screen switch \[00:07:05\]. Her fare-class estimates \[00:05:44, 00:07:57\] cannot be directly tested because fare class is not logged.

**3\. Reseat Party: large parties concentrate the work.** Parties of 3+ are 19% of calls but account for 61% of reseat minutes and 45% of reported hold minutes. Six split-party calls average 22.4 minutes of total handle time and report 8.8 minutes of hold time. Rosalind recalls a 35–40-minute family call \[00:15:16\]. The interview example cannot be confidently matched to a logged call; the longest logged total handle time is 25.1 minutes (CL-032).

## **Key data limitations**

CL-038 has a 3.0-minute reconciliation gap. The session-drop note may explain it, but the logs do not establish which timing is incomplete or incorrect. Missing step timings reduce some denominators. Hold is not added to handle time because the timing definitions do not establish whether it is already included. Interview estimates are recollections, not measured timers. Shift starts are not recorded, so calls before 08:00 cannot test a start-of-shift slowdown; fare-class and connection effects also remain untested.

## **Three recommendations**

**1\. Combine flight availability.** Show viable departures, party capacity and connection windows in one list; carry the chosen flight across screens to reduce paging and manual notes \[00:01:09, 00:02:35\].

**2\. Put waiver guidance on the booking screen.** Display eligibility, the applicable clause, fare difference and a dispute/escalation rule to reduce repeated reading and screen switches \[00:06:42, 00:07:05; CL-013, CL-042\].

**3\. Support large-party decisions.** Offer side-by-side split options, feasible seat holds and agreed lead-approval rules \[00:13:43, 00:16:36\]. Before testing improvements, define handle/hold timing, reconcile gaps and record missing context.

# 

# **Key prompt used**

Use the 60 Denver Storm Rebooking Call Logs (CL-001 to CL-060) and Rosalind’s interview (INT-ROSALIND-01).

Create a table showing the average minutes for each of the five rebooking steps and the number of valid records used. Exclude abandoned calls CL-029 and CL-055, treat missing timings as missing rather than zero, and flag CL-038’s 3-minute gap.

Then write a one-page readout focused on Find Open Flights, Check Waiver Rules, and Reseat Party. Explain the main bottlenecks, compare relevant passenger groups, and suggest improvements. Support your findings with call IDs and interview timestamps, keeping measured times separate from interview estimates.

**Changes made to Claude’s output:** I removed unsupported timing assumptions, qualified uncertain comparisons and the CL-038 discrepancy, condensed the readout to one page, and reformatted the tables for clarity.

