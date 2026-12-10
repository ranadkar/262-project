#set document(
  title: "The cost of a tool permission",
  author: ("Raj", "Khris"),
  keywords: ("runtime verification", "tool-using agents", "CS 262A"),
  date: none,
)
#set page(width: 40in, height: 30in, margin: (x: 1.1in, top: 0.88in, bottom: 0.8in))

#let navy = rgb("#17384c")
#let teal = rgb("#087f82")
#let ink = rgb("#20313b")
#let muted = rgb("#506470")
#let rule = rgb("#cbd9df")
#let pale = rgb("#edf5f5")
#let mono = "DejaVu Sans Mono"

#set text(font: "DejaVu Sans", size: 29pt, fill: ink, lang: "en")
#set par(leading: 0.44em, spacing: 0.63em)
#show strong: set text(fill: navy)
#set heading(numbering: none, outlined: false)
#show heading.where(level: 1): set text(size: 42pt, weight: "bold", fill: navy)
#show heading.where(level: 2): set text(size: 32pt, weight: "bold", fill: navy)
#show heading: set block(above: 12pt, below: 12pt)

#let label(body) = text(size: 22pt, weight: "bold", fill: teal, tracking: 0.8pt, body)
#let note(body) = text(size: 24pt, fill: muted, body)
#let code(body) = text(font: mono, size: 22pt, body)
#let change(body) = text(fill: teal, weight: "bold", body)
#let divider = line(length: 100%, stroke: 1.25pt + rule)
#let source(title, url) = link(url, text(size: 21pt, fill: navy, title))
#let repo = "https://github.com/ranadkar/262-project"

#let refund = json("../experiments/raj/cache_friendly_exposure/results/prompt_comparison.json")
#let schemas(arm, request) = str(refund.examples.at(arm).requests.at(request).exposed_names.len())

#text(size: 26pt, fill: teal, weight: "bold", tracking: 1.2pt)[CS 262A · Raj and Khris]
#v(8pt)
#text(size: 96pt, weight: "bold", fill: navy, tracking: -1.9pt)[The cost of a tool permission]
#v(16pt)
#text(size: 40pt, fill: navy)[What does it cost to enforce a tool permission once we account for how the model responds?]
#v(12pt)
#text(size: 29pt, fill: muted)[We measure one verifier check, a live agent’s full attempt, and a model decision replayed on a serving system.]
#v(24pt)
#line(length: 100%, stroke: 3pt + navy)
#v(24pt)

