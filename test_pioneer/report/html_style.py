"""The style sheet of the HTML report.

It uses the fonts of the system, since the page loads nothing. A status is never shown by colour
alone: each has a word and a mark of its own as well.
"""

STYLE = """
:root {
  color-scheme: light dark;
  --paper: #f2f6f4; --sheet: #ffffff; --ink: #14211b; --faint: #52635a; --rule: #c8d5ce; --pen: #1a5a9e;
  --passed: #1c7048; --failed: #b8233a; --error: #96500a; --cancelled: #5d6b64;
  --failed-wash: #fbecee; --error-wash: #fbf1e3;
  --lettering: Bahnschrift, "DIN Alternate", "Roboto Condensed", "Segoe UI", system-ui, sans-serif;
  --text: "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif;
  --code: ui-monospace, "Cascadia Mono", Consolas, Menlo, monospace;
}
@media (prefers-color-scheme: dark) {
  :root {
    --paper: #101815; --sheet: #18221e; --ink: #e4ede8; --faint: #a0b1a8; --rule: #33443c; --pen: #8fc0f5;
    --passed: #5cc491; --failed: #ff8a97; --error: #eab063; --cancelled: #9fb0a7;
    --failed-wash: #35191f; --error-wash: #30230f;
  }
}
* { box-sizing: border-box; }
html { scroll-padding-top: 1rem; }
body { margin: 0; background: var(--paper); color: var(--ink); font: 1rem/1.55 var(--text); }
main, .top > div { max-width: 70rem; margin: 0 auto; padding: 0 1.25rem; }
main { padding-bottom: 4rem; }
a { color: var(--pen); text-underline-offset: .15em; }
:focus-visible { outline: 3px solid var(--pen); outline-offset: 2px; }
h1, h2, h3 { font-family: var(--lettering); font-weight: 600; line-height: 1.2; margin: 0; }
h2 { font-size: 1.5rem; margin: 3rem 0 .75rem; }
h3 { font-size: 1.1rem; overflow-wrap: anywhere; }
p { margin: 0; max-width: 72ch; }
.muted { color: var(--faint); }
.msg { font: .875rem/1.5 var(--code); overflow-wrap: anywhere; white-space: pre-wrap; max-width: none; }

.passed { --tone: var(--passed); } .failed { --tone: var(--failed); }
.error { --tone: var(--error); } .cancelled { --tone: var(--cancelled); }
.badge { color: var(--tone); font-weight: 600; white-space: nowrap; }
.badge::before { display: inline-block; width: 1.25em; }
.badge.passed::before { content: "\\2713"; } .badge.failed::before { content: "\\2715"; }
.badge.error::before { content: "!"; } .badge.cancelled::before { content: "\\2013"; }
.flaky { color: var(--error); white-space: nowrap; }

.top { background: var(--sheet); border-top: .5rem solid var(--tone); padding: 2rem 0 1.5rem; }
.top h1 { color: var(--tone); font-size: clamp(2.5rem, 8vw, 4rem); letter-spacing: -.01em; }
.top .verdict { font-size: 1.25rem; margin-top: .25rem; }
.facts { display: flex; flex-wrap: wrap; gap: .5rem 2.5rem; margin: 1.25rem 0 0; }
.facts div { min-width: 0; } .facts dt { color: var(--faint); font-size: .875rem; }
.facts dd { margin: 0; overflow-wrap: anywhere; font-variant-numeric: tabular-nums; }
.note { background: var(--error-wash); border-left: .25rem solid var(--error); margin-top: 1rem;
  max-width: none; padding: .6rem 1rem; }

.strip { margin: 2rem 0 0; }
.strip ol { display: flex; gap: 2px; list-style: none; margin: 0; padding: 0; height: 3.5rem; }
.strip li { container-type: inline-size; flex: 1 1 0; min-width: 4px; }
.strip a { background: var(--tone); color: var(--sheet); display: block; height: 100%; overflow: hidden;
  padding: .5rem .6rem; text-decoration: none; }
.strip a:hover { filter: brightness(1.15); }
.strip .cancelled a { background: repeating-linear-gradient(-45deg, var(--rule) 0 4px, transparent 4px 8px); }
.strip span { display: block; font-size: .875rem; line-height: 1.25; overflow: hidden; text-overflow: ellipsis;
  white-space: nowrap; }
@container (max-width: 5rem) { .strip a { padding: 0; } .strip span { display: none; } }
.strip .axis { border-top: 1px solid var(--rule); color: var(--faint); display: flex; font-size: .875rem;
  font-variant-numeric: tabular-nums; justify-content: space-between; margin-top: .4rem; padding-top: .25rem; }

.failure { background: var(--sheet); border-left: .25rem solid var(--tone); margin: 0 0 .75rem; padding: .9rem 1.1rem; }
.failure.failed .msg { background: var(--failed-wash); } .failure.error .msg { background: var(--error-wash); }
.failure .msg { margin-top: .6rem; padding: .5rem .75rem; }

.bar { align-items: baseline; display: flex; flex-wrap: wrap; gap: 0 2rem; justify-content: space-between; }
.only { align-items: center; display: inline-flex; gap: .5rem; min-height: 2.75rem; }
.only input { accent-color: var(--pen); height: 1.15rem; width: 1.15rem; }
body:has(#only:checked) .is-passed { display: none; }

.scroll { overflow-x: auto; }
table { background: var(--sheet); border-collapse: collapse; width: 100%; }
th, td { border-bottom: 1px solid var(--rule); padding: .55rem .8rem; text-align: left; vertical-align: top; }
th { color: var(--faint); font-weight: 600; }
td { overflow-wrap: break-word; } td.msg { min-width: 16rem; } td.test { min-width: 14rem; overflow-wrap: anywhere; }
.num { font-variant-numeric: tabular-nums; text-align: right; white-space: nowrap; }
tr:target td { background: var(--error-wash); }

.runner { background: var(--sheet); border-bottom: 1px solid var(--rule); content-visibility: auto;
  contain-intrinsic-size: auto 3.5rem; }
.runner > summary { align-items: baseline; cursor: pointer; display: flex; flex-wrap: wrap; gap: .25rem 1.25rem;
  padding: .8rem 1rem; }
.runner > summary::before { color: var(--faint); content: "+"; font-weight: 600; width: .75em; }
.runner[open] > summary::before { content: "\\2212"; }
.runner > summary::-webkit-details-marker { display: none; }
.runner > summary h3 { flex: 1 1 18rem; }
.runner .inside { padding: 0 1rem 1.25rem 2.75rem; }
.runner .inside > * + * { margin-top: .9rem; }
.inside details > summary { color: var(--pen); cursor: pointer; padding: .25rem 0; }
.files { margin: 0; padding-left: 1.2rem; }

@media (max-width: 40rem) {
  .steps thead, .cases thead { position: absolute; clip-path: inset(50%); height: 1px; overflow: hidden; }
  .steps tr, .cases tr { border-bottom: 1px solid var(--rule); display: grid; gap: .1rem .75rem;
    grid-template-columns: auto 1fr auto; padding: .7rem .9rem; }
  .steps td, .cases td { border: 0; padding: 0; min-width: 0; }
  .steps td:nth-child(3) { grid-column: 2; grid-row: 2; color: var(--faint); }
  .steps td:nth-child(4) { grid-column: 3; grid-row: 1; } .steps td:nth-child(5) { grid-column: 3; grid-row: 2; }
  .steps td.msg, .cases td.msg { grid-column: 1 / -1; min-width: 0; } td.msg:empty { display: none; }
  .runner > summary h3 { flex-basis: calc(100% - 3rem); }
  .runner .inside { padding-left: 1rem; }
}
@media print {
  body { background: none; } .only { display: none; } .runner { content-visibility: visible; }
}
"""
