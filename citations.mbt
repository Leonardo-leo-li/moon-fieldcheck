///|
fn ascii_digits(text : String) -> Bool {
  for c in text.iter() {
    if !c.is_ascii_digit() {
      return false
    }
  }
  text != ""
}

///|
// Split only the instruction prefix. Never normalize the payload.
fn token(input : StringView) -> (String, StringView) {
  let view = input.trim()
  let end = match view.find_by(c => c.is_whitespace() || c == '{') {
    None => view.length()
    Some(pos) => pos
  }
  let (word, rest) = view.split_at(end)
  (word.to_owned().to_upper(), rest.trim())
}

///|
priv enum Instruction {
  Ordinary
  Bibliography
  Citation(StringView)
}

///|
fn recognize(text : String) -> Instruction {
  let (first, rest) = token(text.to_string_view())
  if first != "ADDIN" {
    return Ordinary
  }
  let (kind, payload) = token(rest)
  match kind {
    "ZOTERO_BIBL" => Bibliography
    "ZOTERO_ITEM" => {
      let (marker, body) = token(payload)
      if marker == "CSL_CITATION" {
        Citation(body)
      } else {
        Citation(payload)
      }
    }
    _ => Ordinary
  }
}

///|
fn stable_id(id : String) -> Bool {
  if id == "" || id.length() > 512 {
    return false
  }
  for c in id.iter() {
    if c.is_whitespace() || c.is_control() {
      return false
    }
  }
  true
}

///|
// One literal Word switch, outside the JSON, with a token boundary.
// The rest must still parse as a single object. Never cut at the last '}'.
fn citation_payload(raw : StringView) -> StringView {
  guard raw.strip_suffix("\\* MERGEFORMAT") is Some(prefix) else { return raw }
  let body = prefix.trim_end(chars=" \t\r\n")
  if body.length() < prefix.length() {
    body
  } else {
    raw
  }
}

///|
// URI, text key and integer key are separate namespaces. Preserve the
// numeric lexeme to avoid collisions for integer identifiers above 2^53.
fn item_key(item : @json.Json) -> String? {
  guard item is Object(data) else { return None }
  match data.get("uris") {
    Some(Array(values)) => {
      let uris : Map[String, Bool] = Map::from_array([])
      for value in values {
        if value is String(uri) && uri.trim().length() > 0 {
          uris[uri] = true
        }
      }
      if !uris.is_empty() {
        let keys = uris.keys().to_array()
        keys.sort()
        return Some("u:" + @json.to_json(keys).stringify())
      }
    }
    _ => ()
  }
  match data.get("id") {
    Some(String(key)) =>
      if key.trim().length() > 0 {
        Some("s:" + key)
      } else {
        None
      }
    Some(Number(_, repr=Some(raw))) =>
      if ascii_digits(raw) {
        Some("n:" + raw)
      } else {
        None
      }
    _ => None
  }
}

///|
// Stable set encoding. JSON string escaping prevents accidental collisions
// between a single identifier containing punctuation and several identifiers.
fn item_set(value : @json.Json?) -> Result[String, String] {
  guard value is Some(Array(items)) else {
    return Err("INVALID_CITATION_ITEMS")
  }
  if items.is_empty() {
    return Err("INVALID_CITATION_ITEMS")
  }
  let seen : Map[String, Bool] = Map::from_array([])
  let keys : Array[String] = []
  for item in items {
    guard item_key(item) is Some(key) else { return Err("MISSING_ITEM_ID") }
    if !seen.contains(key) {
      keys.push(key)
      seen[key] = true
    }
  }
  keys.sort()
  Ok(@json.to_json(keys).stringify())
}

///|
priv struct Hit {
  id : String
  signature : String
  paragraph : Int32
}

///|
priv struct Document {
  summary : Summary
  unique : Map[String, Hit]
  ordered : Array[Hit]
  complete : Bool
}

///|
fn read_document(
  streams : Array[Array[(String, Int32, String)]],
  side : String,
  issues : Array[Issue],
) -> Document {
  let start = issues.length()
  let fields : Array[Frame] = []
  // Every note gets a separate stack, but matching and duplicate checks
  // operate across all notes of the same kind, in main-text anchor order.
  for events in streams {
    fields.append(frames(events, side, issues, fields.length()))
  }
  let mut citations = 0
  let mut bibliographies = 0
  let first : Map[String, Int32] = Map::from_array([])
  let repeated : Map[String, Bool] = Map::from_array([])
  let candidates : Array[Hit] = []
  for frame in fields {
    fn record(code : String, related : Int32) -> Unit {
      issues.push({
        side,
        code,
        paragraph: frame.paragraph,
        field: frame.ordinal,
        related,
      })
    }
    match recognize(frame.instruction.to_string()) {
      Ordinary => ()
      Bibliography => bibliographies += 1
      Citation(raw) => {
        citations += 1
        let data = match read_json(citation_payload(raw)) {
          Some(Object(data)) => data
          _ => {
            record("BAD_CITATION_JSON", 0)
            continue
          }
        }
        let id = match data.get("citationID") {
          None | Some(Null) | Some(String("")) => {
            record("MISSING_CITATION_ID", 0)
            ""
          }
          Some(String(s)) if stable_id(s) => s
          _ => {
            record("UNSTABLE_CITATION_ID", 0)
            ""
          }
        }
        if id != "" {
          match first.get(id) {
            None => first[id] = frame.ordinal
            Some(original) => {
              repeated[id] = true
              record("DUPLICATE_CITATION_ID", original)
            }
          }
        }
        match item_set(data.get("citationItems")) {
          Err(code) => record(code, 0)
          Ok(signature) =>
            if !frame.broken && id != "" {
              candidates.push({ id, signature, paragraph: frame.paragraph, })
            }
        }
      }
    }
  }
  let ordered : Array[Hit] = []
  let unique : Map[String, Hit] = Map::from_array([])
  for hit in candidates {
    if !repeated.contains(hit.id) {
      ordered.push(hit)
      unique[hit.id] = hit
    }
  }
  let summary : Summary = {
    fields: fields.length(),
    citations,
    bibliographies,
    other: fields.length() - citations - bibliographies,
    stable: ordered.length(),
  }
  { summary, ordered, unique, complete: issues.length() == start, }
}
