use reflexdesk::{decision, model::*, settings::Keys};

#[tokio::test]
#[ignore = "requires a running loopback d1 server and HOVER_DECISION_MODE=d1 or omni"]
async fn local_desktop_questions() {
    let expected = match decision::mode() {
        "omni" => decision::OMNI,
        "d1" => decision::D1,
        _ => panic!("select a local model"),
    };
    let mut f = Frame {
        window: WindowInfo {
            id: 77,
            pid: 3,
            app: "Notes".into(),
            title: "Reports".into(),
            bounds: Rect {
                x: 0.,
                y: 0.,
                w: 1000.,
                h: 760.,
            },
        },
        targets: vec![Target {
            label: "Find".into(),
            role: "button".into(),
            rect: Rect {
                x: 50.,
                y: 100.,
                w: 90.,
                h: 25.,
            },
            ..Default::default()
        }],
        ..Default::default()
    };
    f.index().unwrap();
    let body = decision::build(&f, &Step::new("Click Find"), None).unwrap();
    let reply = decision::send(&reqwest::Client::new(), &Keys::default(), "test", body)
        .await
        .unwrap();
    let pick = decision::parse(&f, &reply).unwrap();
    assert_eq!(pick.model, expected);
    assert_eq!(pick.choice, f.targets[0].id);
}

#[test]
#[ignore = "run with HOVER_DECISION_MODE=d1"]
fn device_only_local_pair() {
    use reflexdesk::settings::Prefs;
    assert_eq!(decision::mode(), "d1");
    let profile: Prefs =
        serde_json::from_str(include_str!("../../scripts/local-research/settings.json")).unwrap();
    assert!(profile.local_only && profile.reflex && !profile.pixels);
    profile.validate().unwrap();
    let mut invalid = profile.clone();
    invalid.local_url = "https://example.org/v1".into();
    assert!(invalid.validate().is_err());
    let mut cloud = profile;
    cloud.vessel = reflexdesk::settings::Vessel::Gemini;
    assert!(cloud.validate().is_err());
}
