///|
// Only unmatched citations are candidates for a possible identifier change.
// Duplicate signatures must never be arbitrarily paired.
fn unpaired(doc : Document, other : Document) -> Map[String, Hit?] {
  let result : Map[String, Hit?] = Map::from_array([])
  for hit in doc.ordered {
    if !other.unique.contains(hit.id) {
      let key = hit.signature
      if result.contains(key) {
        result[key] = None
      } else {
        result[key] = Some(hit)
      }
    }
  }
  result
}

///|
fn document(text : String, side : String, issues : Array[Issue]) -> Document? {
  match decode(text) {
    Err(code) => {
      issues.push({ side, code, paragraph: 0, field: 0, related: 0, })
      None
    }
    Ok(events) => Some(read_document([events], side, issues))
  }
}

///|
fn summarize(doc : Document?) -> Summary {
  match doc {
    Some(value) => value.summary
    None => { fields: 0, citations: 0, bibliographies: 0, other: 0, stable: 0, }
  }
}

///|
/// Inspect the two serialized event streams. Results omit all text and IDs.
/// Only complete streams can establish absence. If there are field issues
/// on either side, compare known shared identifiers but skip unmatched IDs.
pub fn inspect_fields(before : String, after : String) -> Report {
  let issues : Array[Issue] = []
  let a = document(before, "before", issues)
  let b = document(after, "after", issues)
  compare_documents(a, b, issues)
}

///|
fn compare_documents(
  a : Document?,
  b : Document?,
  issues : Array[Issue],
) -> Report {
  let changes : Array[Change] = []
  let mut unchanged = 0
  match (a, b) {
    (Some(old), Some(current)) => {
      let from = unpaired(old, current)
      let to = unpaired(current, old)
      let paired : Map[String, Bool] = Map::from_array([])
      let complete = old.complete && current.complete
      for hit in old.ordered {
        match current.unique.get(hit.id) {
          Some(next) =>
            if hit.signature == next.signature {
              unchanged += 1
            } else {
              changes.push({
                code: "ITEMS_CHANGED",
                before: hit.paragraph,
                after: next.paragraph,
              })
            }
          None =>
            if complete {
              match (from.get(hit.signature), to.get(hit.signature)) {
                (Some(Some(_)), Some(Some(next))) => {
                  paired[next.id] = true
                  changes.push({
                    code: "ID_CHANGED",
                    before: hit.paragraph,
                    after: next.paragraph,
                  })
                }
                _ =>
                  changes.push({
                    code: "REMOVED",
                    before: hit.paragraph,
                    after: 0,
                  })
              }
            }
        }
      }
      if complete {
        for hit in current.ordered {
          if !old.unique.contains(hit.id) && !paired.contains(hit.id) {
            changes.push({ code: "ADDED", before: 0, after: hit.paragraph, })
          }
        }
      }
    }
    _ => ()
  }
  {
    ok: a is Some(_) && b is Some(_),
    before: summarize(a),
    after: summarize(b),
    issues,
    changes,
    unchanged,
  }
}

///|
/// Return a JSON object as a string. Never expose source values, even if
/// the envelope or a citation's embedded CSL JSON fails to parse.
pub fn compare(before : String, after : String) -> String {
  @json.to_json(inspect_fields(before, after)).stringify()
}
