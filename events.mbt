///|
/// All positions are one-based. Zero means no available position.
#derive(@json.ToJson)
pub(all) struct Issue {
  side : String
  code : String
  paragraph : Int32
  field : Int32
  related : Int32
}

///|
/// Counts use begin order, including unfinished fields.
#derive(@json.ToJson)
pub(all) struct Summary {
  fields : Int32
  citations : Int32
  bibliographies : Int32
  other : Int32
  stable : Int32
}

///|
/// The two locations are paragraph numbers, not field ordinals.
#derive(@json.ToJson)
pub(all) struct Change {
  code : String
  before : Int32
  after : Int32
}

///|
/// ok describes the event envelope only. Check issues for field diagnostics.
#derive(@json.ToJson)
pub(all) struct Report {
  ok : Bool
  before : Summary
  after : Summary
  issues : Array[Issue]
  changes : Array[Change]
  unchanged : Int32
}

///|
priv struct Frame {
  ordinal : Int32
  paragraph : Int32
  instruction : StringBuilder
  mut separated : Bool
  mut broken : Bool
}

///|
// Decode the envelope separately. Invalid input never becomes an empty
// document that would make the opposite side appear deleted.
fn decode(text : String) -> Result[Array[(String, Int32, String)], String] {
  let events = match read_json(text) {
    Some(Array(events)) => events
    Some(_) => return Err("INVALID_EVENT")
    None => return Err("INVALID_JSON")
  }
  decode_events(events)
}

///|
fn decode_events(
  events : Array[@json.Json],
) -> Result[Array[(String, Int32, String)], String] {
  let decoded = []
  for event in events {
    match event {
      Array([String(kind), Number(p, repr=Some(raw)), String(fragment)]) => {
        if p < 1.0 || p > 2147483647.0 || !ascii_digits(raw) {
          return Err("INVALID_EVENT")
        }
        match kind {
          "instr" => ()
          "begin" | "separate" | "end" =>
            if fragment != "" {
              return Err("INVALID_EVENT")
            }
          _ => return Err("INVALID_EVENT")
        }
        decoded.push((kind, p.to_int(), fragment))
      }
      _ => return Err("INVALID_EVENT")
    }
  }
  Ok(decoded)
}

///|
fn read_json(input : StringView) -> @json.Json? {
  Some(
    @json.parse(input, reject_duplicate_keys=true, preserve_number_repr=true),
  ) catch {
    _ => None
  }
}

///|
fn frames(
  events : Array[(String, Int32, String)],
  side : String,
  issues : Array[Issue],
  offset : Int32,
) -> Array[Frame] {
  let stack : Array[Frame] = []
  let fields : Array[Frame] = []
  for event in events {
    let (kind, paragraph, fragment) = event
    if kind == "begin" {
      let frame : Frame = {
        ordinal: offset + fields.length() + 1,
        paragraph,
        instruction: StringBuilder(),
        separated: false,
        broken: false,
      }
      fields.push(frame)
      stack.push(frame)
      continue
    }
    match stack.last() {
      None => {
        let code = match kind {
          "end" => "ORPHAN_END"
          "instr" => "ORPHAN_INSTR"
          _ => "ORPHAN_SEPARATE"
        }
        issues.push({ side, code, paragraph, field: 0, related: 0, })
      }
      Some(top) =>
        if kind == "end" {
          ignore(stack.pop())
        } else if top.separated {
          top.broken = true
          let code = if kind == "instr" {
            "INSTR_AFTER_SEPARATE"
          } else {
            "DUPLICATE_SEPARATE"
          }
          issues.push({ side, code, paragraph, field: top.ordinal, related: 0, })
        } else if kind == "separate" {
          top.separated = true
        } else {
          top.instruction.write_string(fragment)
        }
    }
  }
  for open in stack {
    open.broken = true
    issues.push({
      side,
      code: "UNCLOSED_FIELD",
      paragraph: open.paragraph,
      field: open.ordinal,
      related: 0,
    })
  }
  fields
}
