///|
fn sample(p : Int32, item : Int32) -> String {
  let payload = "{\"citationID\":\"demo1\",\"citationItems\":[{\"id\":\{item}}]}"
  @json.to_json([
    ("begin", p, ""),
    ("instr", p, " ADDIN ZOTERO_"),
    ("instr", p, "ITEM CSL_CITATION " + payload),
    ("end", p, ""),
  ]).stringify()
}

///|
fn main {
  println(@audit.compare(sample(2, 11), sample(5, 22)))
}
