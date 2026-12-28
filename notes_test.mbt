///|
fn notes(streams : Array[String]) -> String {
  "[" + streams.join(",") + "]"
}

///|
test "note reordering matches by citation ID and remaps positions" {
  let a = notes(["[]", doc(["PAGE", one("abc", 2)]), doc([one("keep", 1)])])
  let b = notes([doc([one("abc", 3)]), doc([one("keep", 1)]), "[]"])
  let report = @moon-fieldcheck.inspect_notes(a, b)
  assert_true(report.ok)
  assert_eq(report.before_notes, 3)
  assert_eq(report.after_notes, 3)
  assert_eq(report.before.fields, 3)
  assert_eq(report.unchanged, 1)
  assert_eq(report.changes.length(), 1)
  let item = report.changes[0]
  assert_eq(item.code, "ITEMS_CHANGED")
  assert_eq(item.before_note, 2)
  assert_eq(item.before, 2)
  assert_eq(item.after_note, 1)
  assert_eq(item.after, 1)
}

///|
test "an end inside a different note cannot close a preceding field" {
  let input = notes([
    encode([("begin", 2, ""), ("instr", 2, one("a", 1))]),
    encode([("end", 7, "")]),
    doc([one("b", 4)]),
  ])
  let report = @moon-fieldcheck.inspect_notes(
    input,
    notes([doc([one("b", 8)])]),
  )
  assert_eq(report.issues.length(), 2)
  assert_eq(report.issues[0].code, "UNCLOSED_FIELD")
  assert_eq(report.issues[0].note, 1)
  assert_eq(report.issues[0].paragraph, 2)
  assert_eq(report.issues[1].code, "ORPHAN_END")
  assert_eq(report.issues[1].note, 2)
  assert_eq(report.issues[1].paragraph, 7)
  assert_eq(report.before.stable, 1)
  assert_eq(report.changes.length(), 1)
  assert_eq(report.changes[0].before_note, 3)
}

///|
test "duplicate citation IDs across notes use collection-wide field ordinals" {
  let stream = notes([doc(["PAGE", one("k", 9)]), "[]", doc([one("k", 8)])])
  let report = @moon-fieldcheck.inspect_notes("[]", stream)
  assert_eq(report.issues.length(), 1)
  assert_eq(report.issues[0].code, "DUPLICATE_CITATION_ID")
  assert_eq(report.issues[0].note, 3)
  assert_eq(report.issues[0].field, 3)
  assert_eq(report.issues[0].related, 2)
  assert_eq(report.changes.length(), 0)
}

///|
test "bad note envelopes never infer addition or deletion" {
  let report = @moon-fieldcheck.inspect_notes(
    notes([doc([one("x", 2)])]),
    "[[],[null]]",
  )
  assert_false(report.ok)
  assert_eq(report.issues[0].code, "INVALID_EVENT")
  assert_eq(report.issues[0].note, 2)
  assert_eq(report.issues[0].paragraph, 0)
  assert_eq(report.changes.length(), 0)
  let invalid = @moon-fieldcheck.inspect_notes("not-json", "{}")
  assert_false(invalid.ok)
  assert_eq(invalid.issues[0].note, 0)
  assert_eq(invalid.issues[1].note, 0)
}

///|
test "note creation and removal have a zero counterpart" {
  let a = notes([doc([one("A", 1)]), "[]", doc([one("B", 2)])])
  let b = notes([doc([one("C", 3)]), doc([one("D", 2)])])
  let r = @moon-fieldcheck.inspect_notes(a, b)
  assert_eq(r.changes.length(), 3)
  assert_eq(r.changes[0].code, "REMOVED")
  assert_eq(r.changes[0].after, 0)
  assert_eq(r.changes[0].after_note, 0)
  assert_eq(r.changes[1].code, "ID_CHANGED")
  assert_eq(r.changes[1].before_note, 3)
  assert_eq(r.changes[1].after_note, 2)
  assert_eq(r.changes[2].code, "ADDED")
  assert_eq(r.changes[2].before_note, 0)
}

///|
test "note JSON contains no citation or instruction text" {
  let input = notes(["[]", doc([one("secret", 1), "HYPERLINK secret"])])
  let output = @moon-fieldcheck.compare_notes(input, "[]")
  assert_true(@json.valid(output))
  assert_true(output.find("secret") is None)
  assert_true(output.find("REMOVED") is Some(_))
}
