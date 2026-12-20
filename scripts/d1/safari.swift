import Cocoa

guard AXIsProcessTrusted() else { exit(2) }
func read(_ el: AXUIElement, _ key: String) -> CFTypeRef? {
  var obj: CFTypeRef?
  guard AXUIElementCopyAttributeValue(el, key as CFString, &obj) == .success else { return nil }
  return obj
}
func children(_ el: AXUIElement) -> [AXUIElement] { read(el, "AXChildren") as? [AXUIElement] ?? [] }
func title(_ el: AXUIElement) -> String { read(el, "AXTitle") as? String ?? "" }
let app = NSRunningApplication.runningApplications(withBundleIdentifier: "com.apple.Safari").first!
let root = AXUIElementCreateApplication(app.processIdentifier)
let win = read(root, "AXFocusedWindow") as! AXUIElement
func scan(_ el: AXUIElement, _ depth: Int, _ page: Bool) {
  if depth > 40 { return }
  let role = read(el, "AXRole") as? String ?? ""
  var ok = page
  if role == "AXWebArea" {
    guard let url = read(el, "AXURL") as? URL, url.scheme == "https",
      url.host == (ProcessInfo.processInfo.environment["HOVER_HOST"] ?? "www.sahibinden.com")
    else { return }
    print(url.absoluteString, title(el))
    ok = true
  }
  if ok && ["AXStaticText", "AXLink"].contains(role) {
    let t = [
      title(el), read(el, "AXDescription") as? String ?? "", read(el, "AXValue") as? String ?? "",
    ].filter { !$0.isEmpty }.joined(separator: " ")
    if !t.isEmpty { print(role, t, (read(el, "AXURL") as? URL)?.absoluteString ?? "") }
  }
  for e in children(el) { scan(e, depth + 1, ok) }
}
scan(win, 0, false)
