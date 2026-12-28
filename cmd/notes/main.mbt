///|
// The live citation moves from the second note to the first. The note
// number and paragraph change, so align on the citation ID, not the index.
fn note(p : Int32, item : Int32) -> String {
  let payload = "{\"citationID\":\"caseA\",\"citationItems\":[{\"id\":\{item}}]}"
  @json.to_json([
    ("begin", p, ""),
    ("instr", p, " ADDIN ZOTERO_ITEM CSL_CITATION " + payload),
    ("end", p, ""),
  ]).stringify()
}

///|
fn main {
  let before = "[[]," + note(2, 11) + "]"
  let moved = "[" + note(1, 11) + ",[]]"
  let edited = "[" + note(1, 22) + ",[]]"
  let control = @audit.inspect_notes(before, moved)
  println("Unchanged after moving: \{control.unchanged}")
  let report = @audit.inspect_notes(before, edited)
  for c in report.changes {
    println(
      "\{c.code} note \{c.before_note} paragraph \{c.before} -> note \{c.after_note} paragraph \{c.after}",
    )
  }
}
