#set document(
  title: "The cost of enforcing tool permissions in LLM agents",
  author: ("Raj Nadkarni", "Khris Shie"),
  keywords: ("runtime verification", "tool-using agents", "CS 262A"),
  date: none,
)
#set page(width: 40in, height: 30in, fill: white, margin: (x: 1.1in, top: 0.88in, bottom: 0.8in))

#let blue = rgb("#002676")
#let gold = rgb("#fdb515")
#let ink = luma(27)
#let muted = luma(65)
#let rule = luma(190)
#let mono = "DejaVu Sans Mono"

#set text(font: "DejaVu Sans", size: 29pt, fill: ink, lang: "en")
#set par(leading: 0.44em, spacing: 0.63em)
#set heading(numbering: none, outlined: false)
#show heading.where(level: 1): set text(size: 43pt, weight: "bold", fill: blue)
#show heading.where(level: 2): set text(size: 33pt, weight: "bold", fill: blue)
#show heading: set block(above: 12pt, below: 13pt)

#let note(body) = text(size: 27pt, fill: muted, body)
#let code(body) = text(font: mono, size: 0.89em, body)
#let divider = line(length: 100%, stroke: 1.25pt + rule)
#let row-rule = (left: none, right: none, top: none, bottom: 1pt + rule)
#let source(title, url) = link(url, text(size: 25pt, fill: blue, title))
#let repo = "https://github.com/ranadkar/262-project"

#let refund = json("../experiments/raj/cache_friendly_exposure/results/prompt_comparison.json")
#let schemas(arm, request) = str(refund.examples.at(arm).requests.at(request).exposed_names.len())

#text(size: 90pt, weight: "bold", fill: blue, tracking: -1.3pt)[The cost of enforcing tool permissions in LLM agents]
#v(10pt)
#text(size: 34pt)[Raj Nadkarni and Khris Shie · UC Berkeley EECS · CS 262A]
#v(19pt)
#line(length: 100%, stroke: 2.5pt + gold)
#v(22pt)
#text(size: 34pt)[How much does runtime verification cost, and how does tool exposure affect agent efficiency and task success?]
#v(25pt)

