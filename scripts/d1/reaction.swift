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
func find(_ el: AXUIElement, _ depth: Int = 0) -> AXUIElement? {
  if depth > 18 { return nil }
  if read(el, "AXRole") as? String == "AXWebArea" {
    return (read(el, "AXURL") as? URL)?.absoluteString
      == "https://humanbenchmark.com/tests/reactiontime" ? el : nil
  }
  for c in children(el) { if let match = find(c, depth + 1) { return match } }
  return nil
}
guard let area = find(win) else { exit(3) }
func first(_ e: AXUIElement, _ depth: Int = 0) -> AXUIElement? {
  if depth > 10 { return nil }
  let role = read(e, "AXRole") as? String
  if role == "AXHeading" { return e }
  if role == "AXLink" || role == "AXWebArea" && depth > 0 { return nil }
  for c in children(e) { if let hit = first(c, depth + 1) { return hit } }
  return nil
}
func value(_ el: AXUIElement) -> String {
  if !title(el).isEmpty { return title(el) }
  if let v = read(el, "AXValue") as? String { return v }
  if let c = children(el).first { return read(c, "AXValue") as? String ?? title(c) }
  return title(el)
}
func click(_ el: AXUIElement) {
  guard app.isActive, let current = find(win), CFEqual(current, area),
    let pos = read(el, "AXPosition"), let size = read(el, "AXSize")
  else { exit(4) }
  var p = CGPoint.zero
  var s = CGSize.zero
  AXValueGetValue(pos as! AXValue, .cgPoint, &p)
  AXValueGetValue(size as! AXValue, .cgSize, &s)
  p.x += s.width / 2
  p.y += s.height / 2
  var hit: AXUIElement?
  AXUIElementCopyElementAtPosition(AXUIElementCreateSystemWide(), Float(p.x), Float(p.y), &hit)
  guard let h = hit, CFEqual(h, el) || children(el).contains(where: { CFEqual($0, h) }) else {
    exit(5)
  }
  for type in [CGEventType.leftMouseDown, .leftMouseUp] {
    CGEvent(mouseEventSource: nil, mouseType: type, mouseCursorPosition: p, mouseButton: .left)?
      .post(tap: .cghidEventTap)
  }
}
func emit(_ s: String) {
  print(s)
  fflush(stdout)
}
var last = ""
for _ in 0..<12000 {
  guard let el = first(area) else {
    usleep(10000)
    continue
  }
  let text = value(el)
  if text != last && !text.isEmpty {
    last = text
    emit(text)
    guard let cmd = readLine() else { exit(0) }
    if cmd == "next" { continue }
    guard cmd == "click", value(el) == text else { exit(0) }
    click(el)
  }
  usleep(4000)
}
