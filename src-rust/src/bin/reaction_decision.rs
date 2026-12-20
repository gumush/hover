//! Read only the fixed reaction-test cue. No browser input or page content.
use anyhow::{ensure, Result};
use reflexdesk::{decision, settings::Keys};
use serde_json::json;
use std::io::{self, BufRead};
#[tokio::main]
async fn main() -> Result<()> {
    let client = reqwest::Client::new();
    let keys = Keys::load(false);
    for line in io::stdin().lock().lines() {
        let cue = line?;
        ensure!(
            matches!(cue.as_str(), "Click!" | "Wait for green"),
            "Unknown cue"
        );
        let start = std::time::Instant::now();
        let answer=decision::send(&client,&keys,"reaction",json!({"model":decision::MODEL,"input":format!("Reaction test. Current cue: {cue}"),"questions":{"action":{"type":"choice","instructions":"Click only when the cue says Click! Otherwise wait.","criteria":{"click":"Click!","wait":"Wait for green"}}}})).await?;
        let a = &answer["answers"]["action"];
        println!(
            "{} {} {:.2}",
            a["choice"].as_str().unwrap_or("wait"),
            decision::provider(&answer),
            start.elapsed().as_secs_f64() * 1000.
        );
    }
    Ok(())
}