#grid(
  columns: (10.8in, 14.5in, 11.2in),
  column-gutter: 0.65in,
  align: top + left,
  [
    = Refund workflow
    The agent verifies identity before issuing a refund, then sends the receipt on its next call.

    The prompt controls which tool descriptions the model sees. A decode-time mask controls which tool names it can generate, so #code[issue_refund] can be visible while its name is blocked before verification.
    #v(12pt)
    #set table(
      inset: (x: 10pt, y: 12pt),
      stroke: row-rule,
    )
    #text(size: 25pt)[
      #table(
        columns: (2.58in, 1fr, 1fr),
        table.header(
          [*Exposure*],
          [*Before refund* \ Identity verified],
          [*After refund* \ Receipt owed],
        ),
        [*Dynamic*],
        [#schemas("dynamic_mask", 1) schemas \ #code[issue_refund, …]],
        [Only #code[send_receipt]],
        [*Cumulative*],
        [#schemas("cumulative_tools", 1) schemas \ #code[…, issue_refund]],
        [Keep earlier 7 \ + #code[send_receipt]],
        [*Full + hints*],
        [#schemas("fixed_append_hint", 1) schemas \ Hint permits \ #code[issue_refund, …]],
        [Same #schemas("fixed_append_hint", 2) schemas \ Appended hint permits only #code[send_receipt]],
      )
    ]
    #v(8pt)
    #note[Recorded refund transition with abbreviated prompts.]
    #v(17pt)
    #divider
    #v(11pt)
    == Checker scaling
    #image("graphics/checker.svg", width: 10.8in, alt: "On log axes, LiveEnforcer rises to 81 milliseconds at 256 prior calls, while the three incremental configurations remain below one millisecond.")
    #v(3pt)
    #note[One allowed-call check with 16 contracts and 32 tools. Median of three seed medians, with 30 timings per seed.]
    #v(7pt)
    #note[At 256 prior calls, ACORN incremental took 0.105 ms, the ContrAgent warm core took 0.302 ms, and the ContrAgent full-trace probe took 81 ms.]
  ],
  [
    = Customer Service
    #note[Live Amazon SOP-Bench workflows · 30 tasks × 2 attempts per policy · Same contracts, with cache on for all policies]
    #v(14pt)
    #set table(
      columns: (1.65fr, 0.72fr, 1.10fr, 0.89fr),
      align: (left + horizon, right + horizon, right + horizon, right + horizon),
      inset: (x: 12pt, y: 14pt),
      stroke: row-rule,
    )
    #text(size: 27pt)[
      #table(
        table.header(
          [*Exposure policy*],
          [*KV reuse*],
          [*Mean wall time* \ #note[s / attempt]],
          [*Explicit* \ *completions*],
        ),
        [Dynamic masking], [60.4%], [5.085], [48 / 60],
        [Cumulative schemas], [78.7%], [8.127], [44 / 60],
        [Fixed + appended hints], [86.6%], [6.971], [36 / 60],
      )
    ]
    #v(7pt)
    #note[KV reuse is the share of logical input tokens reused. Explicit workflow completion requires a successful #code[submit_result] call.]
    #v(17pt)
    == Paired wall-time differences
    #image("graphics/customer-service.svg", width: 14.5in, alt: "Thirty paired task differences sorted by size. Twenty fall to the right of zero and ten to the left.")
    #v(3pt)
    #note[Each dot compares two-attempt means, including failures. The difference is fixed schemas plus appended hints minus dynamic masking. With fixed schemas, 20 of 30 tasks were slower. The paired mean was +1.886 s (95% interval +0.455 to +3.566 s).]
    #v(12pt)
    With fixed schemas and appended hints, the model generated 703 tokens per attempt, up from 531 with dynamic masking. Generation took 1.90 s longer. Mean prefill was 66 ms shorter (95% interval −131 to +4 ms).
  ],
  [
    = Tool-name masking
    #note[60 Amazon SOP-Bench tasks, each run once under four conditions with Qwen3-4B.]
    #v(20pt)
    #image("graphics/name-mask.svg", width: 11.2in, alt: "Graded report-step success for changing schemas is 47 with the mask off and 46 on. For full schemas it rises from 43 to 60.")
    #v(4pt)
    #note[The mask’s benefit was 30 percentage points greater with full schemas than with changing schemas (95% paired interval +18.3 to +41.7 points).]
    #v(12pt)
    A graded success means reaching the report step with all contracts met and a matching grade. The benchmark adapter can fill in the final submission.
    #v(24pt)
    #divider
    #v(11pt)
    == Conclusion
    In our experiments, incremental verification was inexpensive. Tool exposure changed inference cost and interacted with name masking to affect task success.
  ],
)

#v(1fr)
#divider
#v(10pt)
#grid(
  columns: (15in, 16.5in, 1fr),
  column-gutter: 0.65in,
  align: top + left,
  [
    == Fixed-turn control
    #note[On 40 live Know Your Business tasks, a turn schedule and contract-adaptive exposure each cut time per attempt by 15.4% versus fixed signatures. Normalized requests, replies, and tool traces matched in all 120 pairs (three attempts per task).]
  ],
  [
    == Serving replay
    #note[Replay held prompt token IDs and output lengths fixed within policy on 60 logged Amazon SOP-Bench workflows. Prefix caching cut mean client wall time per model decision by 4.6% / 7.0% at one stream and 27.8% / 39.6% at eight (dynamic / stable schemas).]
  ],
  [
    #v(12pt)
    #source([Measurements and analysis], repo + "/blob/poster-synthesis/findings.md")
  ],
)
