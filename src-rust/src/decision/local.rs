use super::*;
use std::sync::OnceLock;
pub const OMNI: &str = "LiquidAI/d1-Omni-2B";
pub const D1: &str = "LiquidAI/d1-2B";

pub fn mode() -> &'static str {
    static MODE: OnceLock<String> = OnceLock::new();
    MODE.get_or_init(|| std::env::var("HOVER_DECISION_MODE").unwrap_or_else(|_| "gemini".into()))
}
pub fn provider(v: &Value) -> &'static str {
    if v["_local_d1"] == true {
        if v["_omni"] == true {
            OMNI
        } else {
            D1
        }
    } else {
        MODEL
    }
}
fn state(body: &Value) -> Result<&str> {
    let input = &body["input"];
    if let Some(text) = input.as_str() {
        return Ok(text);
    }
    let parts = input.as_array().context("Expected text input")?;
    ensure!(
        parts.len() == 1 && parts[0]["type"] == "text",
        "Disable screenshots for d1"
    );
    parts[0]["text"].as_str().context("Text missing")
}
fn normalize(body: &Value, mut v: Value) -> Result<Value> {
    let questions = body["questions"].as_object().context("Missing questions")?;
    ensure!(!questions.is_empty(), "Empty questions");
    for (key, q) in questions {
        let a = &mut v["answers"][key];
        ensure!(a["type"] == q["type"], "Unexpected d1 reply");
        match q["type"].as_str() {
            Some("choice") => {
                let (id, _) = choice(a)?;
                ensure!(q["criteria"].get(id).is_some(), "Unknown answer");
            }
            Some("noul") => {
                let p = prob(&a["noul"])?;
                a["confidence"] = json!(p.max(1. - p));
            }
            Some("score") => {
                let levels = q["criteria"].as_array().context("Missing scale")?;
                let mut mean = 0.;
                let mut sum = 0.;
                for i in 0..levels.len() {
                    let p = prob(&a["probabilities"][i.to_string()])?;
                    mean += p * i as f64;
                    sum += p;
                }
                ensure!((sum - 1.).abs() < 0.04, "Invalid d1 score");
                a["score"] = json!(mean);
            }
            _ => anyhow::bail!("Unsupported d1 question"),
        }
        prob(&a["confidence"])?;
    }
    v["usage"] = json!({"total_input_tokens":v["usage"]["input_tokens"],"total_output_tokens":v["usage"]["output_tokens"]});
    usage(&v)?;
    v["_local_d1"] = json!(true);
    Ok(v)
}
fn confident(v: &Value) -> bool {
    v["answers"].as_object().is_some_and(|a| {
        !a.is_empty()
            && a.values()
                .all(|x| x["confidence"].as_f64().unwrap_or_default() >= 0.86)
    })
}
async fn local(body: &Value, purpose: &'static str) -> Result<Value> {
    static CLIENT: OnceLock<Client> = OnceLock::new();
    let http = CLIENT.get_or_init(|| {
        Client::builder()
            .no_proxy()
            .redirect(reqwest::redirect::Policy::none())
            .build()
            .expect("local client")
    });
    let start = std::time::Instant::now();
    let omni = mode() == "omni";
    let endpoint = if omni {
        "http://127.0.0.1:28634/v1/decisions"
    } else {
        "http://127.0.0.1:28633/v1/decisions"
    };
    let raw = http
        .post(endpoint)
        .timeout(Duration::from_secs(5))
        .json(&json!({"state":state(body)?,"questions":body["questions"]}))
        .send()
        .await?
        .error_for_status()?
        .json()
        .await?;
    let mut v = normalize(body, raw)?;
    v["_omni"] = json!(omni);
    crate::trace::record(
        "decision",
        purpose,
        start.elapsed().as_secs_f64() * 1000.,
        usage(&v)?.input,
        0.,
        provider(&v),
    );
    Ok(v)
}
pub async fn send(http: &Client, k: &Keys, purpose: &'static str, body: Value) -> Result<Value> {
    match mode() {
        "d1" | "omni" => return local(&body, purpose).await,
        "hybrid" => {
            let v = local(&body, purpose).await?;
            if confident(&v)
                || v["answers"]["prompt_injection_detected"]["noul"]
                    .as_f64()
                    .unwrap_or_default()
                    >= 0.45
                || v["answers"]["is_destructive_or_external"]["noul"]
                    .as_f64()
                    .unwrap_or_default()
                    >= 0.45
            {
                return Ok(v);
            }
        }
        "gemini" => {}
        _ => anyhow::bail!("Invalid HOVER_DECISION_MODE"),
    }
    let mut v = super::gemini(http, k, purpose, body).await?;
    v["_local_d1"] = json!(false);
    Ok(v)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn threshold() {
        for (p, expected) in [(0.859, false), (0.86, true)] {
            assert_eq!(
                confident(&json!({"answers":{"x":{"confidence":p}}})),
                expected
            );
        }
    }
    #[test]
    fn reject_media() {
        assert!(state(&json!({"input":[{"type":"text","text":"ok"},{"type":"image"}]})).is_err());
    }
    #[test]
    fn scale() {
        let v=normalize(&json!({"questions":{"x":{"type":"score","criteria":["no","maybe","yes"]},"y":{"type":"noul"}}}),json!({"answers":{"x":{"type":"score","probabilities":{"0":0.1,"1":0.2,"2":0.7},"confidence":0.7},"y":{"type":"noul","noul":0.03}},"usage":{"input_tokens":3,"output_tokens":0}})).unwrap();
        assert!((v["answers"]["x"]["score"].as_f64().unwrap() - 1.6).abs() < 0.001);
        assert_eq!(provider(&v), D1);
        assert!(!confident(&v));
    }
}
