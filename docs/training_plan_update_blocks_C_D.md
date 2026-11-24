# Training Plan Update — Gneist Schedule, Block B Remainder, Blocks C and D

*Written 13 Nov 2026. Two readers: Erlend, and a Claude Code agent implementing the changes in the Python block-plan code (`block_plan.py`, `block_b_data.py`, new `block_c_data.py`, new `block_d_data.py`). The code checklist is in Section 9.*

---

## 0. Summary

1. **The weekly layout changes.** The Thursday group sprint session at Gneist is now the main sprint day. Sunday at Gneist becomes one combined strength-and-power session. Monday becomes upper body plus hamstring/calf/trunk accessory work. Saturday is an optional short starts session.
2. **The new layout applies from now**, including the rest of Block B (weeks 6–7). Block B's loads and progressions stay the same; only where they happen changes.
3. **Sprint content is no longer prescribed** on group days. The app shows "follow the group program", personal guardrails, and a **fallback session** for days Erlend can't attend.
4. **Block C (23 Nov – 10 Jan): strength accumulation, hinge emphasis.** Trap bar deadlift is the primary lift; back squat is kept as a lower-volume secondary lift. A Christmas deload is built in.
5. **Block D (11 Jan – 28 Feb): intensification and power, front-squat block.** Front squat replaces back squat as the squat pattern; trap bar stays as a fast secondary lift. Optional indoor 60 m race.
6. **Box squat contrast and the PAP primer are retired** for winter. They depended on Erlend controlling the sprint session, which he no longer does on Thursdays. They can return in spring for his own sessions.
7. **Engine changes needed:** a weekday→slot map per block, several deload/test weeks per block, a per-date slot override, a fallback-session concept, and new codes. Details in Section 9.

---

## 1. New weekly layout

| Day | Slot | Session | Where | Notes |
|---|---|---|---|---|
| **Thu** | S1 | **Group short-sprint session** (block starts, 60 m runs, drills) | Gneist, 18:30 | Main sprint day. Follow the coaches' program; apply the personal guardrails (Section 4). Fallback if missed. |
| **Sun** | S3 | **Strength + power**: drills, jumps and throws → main lift(s) → accessories → trunk A | Gneist | Combines the old S5 (explosive) and S3 (heavy). About 120-150 min. Four days before Thursday. |
| **Mon** | S5 | **Upper + posterior chain**: Nordics (main dose), back extensions, upper body, calf/tib, trunk B | Gym or home | Three days before Thursday. Keep it moderate, no grinding. |
| **Tue** | S2 | Easy bike, 40–50 min Z1–Z2 | — | Unchanged. Skip Gneist's Tuesday speed-endurance group (Erlend's choice: not the focus yet). |
| **Wed** | — | Rest. Optional 10 min trunk A-lite at home | — | |
| **Fri** | — | Rest, or an easy 20–30 min flush ride | — | The day after the sprint session. |
| **Sat** | S4 | **Optional technical starts**: 4–6 block starts × 10–20 m at moderate effort + Nordics (light) + trunk A-lite | Gneist if access, else skip | Skip if anything is sore or if Thursday was a big session. |

**Why this order:** the heavy lower-body session sits four days before the sprint session. Hamstring eccentrics (Monday) are 72 h before it. Nothing hard is the day before Thursday. Two sessions a week (Thu + Sun) need the facility; the rest can be done anywhere.

**Slot keys:** the code keeps the slot keys `S1`–`S5`, but in Blocks C and D they mean different things (table above). Analytics must group by `session_type`, never by slot key.

---

## 2. Block B remainder (weeks 6–7) — move to the new layout

Per the app's current block calendar after the repeat week: wk 6 = 9–15 Nov, wk 7 = 16–22 Nov. **The agent must check this against the repeat-week config.**

