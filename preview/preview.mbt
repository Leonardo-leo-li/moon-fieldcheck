///|
/// Compare two JSON-encoded arrays of field events, returning a JSON report.
#export_name("compare")
pub fn compare(before : String, after : String) -> String {
  @audit.compare(before, after)
}
