"""Illustrative, animated five-stage walkthrough of the completed ETL + EDA project.

The animation contains only fixed explanatory labels. It does not poll the
database, generate transactions, or imply that ETL runs continuously.
"""
import json

import streamlit.components.v1 as components


def render_project_pipeline(rows=3_000_888):
    """Render the project story as a self-contained, keyboard-accessible widget."""
    steps = [
        {
            "icon": "📦", "title": "Kaggle CSVs & Merge",
            "small": "5 source files",
            "summary": "Download and combine the original data",
            "detail": "We downloaded train.csv, stores.csv, transactions.csv, oil.csv "
                      "and holidays_events.csv from Kaggle. We joined them by "
                      "store, date and applicable holiday location while retaining "
                      "the original sales records.",
            "evidence": "Part 1 — Data merging"
        },
        {
            "icon": "📊", "title": "EDA · Before",
            "small": "Original, skewed sales",
            "summary": "Understand the uncleaned dataset",
            "detail": "We explored sales histograms, skewness, zero-sales heatmaps, "
                      "promotional differences, and daily, monthly and yearly patterns "
                      "before performing any cleaning.",
            "evidence": "Part 2 — EDA on original data"
        },
        {
            "icon": "🧹", "title": "Clean & Validate",
            "small": "Prepare 38 columns",
            "summary": "Clean missing data without rewriting the sales target",
            "detail": "We filled missing transaction and oil-price values using "
                      "documented rules, corrected holiday flags, added calendar "
                      "and log features, and checked the results with pandas and "
                      "a Pydantic sample.",
            "evidence": "Part 3 — Data cleaning"
        },
        {
            "icon": "🔍", "title": "EDA · After",
            "small": "Compare both versions",
            "summary": "Check what cleaning changed",
            "detail": "We compared before-and-after missing values and distributions "
                      "and revisited transactions, holiday patterns, extreme-value "
                      "flags and sales trends. Raw sales values remained unchanged.",
            "evidence": "Part 4 — EDA on prepared data"
        },
        {
            "icon": "🗄️", "title": "Store & Present",
            "small": "Database + dashboard",
            "summary": "Save the project results and present them",
            "detail": "The original and prepared datasets were stored for "
                      "analysis and made available to this Streamlit dashboard. "
                      "This is the final project-presentation step, not a live "
                      "data-ingestion or forecasting service.",
            "evidence": "Project output — database and deployment"
        },
    ]

    # Values are static labels from the documented project, not live counters.
    data = json.dumps(steps, ensure_ascii=False).replace("</", "<\\/")
    html = r"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root {color-scheme:dark;--bg:#090c13;--panel:#101723;--panel2:#0c121c;--line:#2d3b4d;
 --txt:#f4f6fc;--sub:#aab8c9;--cyan:#22d3ee;--purple:#a78bfa;--green:#34d399;}
*{box-sizing:border-box}html,body{margin:0;background:transparent;color:var(--txt);
 font:14px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;}
