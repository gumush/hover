# LiquidAI d1 for Hover on Apple Silicon

The fork routes Hover's Rust decision calls through a process-wide setting. Restart Hover after changing it. The existing Decision 2 switch still controls the decision layer. UI strings may still refer to Google. The execution model is configured separately.

| HOVER_DECISION_MODE | Behavior |
|---|---|
| gemini (default) | Original Gemini Decision 2 transport |
| d1 | Local text decisions with no Google credential required. Works with Device only. |
| omni | Local d1-Omni-2B, without a Google credential. Uses the same text inputs as d1. |
| hybrid | Local first. Ask Google when any answer has confidence below 0.86. Keep local risk or injection warnings at or above 0.45. Requires cloud access and a Google key. |

Disable screenshots for local and hybrid decisions. Mixed media is rejected. Local errors do not trigger cloud retries in this adapter. Hover's regular execution planner can still use its configured provider. For offline use choose Device only and a local planner. Device only disables hybrid. The local service accepts requests from other processes on this machine. Only run it on a trusted host. The server runs checkpoint Python code and expects a trusted, already downloaded model directory.

## Build and run

Tested with Python 3.12, torch 2.14.1, torchvision 0.29.1, transformers 5.21.0, Pillow 13 and LiquidAI/d1-2B revision cfe5760ff5d5998f91d9ac56bd4b2dbd96996d41. From the repository root, use an environment with the model dependencies installed.

```sh
npm ci --ignore-scripts
npm run build
cargo build --locked --manifest-path src-rust/Cargo.toml --bins
python scripts/d1/serve.py "$D1_MODEL_DIR"
```

Keep the server running. In a second terminal run the desktop decision smoke test and start Hover.

```sh
export HOVER_DECISION_MODE=d1
cargo test --manifest-path src-rust/Cargo.toml --test d1 -- --ignored
src-rust/target/debug/reflexdesk
```

The local adapter maps binary probability p to confidence max(p, 1-p) and uses the expected ordinal level for the clarity rubric. These are routing heuristics. Local usage has zero API cost. The existing desktop guard still applies.

## Controlled Safari benchmarks

The Python scripts drive a fixed sequence through Safari and macOS Accessibility. They use Hover's decision transport via Rust binaries. They do not run the free-form desktop planner. They require a normal Safari window, Accessibility and Safari automation permission. Keep the active tab unchanged. Gemini and hybrid send public titles or fixed cues to Google using GEMINI_API_KEY. These standalone tests make direct API calls outside Hover's daily budget.

```sh
mkdir -p evidence
swiftc scripts/d1/safari.swift -o evidence/ax
swiftc scripts/d1/reaction.swift -o evidence/rt
python3 scripts/d1/run.py d1
python3 scripts/d1/run.py gemini
python3 scripts/d1/run.py hybrid
python3 scripts/d1/rt.py d1 gemini hybrid
```

The listing task searches the first page for Mac Studio 128 GB. It classifies titles, visits selected or uncertain candidates, and checks brand, model, RAM and chip. The comparison uses reviewed listings as ground truth. Check contradictory fields manually. The scripts write local JSON in evidence. Google Sheets publication is a separate authenticated connector step. The seconds field ends after detail checks, before publication.

The reaction test uses the first four individual times before the site's summary. It reacts to the accessible Click! heading, checks focus and hit target before posting a mouse click, and does not submit scores. The model also evaluates the wait cue. A local check blocks premature clicks. The display field is the site's measurement and ms is the decision call duration. Browser, network, hardware and idle time affect all timings.


## Omni comparison

Tested with LiquidAI/d1-Omni-2B at revision `a0b7ef8eb06a45718a171cf08ac774a5d34432b8`. Run the same server with the trusted Omni directory. The presence of audio_encoder_config selects port 28634. Standard d1 stays on 28633. Set `HOVER_DECISION_MODE=omni` before launching Hover or the desktop smoke test. Hybrid still uses standard d1.

```sh
python3 scripts/d1/serve.py "$OMNI_MODEL_DIR"
```

In a second terminal after the build and Swift setup above, run:

```sh
python3 scripts/d1/run.py omni
python3 scripts/d1/rt.py omni
python3 scripts/d1/audio.py "$OMNI_MODEL_DIR"
```

The last test is independent of Hover voice input. It needs ffmpeg and the macOS voices Yelda and Samantha. It synthesizes six commands in each language and sends 16 kHz mono samples directly to the model. It also tests the written commands with the same six choices. No microphone or transcription service is used. Timing includes the first inference and excludes speech synthesis. The desktop transport remains text-only.