| Old slot content (block_b_data) | Goes to | Change |
|---|---|---|
| S1 MV-1 / MV-W sprint | **Thu group** | Replaced by the group program + guardrails + fallback (fallback = B's original MV content for that week) |
| S1 box squat contrast + jump | — | **Dropped.** It can't follow Thursday's group session. |
| S1 Nordics main dose | **Mon** | Same dose as B data (wk 6: 3×5, wk 7: 2×4) |
| S1 trunk A | **Sun** | Same text |
| S3 main lift, RDL, optional accessory | **Sun** | Same loads/% as B data (wk 6: trap bar 3×3 @85% RPE 8; wk 7: back squat 3×2 @89% RPE 8). Keep the "RDLs never grinding" note, but change the reason to "Thursday is the sprint day". |
| S3 upper maintenance, calf/tib, trunk B | **Mon** | Same |
| S4 MV-2 | **Thu fallback only** | MV-2 is the fallback content if the group session is missed |
| S5 jumps, trap bar jump squat, throws | **Sun** (first, before lifting) | Same content |
| S5 Nordics light | **Sat** | Same (2×3) |
| S5 bike | **Fri** (optional flush) or dropped | |

**Week 7 adjustment:** don't stack two peaks on Sunday. Run wk 7 Sunday as jumps (3×3 each, best quality) → back squat 3×2 @89% → RDL 2×5. Skip the optional accessory. This is the last loaded week before Block C opens with a deload.

---

## 3. Block calendar, deloads and tests

Dates assume no more repeat weeks; the repeat-week config shifts everything automatically.

### Block C — 7 weeks, 23 Nov 2026 – 10 Jan 2027

| Wk | Dates | Type | Notes |
|---|---|---|---|
| 1 | 23–29 Nov | **Deload + KPI test** | The test Block B never got. Photocells at Gneist. |
| 2 | 30 Nov – 6 Dec | Build | |
| 3 | 7–13 Dec | Build | |
| 4 | 14–20 Dec | Peak | |
| 5 | 21–27 Dec | **Deload (Christmas)** | Facility likely closed; family week. Home/fallback versions. |
| 6 | 28 Dec – 3 Jan | Build | Gneist hours may be reduced. |
| 7 | 4–10 Jan | Peak (block close) | |

### Block D — 7 weeks, 11 Jan – 28 Feb 2027

| Wk | Dates | Type | Notes |
|---|---|---|---|
| 1 | 11–17 Jan | **Deload + KPI test** | |
| 2 | 18–24 Jan | Build | |
| 3 | 25–31 Jan | Build | |
| 4 | 1–7 Feb | Peak | |
| 5 | 8–14 Feb | **Deload / optional indoor 60 m race** | Race only if a suitable local indoor meet exists (ask the coaches). If none, run a KPI test here instead. |
| 6 | 15–21 Feb | Build | |
| 7 | 22–28 Feb | Peak (block close) | Block E (spring, outdoor season prep) opens with a test. |

**Engine:** these blocks have two deload weeks each, and test weeks that are separate from deloads. `deload_week: int` must become a collection (Section 9).

### KPI battery (Gneist, photocells) — every test week

Test fresh: at least 48 h after the last hard session, with the full warm-up.

1. **30 m from blocks** ×2 — new primary acceleration KPI.
2. **30 m standing start** ×1 — continuity with the Block A test (24 Aug).
3. **Flying 30 m** ×2 (30 m build) — headline top-speed KPI.
4. **60 m from blocks** ×1 — optional; race proxy, only if fresh after 1–3.
5. **Standing long jump** ×3, **CMJ** ×3 (mat or 240 fps flight time), **bodyweight**.

- **Timing method on every attempt.** Photocell, hand and video times are never compared directly.
- **Calibration:** on 1–2 photocell reps, also film at 240 fps, to measure the offset between video and photocell timing.
- **Start setup:** log the photocell start setup (first-movement trigger vs beam, distance behind the line) and the block settings.
- **Test day placement:** on a deload Thursday, ask whether the coaches can time the battery within the group session. Otherwise run it on Sunday at Gneist instead of the strength session, which is light that week anyway.

---

## 4. Thursday sprint session (S1) — guardrails and fallback

### 4.1 Group session (default)

The app shows: **"Follow the group program. Log reps, distances, start types and times."** plus these guardrails:

- **Effort ceiling.** 60 m runs at ~95%. The last rep is never the max-effort rep; being over-eager on the last rep is what caused the hamstring warning on 12 Nov.
- **Rep caps (early Block C).** Maximum ~6 × 60 m, or ~400 m of near-max running, plus 4–6 block starts. Cutting the coaches' rep count is always allowed; tell them.
- **Stop rule.** Any hamstring or calf tightness, a "pinch" during or right after a rep, or a rep clearly slower than the previous ones: sprinting is done for the day. Drills are fine.
- **Readiness.** Same rule as Block B: if the 7-day HRV mean is under 110 ms, or RHR is 44 or higher two mornings running, or sleep was under 6 h, cut 1–2 reps and keep intensity and rest.
- **Deload weeks.** Attend, but run starts plus 2–3 × 60 m at ~90%, or the test battery.
- **Warm-up add-ons**, if the group warm-up doesn't include them: arm-swing drill (2×10 s) and pogos (low dose, shin-gated, Section 6).

### 4.2 Fallback A — track or indoor straight available

Logged with the real session type (`ACC-1`, `MV-1`, `SPR-60`) and `substituted = 1`.

| Phase | Content |
|---|---|
| C build weeks (2–4, 6–7) | 4–6 block or 3-point starts × 20 m (~90%, 2–3 min rest) → 4–5 × 60 m from a ~2 m rolling start @ ~95%, 4–5 min rest. If 5 reps: sets of 3 + 2 with 8 min between sets. |
| D build weeks | 4 block starts × 30 m (timed) → 3 × flying 20 m (30–40 m build) → 2–3 × 60 m from blocks @ 95–98%, full rest (5–8 min) |
| Deload weeks | 3 starts × 20 m + 2 × 60 m @ ~90% |

Time every rep. Use photocells if available, otherwise video at 240 fps. Log `timing_method`.

### 4.3 Fallback B — no track (ice, closures, Christmas)

- **BIKE-P:** 6–8 × 6–8 s maximal seated-to-standing starts against heavy resistance, 2–3 min rest.
- **Hill sprints** 4–6 × 20–30 m, only if the surface is dry and safe.
- **Otherwise:** wall drills + A-skips + 3 × 3 broad jumps indoors.

---

## 5. Gym content — Blocks C and D

### 5.1 Principles for the winter

- **Hamstrings and hinges first.** Erlend is quad-dominant, his hamstrings are the injury risk at top speed, and deep back squats cost the most recovery. Shift the emphasis to hinges and posterior-chain strength.
- **Squats stay in the program.** Back squat stays in Block C at lower volume. Block D replaces it with front squats: same squat pattern, more upright torso, more trunk demand, less spinal loading and generally less recovery cost. Back squat returns in Block E, which keeps the 180 kg goal on track for spring.
- **Strength can take more of the weekly effort in winter**, since there's only one hard sprint day. It still never compromises Thursday: Sunday is the only heavy lower-body day, and Monday stays moderate.
- **Loads:** main lifts are %1RM against tracked e1RM (`PctLift`). Accessories are kg/reps with RPE caps.
- **New lifts start with a calibration session:** work up to the prescribed RPE, log it, and let the e1RM seed from that. This applies to front squat, rear-foot-elevated (RFE) split squat and back extension.

### 5.2 Block C — strength accumulation, hinge emphasis

**Sunday (S3) — session order:** jumps → throws → trap bar DL (with a contrast jump) → back squat → RFE split squat → (optional hip thrust) → trunk A.

| Wk | Trap bar DL (primary) | Contrast | Back squat (secondary) | RFE split squat |
|---|---|---|---|---|
| 1 (deload/test) | 3×3 @ 65%, RPE 5 | — | 2×3 @ 65% | — |
| 2 | 4×5 @ 75%, RPE 7 | 2 broad jumps ~60–90 s after each set | 3×4 @ 72%, RPE ≤7 | 3×6/leg (calibrate) |
| 3 | 4×4 @ 79%, RPE 7–8 | same | 3×4 @ 75%, RPE ≤7 | 3×6/leg, +load |
| 4 | 4×3 @ 83%, RPE 8 | same | 3×3 @ 78%, RPE ≤7 | 3×5/leg |
| 5 (Christmas deload) | 3×3 @ 65% if a gym is available, else skip | — | skip | home: bodyweight split squat 2×10/leg |
| 6 | 4×4 @ 80%, RPE 7–8 | same | 3×3 @ 78% | 3×5/leg, +load |
| 7 | 3×3 @ 86%, RPE 8 | same | 3×2 @ 80%, RPE ≤7 | 2×5/leg |

- Optional hip thrust 2×8 in weeks 2, 4 and 6 if time allows.
- **No separate RDL in Block C** on Sunday: the trap bar plus Monday's back extensions cover the hinge.

**Sunday jumps and throws (before lifting):**

| Wk | Jumps | Trap bar jump squat | Throws |
|---|---|---|---|
| 1 | Broad jump 2×3 (light) | 2×3 light, speed only | Skip |
| 2 | Broad jump 3×3 + hurdle hops 3×4 | 4×3 @ ~20–25% TBDL 1RM (55 kg cap if still a launch) | Rotational, 5 kg, 3×5/side |
| 3 | Standing triple jump 3×3 + hurdle hops 3×4 | 4×3 @ ~22–25% | Overhead, 5 kg, 3×5 |
| 4 | Alternating-leg bounds 4×4/leg | 4×3 @ ~25% | Rotational, 5 kg, 3×5/side |
| 5 | Skip (or 2×3 broad jumps at home) | Skip | Skip |
| 6 | Depth drops (20–30 cm, stick) 3×3 + broad jump 3×3 | 4×3 @ ~25% | Overhead, 5 kg, 3×5 |
| 7 | Best combo: triple jump 3×3 + bounds 3×4 | 3×3 @ ~25% | Rotational, 5 kg, 3×5/side |

Ground-contact budget for Sunday: ≤ ~50 contacts. Thursday already brings a lot.

**Monday (S5) — upper + posterior chain:**

| Wk | Nordic eccentric (main) | Single-leg 45° back extension | Upper (alternating) |
|---|---|---|---|
| 1 | 2×3 | 2×8/leg, bodyweight (calibrate) | Odd |
| 2 | 3×4 | 3×8/leg | Even |
| 3 | 3×5 | 3×8/leg, +plate | Odd |
| 4 | 3×5, less assist | 3×6/leg, +load | Even |
| 5 | 2×3 (home, if possible) | skip | Home push-ups/pull-ups |
| 6 | 3×5, least assist yet | 3×6/leg | Odd |
| 7 | 2×5 | 2×6/leg | Even |

- **Upper body.** Odd weeks: behind the neck push press 3×3 @ ~75% + weighted pull-up 3×5. Even weeks: bench 3×6 @ ~70% + row 3×8. Push press gets a little more emphasis than in Block B: it responds fast for Erlend and it trains trunk stiffness.
- **Calf/tib** every week, as in Block B: calf raise 3×6–8, soleus iso 3×30–45 s, tibialis raise 3×15–20. Deload weeks at 2 sets.
  - Watch the right calf (tightness in Nov). Drop to 2 sets if it's tender the next morning.
- **Trunk B** every Monday (Section 7).
- **Saturday light Nordics:** 2×3, from week 2.

### 5.3 Block D — intensification and power, front-squat block

**Sunday (S3) — session order:** jumps → throws → front squat → trap bar DL (fast) → RDL → trunk A.

| Wk | Front squat (primary) | Trap bar DL (secondary, bar speed) | RDL |
|---|---|---|---|
| 1 (deload/test) | Calibration: work up to a triple @ RPE 6, then 2×3 at that load | 3×2 @ 65% | 2×6 light |
| 2 | 4×4 @ 75%, RPE 7 | 4×2 @ 70%, max speed | 3×6, RPE 6 |
| 3 | 4×3 @ 80%, RPE 7–8 | 4×2 @ 72% | 3×6, +2.5–5 kg |
| 4 | 4×3 @ 83%, RPE 8 | 4×2 @ 75% | 3×5, +2.5 kg |
| 5 (deload / race) | 3×2 @ 70% (or skip in race week) | 3×2 @ 65% | skip |
| 6 | 4×2 @ 86%, RPE 8 | 3×2 @ 75% | 3×5 |
| 7 | 3×2 @ 88–90%, RPE 8 | 3×2 @ 75% | 2×5, RPE ≤7 |

- **Front squat e1RM seed:** if no history exists, seed it at ~80% of the current back squat e1RM, then let week 1 recalibrate it.
- **Trap bar DL:** every rep fast. If a rep slows visibly, end the set. This keeps the hinge strength from Block C without adding fatigue.
- **Back squat:** not trained in Block D. It returns in Block E.
  - **Alternative**, if Erlend prefers to keep it: in weeks 2, 4 and 6, work up to one double @ RPE 7 before the front squats. This is a decision for Erlend; the default is "not trained".

**Sunday jumps and throws (Block D):**

- **Depth jumps.** Only if the next-morning shin score was 0 throughout Block C. Then: depth jumps from 30 cm, 3×3, in weeks 2–4. Otherwise, depth drops as in Block C.
- **Single-leg work:** single-leg hops 3×4/leg and speed bounds 3×20 m.
- **Trap bar jump squat:** 4×3 @ ~25–30% with max intent.
- **Throws:** lighter and faster (3–4 kg) — rotational scoop toss and overhead, 3×5.
- **Deload/race week:** light hops only.

**Monday (Block D):**

- Nordics move toward full reps. Main dose 3×3–5 with minimal assist; once 3 unassisted reps are controlled, use full Nordics 2×3.
- Back extensions 3×6/leg, loaded.
- Upper, calf/tib and trunk B as in Block C.
- Saturday light Nordics: 2×3.

---

## 6. Plyo and shin rules (carried over, adapted)

- **Pogos:** sprint-day warm-ups only (Thu, Sat), 2×10 → 3×15 over the build weeks. None in deload weeks.
- **Shin gate (unchanged):** a next-morning shin score of 1 or more means no pogos, hurdle hops or depth work that week, and Thursday at the guardrail minimum.
- **New: niggle gate.** The same rule applies to the calves, Achilles and hamstrings. If one of them scores 1 or more the next morning, that week's Sunday plyos go to the light version, and Thursday's stop rule is strict.

---

## 7. Trunk blocks

Same exercises and principles as Block B (always after sprinting or lifting, log every set, progress only on clean reps). Phases mapped onto the new calendar ("B … text" = the matching entry in Block B's `_TRUNK_A_PHASES` / `_TRUNK_B_PHASES`):

| Block C/D week | Trunk A (Sun; Sat/Wed lite = 1 set of each) | Trunk B (Mon) |
|---|---|---|
| 1 (deload) | B "deload" text | B "deload" text |
| 2–3 | B "wk3" text | B "wk3" text |
| 4, 6, 7 | B "late" text | B "late" text |
| 5 (deload) | B "deload" text | B "deload" text |

**Block D additions:**

- **Trunk A:** replace the suitcase carry with a single-arm overhead carry (2×20 m/side) in weeks 2–4. Copenhagen planks go to long lever with top-leg movement.
- **Trunk B:** replace the dead bug with an ab-wheel rollout 3×6–8.

---

## 8. Logging and analytics improvements

1. **New session types:** `GRP-SS` (Gneist group short-sprint session), `GYM-U` (Monday upper + posterior chain), `ACC-T` (Saturday technical starts).
   - Sunday is logged as **two sessions**, `GYM-E` (jumps/throws) and `GYM-H` (lifts), the same day. This keeps Block A/B analytics continuous.
2. **New sprint exercise codes:** `block_start`, `sprint_60m`.
   - New `start_type` values: `block`, `rolling`. Standardise the existing ones to `standing`, `three_point`, `pushup`, `fly`.
3. **New strength codes:** `front_squat`, `rfe_split_squat`, `back_extension_sl`, `overhead_carry`, `ab_wheel`, `scoop_toss`. New jump codes: `single_leg_hop`, `speed_bound` (`depth_jump` already exists).
4. **New KPI test codes:** `30m_block`, `60m_block`.
5. **`timing_method` enum:** `photocell`, `hand`, `video240`, `video60`, `none`.
   - Analytics must **never** compare across timing methods without a stated offset.
   - Store a hand-timing flag and, once measured, the video→photocell calibration offset in config.
6. **Group-session flag:** `sessions.external = 1` for group sessions, so own-program and coach-program volume can be separated. Keep logging every rep that was run, including times when they're given.
7. **Niggle scores** in `daily_log`. Generalise `shin_score` into scored body parts: `shin`, `calf_l`, `calf_r`, `achilles_l`, `achilles_r`, `ham_l`, `ham_r` (0–3). Keep `shin_score` as an alias for history.
8. **Weekly metrics to add to the dashboard:**
   - near-max sprint metres, split own vs group
   - ground contacts (jumps + pogos)
   - e1RM trends for trap bar, back squat and front squat
   - Nordic assist level (`band` / `hand` / `none` + reps)
   - KPI results by timing method

---

## 9. Implementation checklist (for the Claude Code agent)

Do not rewrite Block A/B history. Everything below must leave past weeks rendering exactly as before.

1. **Weekday → slot map per block.**
   - Move the hard-coded weekday mapping into `BlockPlan` (e.g. `weekday_slots: dict[int, str]`). Default to the old map, so Blocks A and B are unchanged by default.
   - Add an `effective_from` date mechanism, so Block B uses the new map from wk 6 onward (Section 2).
   - New map: Thu→S1, Sun→S3, Mon→S5, Tue→S2, Sat→S4. Wed/Fri have no slot (the UI shows the optional rest-day items).
2. **Per-block `SLOT_NAMES`** reflecting Section 1.
3. **Several deload and test weeks.** Replace `deload_week: int` with `deload_weeks: set[int]`, and add `test_weeks: set[int]`. Keep backward compatibility: an `int` is converted to `{int}`.
   - C: deload {1, 5}, test {1}.
   - D: deload {1, 5}, test {1, 5}. Week 5 of D is a race or a test.
4. **Fallback sessions.** Add an optional `fallback` key to a slot dict, holding a list of `(label, items)` variants ("Fallback A — track available", "Fallback B — no track"). Render it collapsed under the main items. If the UI can't collapse, render it as items prefixed "If you can't attend:".
5. **External sessions.** Add `external: bool` on a slot dict. When it's true, the UI shows the guardrail items as the main content, and logging defaults to `sessions.external = 1`.
6. **Per-date slot override.** A config entry (like the repeat-week config), e.g. `{"2026-11-28": {"from": "S3", "to": "Sat"}}`, so weather swaps show the right plan on the right day.
7. **Update `block_b_data.py` weeks 6–7** per Section 2: move items into the new slots, drop the S1 box-squat contrast, make S1 external with B's original MV/MV-2 content as Fallback A, and apply the week 7 Sunday adjustment. Update the module docstring to record the change and its date.
8. **Create `block_c_data.py` and `block_d_data.py`** following the `block_b_data.py` pattern: static building blocks, helper builders, a `WEEKS` dict, and a `BlockPlan(...)`. Use `PctLift` for trap bar DL, back squat, front squat, BTN push press and bench; plain text for the rest.
   - Reuse the trunk text and the calf/tib helpers.
   - Note in the docstrings: "Block C/D content from training_plan_update_blocks_C_D.md, 13 Nov 2026".
9. **e1RM seeding** for lifts with no history: front squat = 0.80 × back squat e1RM; RFE split squat and back extension have no %. Mark the first session as "calibration" in the plan text.
10. **Codes and enums** from Section 8: add them to `exercises.csv` and to the Forms dropdowns. Validate enums in the pipeline: reject unknown codes, require numeric distances, and enforce uniqueness on session + exercise + set/rep.
11. **Tests:**
    - Block A/B rendering is unchanged for dates before 9 Nov 2026.
    - Block B wk 6–7 render with the new map.
    - C/D week numbers follow the repeat-week config.
    - Deload/test flags resolve for C wk 1/5 and D wk 1/5.
    - Fallback and external flags render.

---

## 10. Open questions (Erlend to fill in; the code should treat them as config)

- Gneist opening hours over Christmas and New Year, and whether members can use the indoor straight outside group sessions. This decides whether Fallback A or B is the default in C wk 5–6.
- Photocell availability for the C wk 1 test, and its start-trigger setup.
- Local indoor meets in Feb 2027 (candidate for D wk 5).
- Back squat in Block D: "not trained" (default) or "top double every other week".
