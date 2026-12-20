# Local research with Hover

This experimental command-line agent uses Hover's provider and decision modules. Qwen selects actions, writes search terms, chooses result IDs, reads accessible text and prepares the table. d1 classifies result titles. The bounded tools operate in a new Safari tab on a configured public site. They do not invoke the regular desktop planner or use screenshots.

Start the local d1 inference service as described in ../d1/README.md and load the model named in settings.json in LM Studio on the loopback address. Run from the repository root with a normal Safari window and macOS accessibility and automation access.

```sh
mkdir -p evidence
swiftc scripts/d1/safari.swift -o evidence/ax
cargo build --locked --manifest-path src-rust/Cargo.toml --bin local_research
export HOVER_PROFILE=scripts/local-research/settings.json HOVER_DECISION_MODE=d1
export HOVER_SEARCH=https://www.sahibinden.com/arama HOVER_SEARCH_KEY=query_text HOVER_LINK_PREFIX=/ilan/
src-rust/target/debug/local_research "$REQUEST"
```

Set REQUEST to one natural-language query for a table. The search URL, query parameter and allowed result path are site configuration. Only use public, read-only pages. Query text goes to the configured site. The adapter reads the focused Safari page, so leave the tab selected. The first page and limited text per result are available, with limits of 10 planner turns, 30 relevance votes and 20 page visits. Results may be incomplete.

The final JSON on stdout is a Sheets tool request. Column one contains numeric source references mapped to URLs in sources in row order. The client receiving the request must check the content, bind those links, write literal values to the user-authorized destination and verify the write. No Drive credentials are provided to the local models. Timing ends at the tool request.