#grid(
  columns: (10.8in, 14.5in, 11.2in),
  column-gutter: 0.65in,
  align: top + left,
  [
    #label[MECHANISM]
    = A refund changes permissions
    An agent reads tool schemas (names and arguments) to propose calls. A refund contract requires identity verification first and a receipt immediately afterward.
    #v(6pt)
    #note[Recorded #code[normal_01] trace · Abbreviated prompt excerpts]
    #v(6pt)
    #set table(
      inset: (x: 12pt, y: 11pt),
      stroke: (x, y) => (bottom: 0.9pt + rule),
      fill: (x, y) => if y == 0 { pale },
    )
    #text(size: 23pt)[
      #table(
        columns: (2.58in, 1fr, 1fr),
        table.header(
          [*Exposure policy*],
          [*Before refund* \ Identity verified],
          [*After refund* \ Receipt owed],
        ),
        [*Dynamic*],
        [#schemas("dynamic_mask", 1) schemas \ #code[issue_refund, …]],
        [#change[#schemas("dynamic_mask", 2) schema \ #code[send_receipt]]],
        [*Cumulative*],
        [#schemas("cumulative_tools", 1) schemas \ #code[…, issue_refund]],
        [Keep earlier 7 \ #change[\+ #code[send_receipt]]],
        [*Full + hints*],
        [#schemas("fixed_append_hint", 1) schemas \ Hint 2 permits \ #code[issue_refund, …]],
        [Same #schemas("fixed_append_hint", 2) schemas \ Keep prior hints \ #change[Append hint 3 \ Only #code[send_receipt]]],
      )
    ]
    #v(9pt)
    #note[With full schemas, a separate decode-time name mask blocks the visible name #code[issue_refund] before #code[verify_identity] and allows it afterward (illustration).]
    #v(17pt)
    #divider
    #v(11pt)
    == A check can revisit the entire trace
    #image("graphics/checker.svg", width: 10.8in, alt: "On log axes, LiveEnforcer rises to 81 milliseconds at 256 prior calls, while the three incremental configurations remain below one millisecond.")
    #v(3pt)
    #note[One allowed-call check on M5 Max CPU with 16 contracts and 32 tools. Medians across three rule-set seeds, 30 timings per seed. The log x-axis omits zero prior calls.]
    #v(5pt)
    #note[Warm #code[guard_before] and ACORN maintain monitor state. LiveEnforcer re-evaluates the trace.]
  ],
  [
    #label[LIVE AGENT · CUSTOMER SERVICE]
    = More reuse, slower episodes
    #note[Amazon SOP-Bench · 30 tasks × 2 attempts per policy \ Qwen3-4B Q4_K_M · llama.cpp · RTX 4070 SUPER]
    #v(14pt)
    #set table(
      columns: (1.8fr, 0.73fr, 0.97fr, 0.86fr),
      align: (left + horizon, right + horizon, right + horizon, right + horizon),
      inset: (x: 15pt, y: 14pt),
      stroke: (x, y) => (bottom: 1pt + rule),
      fill: (x, y) => if y == 0 or y == 3 { pale },
    )
    #text(size: 27pt)[
      #table(
        table.header(
          [*Exposure policy* \ #note[Cache on in all arms]],
          [*KV reuse*],
          [*Mean wall time* \ #note[s / attempt]],
          [*Explicit* \ *completions*],
        ),
        [Dynamic masking], [60.4%], [5.085], [48 / 60],
        [Cumulative schemas], [78.7%], [8.127], [44 / 60],
        [*Fixed + appended hints*], [*86.6%*], [*6.971*], [*36 / 60*],
      )
    ]
    #v(7pt)
    #note[KV reuse is the share of logical input tokens reused. Explicit completion requires a successful #code[submit_result] call.]
    #v(18pt)
    == Fixed schemas + hints minus dynamic masking
    #image("graphics/customer-service.svg", width: 14.5in, alt: "Thirty paired task differences, sorted. Twenty are positive and ten are negative, with a dashed mean at plus 1.886 seconds.")
    #v(3pt)
    #note[Each point averages two attempts per policy, including failures. Fixed + hints was slower on 20 tasks (four by over 9 s) and faster on 10. Mean +1.886 s, 95% paired interval +0.455 to +3.566 s.]
    #v(15pt)
    #block(width: 100%, fill: pale, inset: (x: 20pt, y: 15pt))[
      *Generation dominated the change.* Prefill was 66 ms lower in the point estimate, with a 95% interval crossing zero. Generation rose by 1.90 s per attempt.
    ]
  ],
  [
    #label[LIVE AGENT · NAME MASK]
    = The mask helps with full schemas
    #note[Same 60 Amazon SOP-Bench tasks in each of four conditions · Native tool catalogs · One attempt per task per condition · Qwen3-4B, Mac MPS]
    #v(20pt)
    #image("graphics/name-mask.svg", width: 11.2in, alt: "Graded report-step success for changing schemas is 47 with the mask off and 46 on. For full schemas it rises from 43 to 60.")
    #v(4pt)
    #note[The mask’s effect differed by *30.0 percentage points* between full and changing schemas (95% paired interval +18.3 to +41.7 points).]
    #v(14pt)
    A success means reaching the report step with all contracts met and a matching grade. The benchmark adapter can fill in the final submission.
    #v(15pt)
    #divider
    #v(12pt)
    == What the live runs establish
    A policy changes the model’s choices as well as its input. A stable catalog can increase reuse, while restricting names can help the agent reach the report step. These effects were measured in separate setups.
  ],
)

#v(1fr)
#divider
#v(14pt)
#grid(
  columns: (1fr, 1.12fr, 0.84fr),
  column-gutter: 0.65in,
  align: top + left,
  [
    #label[FIXED-TURN CONTROL · LIVE]
    #v(6pt)
    #text(size: 27pt)[*A turn schedule matched contract-adaptive exposure.* Both cut time per attempt by 15.4% versus fixed signatures on Know Your Business. Normalized requests, replies and tool traces matched on all 120 paired attempts across 40 tasks.]
  ],
  [
    #label[PREFIX-CACHE CONTROL · REPLAY]
    #v(6pt)
    #text(size: 27pt)[*Caching saved more under load.* On 60 logged workflows, vLLM held prompt IDs and output lengths fixed within each policy. Caching cut mean client wall time per decision 4.6% / 7.0% at one stream and 27.8% / 39.6% at eight (dynamic / stable).]
  ],
  [
    #label[IMPLICATION]
    #v(6pt)
    #text(size: 27pt)[Measure checker cost, model work and task outcomes separately when choosing how to enforce a tool policy.]
    #v(9pt)
    #source([Measurements and analysis], repo + "/blob/poster-synthesis/findings.md")
  ],
)
