"""Generate the slide deck that follows the narration, then render it to PNGs.

The source export loops its visuals every 29.88s, so only five stills exist for
262s of speaking. This builds a real deck instead: one slide per beat of the
transcript, written to match what is being said at that second, in the same
design language as the original (navy, mint, amber, Segoe UI).

Writes out/deck/NN.html and renders out/deck/NN.png at 1920x1080 with headless
Chrome. Slide timings live in build_timeline.py.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "deck"

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

CSS = """
@page { size: 1920px 1080px; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; width: 1920px; height: 1080px; overflow: hidden; }
body {
  font-family: "Segoe UI", Arial, sans-serif;
  color: #ffffff;
  background:
    radial-gradient(62% 50% at 63% 42%, #0c1a2f 0%, rgba(12,26,47,0) 68%),
    radial-gradient(46% 40% at 9% 92%, #0a1e35 0%, rgba(10,30,53,0) 74%),
    #081828;
}
.vignette {
  position: absolute; inset: 0;
  background: radial-gradient(120% 96% at 50% 46%, rgba(0,0,0,0) 52%, rgba(0,0,0,0.55) 100%);
}
.meta {
  position: absolute; right: 107px; top: 62px;
  color: #46566c; font-size: 17px; font-weight: 600; letter-spacing: 4px;
}
.progress { position: absolute; left: 0; bottom: 0; height: 4px; background: #7fdcc0; opacity: 0.32; }
.content { position: absolute; left: 107px; top: 104px; width: 1650px; }
.eyebrow { color: #7fdcc0; font-size: 20px; font-weight: 600; letter-spacing: 6px; text-transform: uppercase; }
h1 { margin: 22px 0 0 0; font-size: 70px; line-height: 1.1; font-weight: 700; letter-spacing: -1.5px; }
.sub { margin-top: 18px; font-size: 30px; line-height: 1.42; color: #9aa8b8; max-width: 1440px; }
.stage { position: absolute; left: 107px; top: 430px; width: 1706px; height: 450px; display: flex; flex-direction: column; justify-content: center; }
.glyph { position: absolute; right: 96px; bottom: 118px; width: 210px; height: 210px; opacity: 0.13; }
.stage.center { text-align: center; }
.rule { width: 124px; height: 5px; background: #e8a33d; border-radius: 3px; }

/* token pills */
.tokrow { display: flex; align-items: center; gap: 16px; flex-wrap: nowrap; }
.tok {
  background: #12233a; border: 1px solid rgba(127,220,192,0.22); border-radius: 14px;
  padding: 20px 30px; font-size: 34px; font-weight: 600; color: #eef4fb; white-space: nowrap;
}
.tok.hl { background: #e8a33d; border-color: #e8a33d; color: #1d1206; box-shadow: 0 14px 34px rgba(232,163,61,0.26); }
.tok.dim { opacity: 0.42; }
.tok.ghost { background: transparent; border-style: dashed; color: #7d8ea3; }
.arrow { color: #7fdcc0; font-size: 34px; padding: 0 6px; }
.arrow.solid { color: #e8a33d; }
.note { margin-top: 30px; color: #e8a33d; font-size: 27px; font-weight: 600; }
.note.muted { color: #8494a8; font-weight: 400; }

/* panels and grids */
.panel {
  background: #0c1a2d; border: 1px solid rgba(127,220,192,0.26); border-radius: 22px;
  padding: 30px 34px;
}
.panel .lbl { color: #7fdcc0; font-size: 17px; font-weight: 600; letter-spacing: 4px; text-transform: uppercase; }
.grid3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 26px; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 30px; }
.card {
  background: #0c1a2d; border: 1px solid rgba(127,220,192,0.24); border-radius: 22px;
  padding: 30px 32px 34px 32px; min-height: 200px;
}
.card .k { color: #7fdcc0; font-size: 17px; font-weight: 600; letter-spacing: 4px; text-transform: uppercase; }
.card .v { margin-top: 20px; font-size: 30px; line-height: 1.35; color: #e6edf6; }
.card .v em { color: #e8a33d; font-style: normal; font-weight: 600; }
.card.amber { border-color: rgba(232,163,61,0.42); }

/* kv tiles */
.kvrow { display: flex; align-items: flex-end; gap: 14px; }
.kv { width: 62px; height: 84px; border-radius: 14px; background: #e8a33d; }
.kv.b { background: #7fdcc0; }
.kv.new { height: 104px; box-shadow: 0 12px 28px rgba(232,163,61,0.3); }
.kv.dim { background: #2c3f5c; }
.kv.ghost { background: transparent; border: 1px dashed #3c4f68; }

/* bars */
.bars { display: flex; flex-direction: column; gap: 22px; }
.bar { display: grid; grid-template-columns: 300px 1fr 110px; align-items: center; gap: 24px; }
.bar .lbl { color: #b9c6d6; font-size: 25px; }
.bar .t { height: 22px; background: #16263c; border-radius: 11px; overflow: hidden; }
.bar .f { height: 100%; border-radius: 11px; background: #7fdcc0; }
.bar .f.amber { background: #e8a33d; }
.bar .n { color: #7fdcc0; font-size: 24px; font-weight: 600; text-align: right; }

/* numbered steps */
.steps { display: flex; align-items: stretch; gap: 18px; }
.step {
  flex: 1; background: #0c1a2d; border: 1px solid rgba(127,220,192,0.18); border-radius: 20px;
  padding: 26px 26px 30px 26px;
}
.step.on { border-color: rgba(232,163,61,0.75); background: #131e2c; box-shadow: 0 16px 40px rgba(232,163,61,0.12); }
.step .n {
  width: 46px; height: 46px; border-radius: 50%; background: #22344b; color: #cfe0f0;
  font-size: 22px; font-weight: 700; display: flex; align-items: center; justify-content: center;
}
.step.on .n { background: #e8a33d; color: #1d1206; }
.step .t { margin-top: 20px; font-size: 27px; font-weight: 600; line-height: 1.25; }
.step .d { margin-top: 12px; font-size: 21px; line-height: 1.4; color: #8d9db0; }

/* stat */
.stat .big { font-size: 132px; font-weight: 700; letter-spacing: -4px; line-height: 1; }
.stat .big em { color: #e8a33d; font-style: normal; }
.stat .cap { margin-top: 22px; font-size: 28px; color: #9aa8b8; max-width: 1180px; line-height: 1.4; }

/* chips */
.chips { display: flex; gap: 14px; flex-wrap: wrap; }
.chip {
  border: 1px solid rgba(127,220,192,0.3); background: #0e1e31; color: #dbe6f2;
  border-radius: 999px; padding: 14px 26px; font-size: 24px; font-weight: 500;
}
.chip.on { background: #e8a33d; border-color: #e8a33d; color: #1d1206; font-weight: 600; }

/* layer rows */
.layers { display: flex; flex-direction: column; gap: 14px; }
.layer { display: flex; align-items: center; gap: 20px; }
.layer .ln { width: 150px; color: #7f90a5; font-size: 21px; letter-spacing: 2px; }

/* two columns */
.col .h { color: #7fdcc0; font-size: 17px; font-weight: 600; letter-spacing: 4px; text-transform: uppercase; }
.col p { margin: 16px 0 0 0; font-size: 27px; line-height: 1.42; color: #c2cfdd; }
.col p em { color: #e8a33d; font-style: normal; font-weight: 600; }
.col.bad .h { color: #e8a33d; }

/* quotes / statements */
.statement { font-size: 46px; line-height: 1.34; color: #dfe8f2; max-width: 1300px; font-weight: 400; }
.statement em { color: #e8a33d; font-style: normal; font-weight: 600; }
"""


def tokrow(labels, hl=(), dim=(), ghost=()):
    out = []
    for i, l in enumerate(labels):
        cls = "tok"
        if i in hl:
            cls += " hl"
        if i in dim:
            cls += " dim"
        if i in ghost:
            cls += " ghost"
        out.append(f'<div class="{cls}">{l}</div>')
    return '<div class="tokrow">' + "".join(out) + "</div>"


def kvrow(n, new_last=False, dim_from=None, ghost_from=None):
    out = []
    for i in range(n):
        cls = "kv" + (" b" if i % 2 else "")
        if new_last and i == n - 1:
            cls += " new"
        elif dim_from is not None and i >= dim_from:
            cls += " dim"
        elif ghost_from is not None and i >= ghost_from:
            cls += " ghost"
        out.append(f'<div class="{cls}"></div>')
    return '<div class="kvrow">' + "".join(out) + "</div>"


def panel(label, inner):
    return f'<div class="panel"><div class="lbl">{label}</div><div style="margin-top:26px">{inner}</div></div>'


def cards(items, amber=()):
    out = []
    for i, (k, v) in enumerate(items):
        cls = "card amber" if i in amber else "card"
        out.append(f'<div class="{cls}"><div class="k">{k}</div><div class="v">{v}</div></div>')
    return '<div class="grid3">' + "".join(out) + "</div>"


def bars(items):
    out = []
    for lbl, pct, amber in items:
        cls = "f amber" if amber else "f"
        out.append(
            f'<div class="bar"><div class="lbl">{lbl}</div>'
            f'<div class="t"><div class="{cls}" style="width:{pct}%"></div></div>'
            f'<div class="n">{pct}%</div></div>')
    return '<div class="bars">' + "".join(out) + "</div>"


def steps(items, active=0):
    out = []
    for i, (t, d) in enumerate(items):
        cls = "step on" if i == active else "step"
        out.append(f'<div class="{cls}"><div class="n">{i + 1}</div>'
                   f'<div class="t">{t}</div><div class="d">{d}</div></div>')
    return '<div class="steps">' + "".join(out) + "</div>"


def chips(labels, on=()):
    out = []
    for i, l in enumerate(labels):
        out.append(f'<div class="chip{" on" if i in on else ""}">{l}</div>')
    return '<div class="chips">' + "".join(out) + "</div>"


def twocol(left_label, left_html, right_label, right_html, left_bad=False):
    return ('<div class="grid2">'
            f'<div class="col{" bad" if left_bad else ""}"><div class="h">{left_label}</div>{left_html}</div>'
            f'<div class="col"><div class="h">{right_label}</div>{right_html}</div>'
            '</div>')


def layers(rows):
    out = []
    for name, n, hl in rows:
        out.append(f'<div class="layer"><div class="ln">{name}</div>{kvrow(n)}</div>')
    return '<div class="layers">' + "".join(out) + "</div>"


# (eyebrow, headline, sub, stage html)
SLIDES = [
    ("The idea", "Imagine asking an AI to keep going",
     "It continues your sentence. The KV cache is what makes that continuation fast.",
     f'{panel("YOUR PROMPT", tokrow(["Explain a difficult idea"]))}'
     f'<div class="note">One short prompt. A long answer.</div>'),

    ("Tokens", "One token at a time",
     "A token is a word, part of a word, or punctuation.",
     cards([("A word", "&ldquo;cache&rdquo;"),
            ("Part of a word", "&ldquo;be&rdquo; + &ldquo;liev&rdquo; + &ldquo;able&rdquo;"),
            ("Punctuation", "&ldquo;.&rdquo; &nbsp; &ldquo;,&rdquo; &nbsp; &ldquo;!&rdquo;")])),

    ("Context", "Every token looks back",
     "To choose what comes next, the model reads everything that came before it.",
     tokrow(["Explain", "this", "idea", "clearly"], hl=(3,))
     + '<div class="note">The next token is chosen from this whole context &mdash; every single step.</div>'),

    ("The problem", "Without a cache, the past is redone",
     "For each new token, the earlier context is processed again.",
     '<div class="tokrow">' + "".join(
         f'<div class="tok{" dim" if i else ""}">{t}</div>'
         for i, t in enumerate(["Context", "Context", "Context"]))
     + '<div class="arrow solid">&#8594;</div><div class="tok hl">next</div></div>'
     '<div class="note">The same tokens. Recomputed. Again and again.</div>'),

    ("The problem", "The longer the answer, the more repeated work",
     "Work per token climbs as the context grows, so generation slows down where it matters most.",
     bars([("Short answer &middot; 10 tokens", 12, False),
           ("Medium answer &middot; 60 tokens", 48, False),
           ("Long answer &middot; 200 tokens", 92, True)])),

    ("Attention", "A quick look at attention",
     "The cache lives inside attention, so here is the one picture that explains it.",
     '<div class="statement">At every layer, the model reshapes each token into three '
     'representations: <em>a query</em>, <em>a key</em>, and <em>a value</em>.</div>'),

    ("Attention", "Every token becomes three things",
     "Same token, three different jobs.",
     cards([("Q &middot; Query", "What information is needed right now?"),
            ("K &middot; Key", "Where in the context is it?"),
            ("V &middot; Value", "What is the information itself?")])),

    ("Attention", "Ask. Locate. Carry.",
     "Read that way, the three are easy to keep apart.",
     cards([("Query", "The question being asked at this step."),
            ("Key", "The label that makes a token findable."),
            ("Value", "What travels forward once it is found.")], amber=(0,))),

    ("Compute", "One token in, one new K and V",
     "When a token is processed, its key and value are calculated at every attention layer.",
     twocol("Layer 1", '<div style="margin-top:22px">' + kvrow(1) + '</div>',
            "Layer 2 &hellip; Layer N",
            '<div style="margin-top:22px">' + kvrow(1) + '</div>')),

    ("The insight", "Earlier tokens don't change",
     "Generation is left to right: once a token is written, its K and V stay exactly the same.",
     tokrow(["Explain", "this", "idea", "clearly", "&hellip;"], dim=(4,))
     + '<div class="note">Fixed for the rest of the answer &mdash; so why compute them twice?</div>'),

    ("The cache", "So keep them",
     "Saved keys and values are the KV cache: a working memory for the next token.",
     panel("KV CACHE", kvrow(6) + '<div class="note">Keys and values, kept for every token so far.</div>')),

    ("Reuse", "Next token: compute one, reuse the rest",
     "Only the newest token is calculated. Everything before it comes straight from the cache.",
     panel("CONTEXT SO FAR", kvrow(7, new_last=True)
           + '<div class="note">One new K and V added &mdash; the six before it are read, not rebuilt.</div>')),

    ("Reuse", "Nothing is rebuilt",
     "The representations already computed are never calculated a second time.",
     '<div class="stat"><div class="big"><em>1</em> new pair</div>'
     '<div class="cap">instead of one pair for every token in the context, for every single step.</div></div>'),

    ("Analogy", "A long document, and a notebook",
     "Reading is the work. Notes are what you keep.",
     '<div class="statement">Think of reading a long document while taking notes: you read once, '
     'then answer <em>from the notes</em>.</div>'),

    ("Analogy", "Re-read everything, or keep notes",
     "A question after every paragraph makes the difference obvious.",
     twocol("Re-read the whole document",
            "<p>Start from page one for every question. Correct, and <em>slow</em>.</p>",
            "Refer to your notes",
            "<p>Read once, keep what matters, answer from that. <em>Fast</em>.</p>",
            left_bad=True)),

    ("Analogy", "The cache is those notes",
     "Not the document. The distilled thing you can look things up in.",
     '<div class="statement">The KV cache is that notebook &mdash; <em>for the attention mechanism</em>.</div>'),

    ("Not a copy", "It isn't a copy of the words",
     "The cache holds model-generated information that the next step can use, not the original text.",
     chips(["the words", "the tokens", "the KV cache"], on=(2,))
     + '<div class="note">Only one of these is the cache.</div>'),

    ("The process", "1 &middot; Process the prompt",
     "The prompt goes through the model and its key and value entries are created.",
     steps([("Pre-fill", "Prompt &rarr; K and V"),
            ("Generate", "Next token"),
            ("Append", "New K and V"),
            ("Reuse", "Cache + latest"),
            ("Repeat", "Until done")], active=0)),

    ("The process", "2 &middot; Generate a token",
     "The model writes the next token from the context it has.",
     steps([("Pre-fill", "Prompt &rarr; K and V"),
            ("Generate", "Next token"),
            ("Append", "New K and V"),
            ("Reuse", "Cache + latest"),
            ("Repeat", "Until done")], active=1)),

    ("The process", "3 &middot; Add it to the cache",
     "The new token's key and value join what is already saved.",
     steps([("Pre-fill", "Prompt &rarr; K and V"),
            ("Generate", "Next token"),
            ("Append", "New K and V"),
            ("Reuse", "Cache + latest"),
            ("Repeat", "Until done")], active=2)),

    ("The process", "4 &middot; Reuse both",
     "The next token reads the earlier cache and the latest entry together.",
     steps([("Pre-fill", "Prompt &rarr; K and V"),
            ("Generate", "Next token"),
            ("Append", "New K and V"),
            ("Reuse", "Cache + latest"),
            ("Repeat", "Until done")], active=3)),

    ("The process", "Repeat until the answer is complete",
     "Each token adds one entry. Nothing older is ever recomputed.",
     steps([("Pre-fill", "Prompt &rarr; K and V"),
            ("Generate", "Next token"),
            ("Append", "New K and V"),
            ("Reuse", "Cache + latest"),
            ("Repeat", "Until done")], active=4)),

    ("The payoff", "Faster, token by token",
     "Generation stops repeating work it has already done.",
     '<div class="stat"><div class="big"><em>Less</em> compute</div>'
     '<div class="cap">per generated token, because the earlier context is read from memory '
     'instead of recalculated.</div></div>'),

    ("The payoff", "Speed you can serve",
     "Faster responses, and more requests handled on the same hardware.",
     bars([("Response latency", 34, False),
           ("Requests served", 86, True)])),

    ("The trade-off", "But the cache uses memory",
     "The speed is bought with GPU memory, and that memory is finite.",
     twocol("You save", "<p>Repeated computation on the context.</p>",
            "You spend", "<p>Memory to <em>hold</em> every cached key and value.</p>")),

    ("The trade-off", "Longer conversation, bigger cache",
     "As the exchange grows, so does the cache.",
     panel("KV CACHE &middot; GROWTH", kvrow(10) + '<div class="note">Every turn adds entries. None of them go away.</div>')),

    ("The trade-off", "Batches and bigger models cost more",
     "More concurrent requests and more layers both multiply the cache.",
     bars([("One request", 22, False),
           ("Eight requests", 58, False),
           ("Eight requests, larger model", 95, True)])),

    ("The balance", "Less compute, more memory",
     "That is the whole trade the KV cache makes.",
     twocol("Compute", "<p>Down. The model stops redoing its own work.</p>",
            "Memory", "<p>Up. It has to keep what it computed.</p>")),

    ("Strategies", "So there is no single default",
     "Inference systems pick a cache strategy that fits the model and the workload.",
     chips(["Dynamic", "Static", "Sliding window", "Compressed", "Offloaded"])),

    ("Strategies", "Dynamic vs static",
     "Grow the cache as tokens arrive, or reserve the space up front.",
     twocol("Dynamic", "<p>The cache <em>grows</em> as new tokens arrive. Flexible, but memory is allocated along the way.</p>",
            "Static", "<p>A fixed amount of space is reserved <em>in advance</em>. Predictable, but bounded.</p>")),

    ("Strategies", "Sliding window",
     "Keep only the recent section of the context, for models designed to work that way.",
     panel("SLIDING WINDOW", kvrow(9, dim_from=3)
           + '<div class="note">Older entries drop out of the window.</div>')),

    ("Strategies", "Compress or offload",
     "Some systems shrink the cache, or move it, to balance memory, speed, and quality.",
     cards([("Compress", "Store the cache in fewer bits."),
            ("Offload", "Move it to slower, larger memory."),
            ("Balance", "Trade latency and quality for space.")])),

    ("Strategies", "No single best setting",
     "Different trade-offs suit different models and workloads.",
     '<div class="statement">The right cache strategy is a <em>fit</em>, not a default.</div>'),

    ("Sharing K and V", "Change how heads share them",
     "Another way to shrink the cache is to change how attention heads share keys and values.",
     '<div class="statement">Attention has many <em>heads</em>. If heads share keys and values, '
     'the cache gets smaller.</div>'),

    ("Grouped query attention", "Fewer KV heads, shared by groups",
     "Groups of query heads point at a smaller set of key and value heads.",
     panel("GROUPED QUERY ATTENTION",
           tokrow(["Q", "Q", "Q", "Q", "Q", "Q"], dim=(1, 2, 4, 5))
           + '<div class="note">Six query heads &rarr; two key and value heads.</div>')),

    ("Grouped query attention", "Lower memory, quality depends on training",
     "How much quality you keep depends on how the model was designed and trained.",
     twocol("Memory", "<p>Down, because fewer key and value heads are stored.</p>",
            "Quality", "<p>Depends on the model's <em>design and training</em>.</p>")),

    ("Recap", "The main idea",
     "The KV cache stores keys and values from previous tokens so the model can reuse them.",
     panel("KV CACHE", kvrow(8, new_last=True)
           + '<div class="note">Stored once. Reused for every token after it.</div>')),

    ("Recap", "Cheap to compute, costly to hold",
     "It reduces repeated computation while consuming memory that grows with context.",
     twocol("What it saves", "<p>Repeated computation, token after token.</p>",
            "What it costs", "<p>Memory, growing with the context.</p>")),

    ("Next time", "Behind every new token",
     "A growing set of cached context, helping the model keep going.",
     '<div class="statement">Next time you watch a model write a long answer, <em>that</em> '
     'is what is happening under it.</div>'),

    ("Thanks for watching", "I'm Shivayogi",
     "If this made the KV cache easier to understand, follow for more practical AI and software engineering explainers.",
     '<div class="rule"></div>'),
]


def page(index, eyebrow, head, sub, stage):
    pct = index / len(SLIDES) * 100
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>{CSS}</style></head>
<body>
<div class="vignette"></div>
<div class="meta">KV CACHE &nbsp;&middot;&nbsp; {index:02d} / {len(SLIDES)}</div>
<div class="content">
  <div class="eyebrow">{eyebrow}</div>
  <h1>{head}</h1>
  <div class="sub">{sub}</div>
</div>
<div class="stage">{stage}</div>
<svg class="glyph" viewBox="0 0 300 300" fill="none">
  <rect x="6" y="96" width="66" height="66" rx="14" fill="#e8a33d"/>
  <rect x="86" y="96" width="66" height="66" rx="14" fill="#7fdcc0"/>
  <rect x="166" y="96" width="66" height="66" rx="14" fill="#e8a33d"/>
  <rect x="246" y="96" width="48" height="66" rx="14" fill="#2c3f5c"/>
  <rect x="46" y="186" width="66" height="66" rx="14" fill="#2c3f5c"/>
  <rect x="126" y="186" width="66" height="66" rx="14" fill="#7fdcc0"/>
  <rect x="206" y="186" width="66" height="66" rx="14" fill="#e8a33d"/>
</svg>
<div class="progress" style="width:{pct:.1f}%"></div>
</body></html>"""


INTRO_CSS = """
@page { size: 1920px 1080px; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; width: 1920px; height: 1080px; overflow: hidden; }
body {
  font-family: "Segoe UI", Arial, sans-serif; color: #ffffff;
  background:
    radial-gradient(60% 52% at 30% 34%, #0c1a2f 0%, rgba(12,26,47,0) 70%),
    radial-gradient(44% 40% at 88% 88%, #0a1e35 0%, rgba(10,30,53,0) 74%),
    #081828;
}
.vignette { position: absolute; inset: 0;
  background: radial-gradient(120% 96% at 44% 46%, rgba(0,0,0,0) 50%, rgba(0,0,0,0.58) 100%); }
.meta { position: absolute; left: 107px; top: 96px;
  color: #7fdcc0; font-size: 20px; font-weight: 600; letter-spacing: 6px; text-transform: uppercase; }
h1 { position: absolute; left: 107px; top: 330px; margin: 0;
  font-size: 92px; line-height: 1.06; font-weight: 700; letter-spacing: -2px; }
.sub { position: absolute; left: 107px; top: 566px; font-size: 34px; line-height: 1.4; color: #9aa8b8; }
.rule { position: absolute; left: 107px; top: 636px; width: 130px; height: 5px; background: #e8a33d; border-radius: 3px; }
.today { position: absolute; left: 107px; top: 690px; width: 640px;
  font-size: 29px; line-height: 1.5; color: #c2cfdd; }
.today em { color: #e8a33d; font-style: normal; font-weight: 600; }
.tag { position: absolute; left: 844px; top: 232px;
  color: #7fdcc0; font-size: 16px; font-weight: 600; letter-spacing: 5px; }
.frame { position: absolute; left: 832px; top: 262px; width: 1004px; height: 582px;
  border: 3px solid rgba(127,220,192,0.5); border-radius: 26px; }
.glow { position: absolute; left: 790px; top: 220px; width: 1090px; height: 660px;
  background: radial-gradient(closest-side, rgba(127,220,192,0.10), rgba(127,220,192,0)); }
"""

INTRO_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>__CSS__</style></head>
<body>
<div class="vignette"></div>
<div class="glow"></div>
<div class="meta">KV CACHE</div>
<h1>Hi, I'm<br>Shivayogi.</h1>
<div class="sub">20+ years in software development.</div>
<div class="rule"></div>
<div class="today">Today: <em>the KV cache</em> &mdash; the idea behind fast large language model inference.</div>
<div class="tag">PRESENTER</div>
<div class="frame"></div>
</body></html>"""

MASK_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
html, body { margin: 0; padding: 0; width: 980px; height: 558px; background: #000; overflow: hidden; }
.shape { width: 980px; height: 558px; border-radius: 18px; background: #fff; }
</style></head><body><div class="shape"></div></body></html>"""


def render(html_path, png_path):
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1",
                    "--window-size=1920,1080",
                    f"--user-data-dir={Path(OUT / '_chrome')}",
                    f"--screenshot={png_path}",
                    html_path.as_uri()],
                   check=True, capture_output=True)


def render_furniture():
    intro_html = OUT / "intro.html"
    intro_html.write_text(INTRO_HTML.replace("__CSS__", INTRO_CSS), encoding="utf-8")
    render(intro_html, OUT / "intro_bg.png")

    mask_html = OUT / "mask.html"
    mask_html.write_text(MASK_HTML, encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", "--window-size=980,558",
                    f"--user-data-dir={Path(OUT / '_chrome')}",
                    f"--screenshot={OUT / 'mask.png'}", mask_html.as_uri()],
                   check=True, capture_output=True)
    print("  intro background + rounded mask")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    render_furniture()
    for i, (eyebrow, head, sub, stage) in enumerate(SLIDES, 1):
        html = OUT / f"{i:02d}.html"
        png = OUT / f"{i:02d}.png"
        html.write_text(page(i, eyebrow, head, sub, stage), encoding="utf-8")
        render(html, png)
        print(f"  slide {i:02d}/{len(SLIDES)}  {head}")
    print(f"rendered {len(SLIDES)} slides -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