.wrap{background:linear-gradient(135deg,#090e17,#0c1120);border:1px solid var(--line);
 border-radius:19px;padding:21px 20px 18px;}
.heading{display:flex;justify-content:space-between;align-items:start;gap:12px;flex-wrap:wrap;}
.kicker{letter-spacing:.12em;color:var(--cyan);font:700 11px ui-monospace,monospace;}
h2{font-size:clamp(20px,2.5vw,27px);letter-spacing:-.035em;line-height:1.25;margin:5px 0 8px;}
.intro{margin:0;color:var(--sub);max-width:750px;}
.notlive{font-size:11px;border-radius:22px;border:1px solid #36616b;background:#10232d;
 color:#9ee5f1;padding:7px 11px;white-space:nowrap;}
.stages-wrap{overflow-x:auto;margin:21px 0 13px;padding-bottom:9px;scrollbar-color:#42536a transparent;}
.stages{min-width:860px;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:13px;}
.stage{min-width:0;position:relative;display:flex;flex-direction:column;align-items:start;
 background:var(--panel2);border:1px solid #263244;border-radius:15px;
 padding:17px 14px;min-height:181px;text-align:left;cursor:pointer;
 transition:background .32s,border-color .32s,transform .32s,box-shadow .32s;color:var(--txt);}
.stage:hover,.stage:focus-visible{border-color:var(--cyan);outline:none;}
.stage.active{background:linear-gradient(148deg,#0e2833,#121727);
 border-color:var(--cyan);box-shadow:0 0 0 1px #22d3ee33,0 9px 30px #22d3ee12;
 transform:translateY(-3px);}
.stage.done{border-color:#25604e;}
.stage:not(:last-child)::after{content:"";display:block;position:absolute;top:55%;right:-13px;
 width:13px;height:2px;background:var(--line);}
.stage-id{color:var(--cyan);font:700 11px ui-monospace,monospace;letter-spacing:.09em}
.stage-ico{font-size:26px;margin:10px 0 5px;line-height:1;}
.stage-title{font-size:15px;font-weight:750;line-height:1.3;margin:5px 0 7px}
.stage-small{color:var(--sub);font-size:12px;margin-top:auto;padding-top:8px}
.stage-status{color:var(--green);font:700 11px ui-monospace,monospace;margin-top:8px}
.rail{height:8px;background:#202a3a;border:1px solid #2d3b4d;border-radius:20px;
 margin:12px 16px 23px;position:relative;}
.rail-fill{height:100%;width:0;border-radius:inherit;background:linear-gradient(90deg,var(--purple),var(--cyan));
 transition:width .85s cubic-bezier(.2,.7,.2,1);}
.orb{width:18px;height:18px;position:absolute;left:0;top:50%;border-radius:50%;
 transform:translate(-50%,-50%);background:var(--cyan);box-shadow:0 0 0 5px #22d3ee25,0 0 21px #22d3ee66;
 transition:left .85s cubic-bezier(.2,.7,.2,1);}
.orb.playing{animation:pulse 1.4s ease-in-out infinite}
@keyframes pulse{50%{box-shadow:0 0 0 10px #22d3ee09,0 0 26px #22d3eeaa}}
.detail{background:#101925;border:1px solid #2a4154;border-radius:15px;padding:17px 20px;
 min-height:151px;animation:enter .5s ease both;}
.detail-number{color:var(--cyan);font:700 11px ui-monospace,monospace;letter-spacing:.08em}
.detail-title{font-size:19px;font-weight:750;margin:5px 0 6px}
.detail-summary{color:#f2f6ff;font-weight:600;margin-bottom:7px}
.detail-body{color:#b9c6d6;max-width:1000px;line-height:1.67}
.evidence{margin-top:8px;color:var(--green);font-size:12px}
@keyframes enter{from{opacity:.55;transform:translateY(7px)}to{opacity:1;transform:translateY(0)}}
.controls{display:flex;align-items:center;gap:9px;margin-top:16px;flex-wrap:wrap}
button.control{font:650 13px system-ui,-apple-system,"Segoe UI",sans-serif;
 background:#151e2b;border:1px solid #35445a;color:#e6f0fa;border-radius:10px;
 padding:9px 14px;cursor:pointer;min-width:90px;}
button.control.primary{color:#02161d;background:var(--cyan);border-color:var(--cyan);}
button.control:hover:not(:disabled){filter:brightness(1.16)}
button.control:disabled{opacity:.35;cursor:default}
button.control:focus-visible{outline:2px solid var(--cyan);outline-offset:3px}
.counter{margin-left:auto;color:#9fafc0;font:600 12px ui-monospace,monospace}
.disclaimer{color:#8296aa;font-size:11px;line-height:1.6;margin:13px 0 0}
@media(max-width:640px){.wrap{padding:15px 12px}.notlive{white-space:normal}
 .detail{padding:14px;min-height:175px}.counter{margin-left:0;width:100%;}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}
</style></head><body>
<div class="wrap" id="walkthrough" tabindex="0" aria-label="Five-stage project pipeline walkthrough">
  <div class="heading"><div><div class="kicker">OUR PROJECT WORKFLOW · 5 STAGES</div>
    <h2>From Kaggle files to a completed analytics project</h2>
    <p class="intro">A visual walkthrough of the work already carried out, in the order we performed it.</p>
  </div><div class="notlive">● Recorded workflow · Not live processing</div></div>
  <div class="stages-wrap"><div class="stages" id="stages"></div></div>
  <div class="rail" aria-hidden="true"><div class="rail-fill" id="fill"></div>
    <div class="orb" id="orb"></div></div>
  <div class="detail" id="detail" aria-live="polite">
    <div class="detail-number" id="detailNumber"></div>
    <div class="detail-title" id="detailTitle"></div>
    <div class="detail-summary" id="detailSummary"></div>
    <div class="detail-body" id="detailBody"></div>
    <div class="evidence" id="evidence"></div>
  </div>
  <div class="controls">
    <button class="control" id="previous" type="button">← Previous</button>
    <button class="control primary" id="next" type="button">Next →</button>
    <button class="control" id="play" type="button">Pause Ⅱ</button>
    <button class="control" id="restart" type="button">↻ Restart</button>
    <span class="counter" id="counter">Stage 1 / 5</span>
  </div>
  <p class="disclaimer">The moving marker illustrates project stages only. It does not represent an ongoing job, live database updates or real-time sales.</p>
</div>
<script>
(function () {
  "use strict";
  const steps = __STEPS__;
  const cards = document.getElementById("stages");
  const detail = document.getElementById("detail");
  const fill = document.getElementById("fill");
  const orb = document.getElementById("orb");
  const previous = document.getElementById("previous");
  const next = document.getElementById("next");
  const play = document.getElementById("play");
  const counter = document.getElementById("counter");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let index = 0;
  let playing = !reducedMotion;
  let clock = null;

  function text(id, value) { document.getElementById(id).textContent = value; }
  function createCards() {
    steps.forEach(function (step, i) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "stage";
      card.setAttribute("aria-label", "Go to stage " + (i+1) + ": " + step.title);
      const no = document.createElement("div");
      no.className = "stage-id"; no.textContent = "STAGE 0" + (i+1);
      const icon = document.createElement("div");
      icon.className = "stage-ico"; icon.textContent = step.icon;
      const title = document.createElement("div");
      title.className = "stage-title"; title.textContent = step.title;
      const small = document.createElement("div");
      small.className = "stage-small"; small.textContent = step.small;
      const status = document.createElement("div");
      status.className = "stage-status"; status.textContent = "";
      card.append(no,icon,title,small,status);
      card.addEventListener("click", function () { pause(); moveTo(i); });
      cards.append(card);
    });
  }
  function moveTo(n) {
    index = Math.min(steps.length - 1, Math.max(0,n));
    const stage = steps[index];
    Array.from(cards.children).forEach(function(card,i) {
      card.classList.toggle("active", i === index);
      card.classList.toggle("done", i < index);
      card.setAttribute("aria-current", i === index ? "step" : "false");
      card.querySelector(".stage-status").textContent =
        i < index ? "✓ Covered" : i === index ? "● In focus" : "";
    });
    const pct = index * 100 / (steps.length - 1);
    fill.style.width = pct + "%";
    orb.style.left = pct + "%";
    orb.classList.toggle("playing", playing);
    text("detailNumber", "STAGE 0" + (index + 1) + " / 0" + steps.length);
    text("detailTitle", stage.icon + "  " + stage.title);
    text("detailSummary", stage.summary);
    text("detailBody", stage.detail);
    text("evidence", stage.evidence);
    detail.style.animation = "none"; void detail.offsetWidth; detail.style.animation = "";
    previous.disabled = index === 0;
    next.disabled = index === steps.length - 1;
    text("counter", "Stage " + (index+1) + " / " + steps.length);
    if (index === steps.length - 1 && playing) pause();
  }
  function pause() {
    playing = false; if (clock !== null) {clearInterval(clock);clock=null;}
    play.textContent = "▶ Play";
    orb.classList.remove("playing");
  }
  function start() {
    if (index === steps.length - 1) index = 0;
    playing = true; play.textContent = "Pause Ⅱ";
    moveTo(index);
    if (clock !== null) clearInterval(clock);
    clock = setInterval(function() { moveTo(index+1); }, 4200);
  }
  previous.addEventListener("click", function(){ pause(); moveTo(index-1); });
  next.addEventListener("click", function(){ pause(); moveTo(index+1); });
  play.addEventListener("click", function(){ if(playing) pause(); else start(); });
  document.getElementById("restart").addEventListener("click", function(){pause();moveTo(0);});
  document.addEventListener("keydown", function(e){
    // Let a focused button handle Enter itself, without advancing twice.
    if (e.key==="Enter" && e.target.closest("button")) return;
    if(e.key==="ArrowRight" || e.key==="Enter"){e.preventDefault();pause();moveTo(index+1);}
    else if(e.key==="ArrowLeft"){e.preventDefault();pause();moveTo(index-1);}
  });
  createCards(); moveTo(0);
  if (playing) {clock=setInterval(function(){moveTo(index+1);},4200);}
})();
</script></body></html>""".replace("__STEPS__", data)
    components.html(html, height=665, scrolling=False)
