///|
/// Note position is its one-based anchor order in the main text. A zero
/// location means no counterpart exists, or the input envelope was invalid.
#derive(@json.ToJson)
pub(all) struct NoteChange {
  code : String
  before_note : Int32
  before : Int32
  after_note : Int32
  after : Int32
}

///|
#derive(@json.ToJson)
pub(all) struct NoteIssue {
  side : String
  code : String
  note : Int32
  paragraph : Int32
  field : Int32
  related : Int32
}

///|
#derive(@json.ToJson)
pub(all) struct NoteReport {
  ok : Bool
  before_notes : Int32
  after_notes : Int32
  before : Summary
  after : Summary
  issues : Array[NoteIssue]
  changes : Array[NoteChange]
  unchanged : Int32
}

///|
priv struct Locations {
  mut count : Int32
  slots : Array[(Int32, Int32)]
}

///|
// Give each event an internal location index. The existing matching engine
// only copies positions; mapping back keeps the full paragraph range intact.
fn note_document(
  text : String,
  side : String,
  issues : Array[Issue],
  loc : Locations,
) -> Document? {
  fn invalid(code : String, note : Int32) -> Document? {
    loc.slots.push((note, 0))
    issues.push({
      side,
      code,
      field: 0,
      related: 0,
      paragraph: loc.slots.length() - 1,
    })
    None
  }
  let groups = match read_json(text) {
    Some(Array(groups)) => groups
    Some(_) => return invalid("INVALID_EVENT", 0)
    None => return invalid("INVALID_JSON", 0)
  }
  let streams = []
  for i, group in groups {
    guard group is Array(batch) else { return invalid("INVALID_EVENT", i + 1) }
    guard decode_events(batch) is Ok(events) else {
      return invalid("INVALID_EVENT", i + 1)
    }
    for j, event in events {
      let (kind, paragraph, source) = event
      loc.slots.push((i + 1, paragraph))
      events[j] = (kind, loc.slots.length() - 1, source)
    }
    streams.push(events)
  }
  loc.count = groups.length()
  Some(read_document(streams, side, issues))
}

///|
/// Compare one note kind at a time. Each side is a JSON array of event
/// arrays, including one empty array per referenced note without fields.
pub fn inspect_notes(before : String, after : String) -> NoteReport {
  let old : Locations = { count: 0, slots: [(0, 0)], }
  let current : Locations = { count: 0, slots: [(0, 0)], }
  let diagnostics = []
  let a = note_document(before, "before", diagnostics, old)
  let b = note_document(after, "after", diagnostics, current)
  let report = compare_documents(a, b, diagnostics)
  let issues : Array[NoteIssue] = []
  for issue in report.issues {
    let positions = if issue.side == "before" { old } else { current }
    let (note, paragraph) = positions.slots[issue.paragraph]
    issues.push({
      side: issue.side,
      code: issue.code,
      note,
      paragraph,
      field: issue.field,
      related: issue.related,
    })
  }
  let changes : Array[NoteChange] = []
  for change in report.changes {
    let (before_note, from) = old.slots[change.before]
    let (after_note, to) = current.slots[change.after]
    changes.push({
      code: change.code,
      before_note,
      before: from,
      after_note,
      after: to,
    })
  }
  {
    ok: report.ok,
    before_notes: old.count,
    after_notes: current.count,
    before: report.before,
    after: report.after,
    issues,
    changes,
    unchanged: report.unchanged,
  }
}

///|
/// Serialize a single kind of note comparison without returning raw IDs.
pub fn compare_notes(before : String, after : String) -> String {
  @json.to_json(inspect_notes(before, after)).stringify()
}
