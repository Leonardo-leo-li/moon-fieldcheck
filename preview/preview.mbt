///|
/// Compare two JSON-encoded arrays of field events, returning a JSON report.
#export_name("compare")
pub fn compare(before : String, after : String) -> String {
  @audit.compare(before, after)
}

///|
/// Compare footnotes or endnotes in independent per-note field stacks.
#export_name("compareNotes")
pub fn compare_notes(before : String, after : String) -> String {
  @audit.compare_notes(before, after)
}
