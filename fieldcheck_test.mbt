///|
fn encode(events : Array[(String, Int32, String)]) -> String {
  @json.to_json(events).stringify()
}

///|
fn citation(id : String, items : String) -> String {
  " ADDIN ZOTERO_ITEM CSL_CITATION {\"citationID\":\"\{id}\",\"citationItems\":\{items}} "
}

///|
fn one(id : String, key : Int32) -> String {
  citation(id, "[{\"id\":\{key}}]")
}

///|
fn doc(instructions : Array[String]) -> String {
  let events = []
  for index, instruction in instructions {
    let p = index + 1
    events.push(("begin", p, ""))
    events.push(("instr", p, instruction))
    events.push(("end", p, ""))
  }
  encode(events)
}

///|
test "empty documents are valid and all counters start at zero" {
  let report = @moon-fieldcheck.inspect_fields("[]", "[]")
  assert_true(report.ok)
  assert_eq(report.unchanged, 0)
  assert_eq(report.before.fields, 0)
  assert_eq(report.after.stable, 0)
  assert_eq(report.issues.length(), 0)
  assert_eq(report.changes.length(), 0)
}

///|
test "fragments spanning paragraphs keep start position, separator optional" {
  let source = encode([
    ("begin", 12, ""),
    ("instr", 12, " AD"),
    ("instr", 13, "DIN ZOTERO_ITEM CSL_CITATION {\"cita"),
    ("instr", 14, "tionID\":\"abc\", \"citationItems\":[{\"id\":5}]} "),
    ("separate", 15, ""),
    ("end", 16, ""),
  ])
  let report = @moon-fieldcheck.inspect_fields(source, doc([one("abc", 6)]))
  assert_eq(report.before.stable, 1)
  assert_eq(report.issues.length(), 0)
  assert_eq(report.changes.length(), 1)
  assert_eq(report.changes[0].before, 12)
  assert_eq(report.changes[0].after, 1)
  assert_eq(report.changes[0].code, "ITEMS_CHANGED")
}

///|
test "stack isolates instructions and supports nested result fields" {
  let source = encode([
    ("begin", 1, ""),
    ("instr", 1, "ADDIN ZOTERO_"),
    ("begin", 2, ""),
    ("instr", 2, "PAGE"),
    ("end", 2, ""),
    ("instr", 3, "BIBL {\"uncited\":[]} CSL_BIBLIOGRAPHY"),
    ("separate", 3, ""),
    ("begin", 4, ""),
    ("instr", 4, one("nested", 11)),
    ("end", 4, ""),
    ("end", 5, ""),
  ])
  let report = @moon-fieldcheck.inspect_fields(source, "[]")
  assert_eq(report.before.fields, 3)
  assert_eq(report.before.other, 1)
  assert_eq(report.before.bibliographies, 1)
  assert_eq(report.before.citations, 1)
  assert_eq(report.issues.length(), 0)
  assert_eq(report.changes[0].before, 4)
  assert_eq(report.changes[0].code, "REMOVED")
}

///|
test "recognition is anchored, handles whitespace and ignores lookalikes" {
  let source = doc([
    "HYPERLINK \"ADDIN ZOTERO_ITEM\"", "ADDIN ZOTERO_ITEM_MORE CSL_CITATION {}",
    "ADDIN ZOTERO_BIBLIOGRAPHY", " \taddin \n Zotero_Bibl {} CSL_BIBLIOGRAPHY", "\taddin   zotero_item  csl_citation {\"citationID\":\"X\",\"citationItems\":[{\"id\":4}]}",
    "ADDIN ZOTERO_ITEM {\"citationID\":\"Y\",\"citationItems\":[{\"id\":5}]}",
  ])
  let report = @moon-fieldcheck.inspect_fields("[]", source)
  assert_eq(report.after.fields, 6)
  assert_eq(report.after.citations, 2)
  assert_eq(report.after.bibliographies, 1)
  assert_eq(report.after.other, 3)
  assert_eq(report.changes[0].code, "ADDED")
  assert_eq(report.changes[0].before, 0)
  assert_eq(report.changes[1].after, 6)
}

///|
test "unpaired controls report their own positions without creating fields" {
  let broken = encode([("instr", 4, "x"), ("separate", 5, ""), ("end", 6, "")])
  let report = @moon-fieldcheck.inspect_fields("[]", broken)
  assert_true(report.ok)
  assert_eq(report.after.fields, 0)
  assert_eq(report.issues.length(), 3)
  for i, code in ["ORPHAN_INSTR", "ORPHAN_SEPARATE", "ORPHAN_END"] {
    assert_eq(report.issues[i].code, code)
    assert_eq(report.issues[i].side, "after")
    assert_eq(report.issues[i].field, 0)
    assert_eq(report.issues[i].paragraph, 4 + i)
  }
}

///|
test "a second separator and a late instruction invalidate only that frame" {
  let broken = encode([
    ("begin", 1, ""),
    ("instr", 1, one("a", 1)),
    ("separate", 2, ""),
    ("separate", 3, ""),
    ("instr", 4, "discard"),
    ("end", 5, ""),
    ("begin", 6, ""),
    ("instr", 6, one("b", 2)),
    ("end", 6, ""),
  ])
  let report = @moon-fieldcheck.inspect_fields(broken, doc([one("b", 2)]))
  assert_eq(report.before.citations, 2)
  assert_eq(report.before.stable, 1)
  assert_eq(report.unchanged, 1)
  assert_eq(report.issues.length(), 2)
  assert_eq(report.issues[0].code, "DUPLICATE_SEPARATE")
  assert_eq(report.issues[0].field, 1)
  assert_eq(report.issues[1].code, "INSTR_AFTER_SEPARATE")
  assert_eq(report.issues[1].paragraph, 4)
}

///|
test "every unfinished frame is located in opening order" {
  let nested = encode([
    ("begin", 2, ""),
    ("begin", 7, ""),
    ("instr", 7, one("x", 1)),
  ])
  let report = @moon-fieldcheck.inspect_fields(nested, "[]")
  assert_eq(report.before.stable, 0)
  assert_eq(report.before.citations, 1)
  assert_eq(report.issues.length(), 2)
  assert_eq(report.issues[0].code, "UNCLOSED_FIELD")
  assert_eq(report.issues[0].paragraph, 2)
  assert_eq(report.issues[1].field, 2)
  assert_eq(report.issues[1].paragraph, 7)
}

///|
test "malformed and duplicate-key JSON are not exposed or partially trusted" {
  let prefix = "ADDIN ZOTERO_ITEM CSL_CITATION "
  let report = @moon-fieldcheck.inspect_fields(
    doc([
      prefix + "{\"citationID\":\"sensitive\"",
      prefix + "[]",
      prefix +
      "{\"citationID\":\"x\",\"citationID\":\"y\",\"citationItems\":[{\"id\":3}]}",
      prefix + "{} trailing",
      prefix,
    ]),
    "[]",
  )
  assert_eq(report.issues.length(), 5)
  for item in report.issues {
    assert_eq(item.code, "BAD_CITATION_JSON")
  }
  assert_eq(report.before.stable, 0)
}

///|
test "missing, blank and non-string identifiers cannot establish identity" {
  let report = @moon-fieldcheck.inspect_fields(
    doc([
      "ADDIN ZOTERO_ITEM {\"citationItems\":[{\"id\":1}]}",
      one("", 1),
      one("bad key", 1),
      "ADDIN ZOTERO_ITEM {\"citationID\":77,\"citationItems\":[{\"id\":1}]}",
    ]),
    "[]",
  )
  assert_eq(report.issues.length(), 4)
  assert_eq(report.issues[0].code, "MISSING_CITATION_ID")
  assert_eq(report.issues[1].code, "MISSING_CITATION_ID")
  assert_eq(report.issues[2].code, "UNSTABLE_CITATION_ID")
  assert_eq(report.issues[3].code, "UNSTABLE_CITATION_ID")
}

///|
test "all occurrences of a duplicated identifier are excluded even if items differ" {
  let before = doc(["PAGE", one("A", 1), one("a", 1), one("A", 2), one("A", 3)])
  let report = @moon-fieldcheck.inspect_fields(
    before,
    doc([one("A", 1), one("a", 2)]),
  )
  assert_eq(report.before.stable, 1)
  assert_eq(report.issues.length(), 2)
  for i, issue in report.issues {
    assert_eq(issue.code, "DUPLICATE_CITATION_ID")
    assert_eq(issue.field, i + 4)
    assert_eq(issue.related, 2)
  }
  assert_eq(report.changes.length(), 1)
  assert_eq(report.changes[0].code, "ITEMS_CHANGED")
  assert_eq(report.changes[0].before, 3)
}

///|
test "missing item keys and unsupported lists invalidate the entire citation" {
  let report = @moon-fieldcheck.inspect_fields(
    doc([
      citation("A", "[]"),
      citation("B", "{}"),
      citation("C", "[{\"id\":1},{}]"),
      citation("D", "[{\"id\":1.5}]"),
      citation("E", "[null]"),
    ]),
    "[]",
  )
  assert_eq(report.before.stable, 0)
  assert_eq(report.issues.length(), 5)
  for i, issue in report.issues {
    assert_eq(
      issue.code,
      if i < 2 {
        "INVALID_CITATION_ITEMS"
      } else {
        "MISSING_ITEM_ID"
      },
    )
  }
}

///|
test "set comparison ignores ordering, multiplicity, locator and paragraph moves" {
  let before = doc([citation("X", "[{\"id\":1},{\"id\":2},{\"id\":1}]")])
  let after = doc([
    "PAGE",
    citation("X", "[{\"id\":2,\"locator\":\"123\"},{\"id\":1}]"),
  ])
  let report = @moon-fieldcheck.inspect_fields(before, after)
  assert_eq(report.unchanged, 1)
  assert_eq(report.changes.length(), 0)
}

///|
test "URI identifiers take precedence over library-local IDs" {
  let before = doc([citation("x", "[{\"uris\":[\"u1\"],\"id\":99}]")])
  let same = doc([citation("x", "[{\"uris\":[\"u1\"],\"id\":10}]")])
  let changed = doc([citation("x", "[{\"uris\":[\"u2\"],\"id\":99}]")])
  assert_eq(@moon-fieldcheck.inspect_fields(before, same).unchanged, 1)
  assert_eq(
    @moon-fieldcheck.inspect_fields(before, changed).changes[0].code,
    "ITEMS_CHANGED",
  )
}

///|
test "URI sets ignore order and repetition but preserve membership" {
  let a = doc([citation("x", "[{\"id\":3,\"uris\":[\"A\",\"B\"]}]")])
  let b = doc([citation("x", "[{\"id\":3,\"uris\":[\"B\",\"A\"]}]")])
  let c = doc([citation("x", "[{\"id\":4,\"uris\":[\"A\",\"B\",\"B\"]}]")])
  let d = doc([citation("x", "[{\"id\":3,\"uris\":[\"A\",\"C\"]}]")])
  let e = doc([citation("x", "[{\"id\":3,\"uris\":[\"A,B\"]}]")])
  for other in [b, c] {
    let report = @moon-fieldcheck.inspect_fields(a, other)
    assert_eq(report.unchanged, 1)
    assert_eq(report.changes.length(), 0)
  }
  for other in [d, e] {
    let report = @moon-fieldcheck.inspect_fields(a, other)
    assert_eq(report.changes[0].code, "ITEMS_CHANGED")
  }
}

///|
test "scan past unusable URIs and fall back on item ID only if needed" {
  let a = doc([citation("x", "[{\"id\":3,\"uris\":[null,\"  \",4,\"A\"]}]")])
  let b = doc([citation("x", "[{\"uris\":[\"A\"]}]")])
  let c = doc([citation("x", "[{\"id\":3,\"uris\":[null,\"  \",4]}]")])
  assert_eq(@moon-fieldcheck.inspect_fields(a, b).unchanged, 1)
  assert_eq(@moon-fieldcheck.inspect_fields(c, doc([one("x", 3)])).unchanged, 1)
}

///|
test "exact Word MERGEFORMAT switch permits comparisons and genuine removals" {
  let a = doc([one("keep", 8), one("lost", 7)])
  let b = encode([
    ("begin", 1, ""),
    ("instr", 1, one("keep", 8) + " \\* MERGE"),
    ("instr", 1, "FORMAT  "),
    ("separate", 1, ""),
    ("end", 1, ""),
  ])
  let report = @moon-fieldcheck.inspect_fields(a, b)
  assert_eq(report.issues.length(), 0)
  assert_eq(report.unchanged, 1)
  assert_eq(report.changes.length(), 1)
  assert_eq(report.changes[0].code, "REMOVED")
  assert_eq(report.changes[0].before, 2)
}

///|
test "suffix allowlist never accepts arbitrary trailing data or malformed JSON" {
  let prefix = one("one", 1).trim_end().to_owned()
  for
    tail in [
      "\\* MERGEFORMAT", " \\* mergeformat", " \\* MERGEFORMAT garbage", " garbage \\* MERGEFORMAT",
      " \\* MERGEFORMAT \\* MERGEFORMAT", " \\* CHARFORMAT", " {} \\* MERGEFORMAT",
      " \\*MERGEFORMAT", " \\* MERGEFORMATX",
    ] {
    let report = @moon-fieldcheck.inspect_fields(doc([prefix + tail]), "[]")
    assert_eq(report.issues[0].code, "BAD_CITATION_JSON")
    assert_eq(report.changes.length(), 0)
  }
  let broken = doc(["ADDIN ZOTERO_ITEM CSL_CITATION { \\* MERGEFORMAT"])
  assert_eq(
    @moon-fieldcheck.inspect_fields(broken, "[]").issues[0].code,
    "BAD_CITATION_JSON",
  )
}

///|
test "a switch in a JSON string is still part of the item identifier" {
  let with_switch = doc([citation("x", "[{\"id\":\"key \\\\* MERGEFORMAT\"}]")])
  let shorter = doc([citation("x", "[{\"id\":\"key\"}]")])
  let report = @moon-fieldcheck.inspect_fields(with_switch, shorter)
  assert_eq(report.issues.length(), 0)
  assert_eq(report.changes[0].code, "ITEMS_CHANGED")
}

///|
test "numeric precision and text identities survive key serialization" {
  let before = doc([
    citation("a", "[{\"id\":9007199254740993}]"),
    one("b", 4),
    citation("c", "[{\"id\":\"x,s:y\"}]"),
  ])
  let after = doc([
    citation("a", "[{\"id\":9007199254740992}]"),
    citation("b", "[{\"id\":\"4\"}]"),
    citation("c", "[{\"id\":\"x\"},{\"id\":\"y\"}]"),
  ])
  let report = @moon-fieldcheck.inspect_fields(before, after)
  assert_eq(report.changes.length(), 3)
  for change in report.changes {
    assert_eq(change.code, "ITEMS_CHANGED")
  }
}

///|
test "match IDs before considering a possible reassignment" {
  let before = doc([one("keep", 1), one("lost", 2), one("old", 1)])
  let after = doc([one("new", 1), one("keep", 1), one("add", 3)])
  let report = @moon-fieldcheck.inspect_fields(before, after)
  assert_eq(report.unchanged, 1)
  assert_eq(report.changes.length(), 3)
  assert_eq(report.changes[0].code, "REMOVED")
  assert_eq(report.changes[0].after, 0)
  assert_eq(report.changes[1].code, "ID_CHANGED")
  assert_eq(report.changes[1].before, 3)
  assert_eq(report.changes[1].after, 1)
  assert_eq(report.changes[2].code, "ADDED")
}

///|
test "multiple plausible reassignment candidates are never paired" {
  let a = doc([one("A", 4), one("B", 4)])
  let b = doc([one("C", 4)])
  for
    report in [
      @moon-fieldcheck.inspect_fields(a, b),
      @moon-fieldcheck.inspect_fields(b, a),
    ] {
    assert_eq(report.changes.length(), 3)
    for change in report.changes {
      assert_true(change.code != "ID_CHANGED")
    }
  }
}

///|
test "unknown fields suppress speculative additions and removals" {
  let a = doc([one("a", 1), one("b", 2)])
  let b = doc(["ADDIN ZOTERO_ITEM {", one("c", 3), one("b", 5)])
  let report = @moon-fieldcheck.inspect_fields(a, b)
  assert_true(report.ok)
  assert_eq(report.issues.length(), 1)
  assert_eq(report.changes.length(), 1)
  assert_eq(report.changes[0].code, "ITEMS_CHANGED")
}

///|
test "event envelope validation is strict and all or nothing" {
  for
    text in [
      "null", "{}", "[1]", "[[\"begin\",1]]", "[[\"instr\",1,3]]", "[[\"begin\",1,\"extra\"]]",
      "[[\"separate\",1,\"\",0]]", "[[\"unknown\",1,\"\"]]", "[[\"end\",-1,\"\"]]",
      "[[\"end\",0,\"\"]]", "[[\"end\",1.5,\"\"]]", "[[\"begin\",2147483648,\"\"]]",
    ] {
    let report = @moon-fieldcheck.inspect_fields(text, doc([one("b", 1)]))
    assert_false(report.ok)
    assert_eq(report.issues[0].code, "INVALID_EVENT")
    assert_eq(report.changes.length(), 0)
  }
  let report = @moon-fieldcheck.inspect_fields("[", "{")
  assert_false(report.ok)
  assert_eq(report.issues.length(), 2)
  assert_eq(report.issues[0].code, "INVALID_JSON")
  assert_eq(report.issues[1].side, "after")
}

///|
test "JSON output never includes instruction fragments, titles, IDs or exception details" {
  let source = doc([
    citation(
      "private-id", "[{\"id\":\"private-item\",\"itemData\":{\"title\":\"private-book\"}}]",
    ),
    "ADDIN ZOTERO_ITEM {private-json",
    "HYPERLINK private-url",
  ])
  let text = @moon-fieldcheck.compare(source, "private-envelope")
  assert_true(@json.valid(text))
  assert_true(text.find("private") is None)
  assert_true(text.find("BAD_CITATION_JSON") is Some(_))
  assert_true(text.find("INVALID_JSON") is Some(_))
}

///|
test "all single split points within an ASCII command and payload are equivalent" {
  let full = one("split", 58)
  let plain = doc([full])
  for i = 0; i <= full.length(); i = i + 1 {
    let (left, right) = full.split_at(i)
    let chunks = encode([
      ("begin", 1, ""),
      ("instr", 1, left.to_owned()),
      ("instr", 1, ""),
      ("instr", 1, right.to_owned()),
      ("end", 1, ""),
    ])
    let result = @moon-fieldcheck.inspect_fields(plain, chunks)
    assert_eq(result.unchanged, 1)
    assert_eq(result.issues.length(), 0)
  }
}

///|
test "deep nested fields are scanned iteratively, not via recursion" {
  let events = []
  for n = 1; n <= 1024; n = n + 1 {
    events.push(("begin", n, ""))
    events.push(("instr", n, "PAGE"))
    events.push(("separate", n, ""))
  }
  for n = 1; n <= 1024; n = n + 1 {
    events.push(("end", n + 1024, ""))
  }
  let report = @moon-fieldcheck.inspect_fields(encode(events), "[]")
  assert_eq(report.before.other, 1024)
  assert_eq(report.issues.length(), 0)
}

///|
test "same paragraph may hold several independent fields" {
  let before = encode([
    ("begin", 4, ""),
    ("instr", 4, one("abc", 5)),
    ("end", 4, ""),
    ("begin", 4, ""),
    ("instr", 4, one("def", 6)),
    ("end", 4, ""),
  ])
  let after = doc([one("def", 7), one("abc", 5)])
  let report = @moon-fieldcheck.inspect_fields(before, after)
  assert_eq(report.unchanged, 1)
  assert_eq(report.changes[0].before, 4)
  assert_eq(report.changes[0].after, 1)
}

///|
test "duplicate IDs are counted even if one occurrence has no item" {
  let report = @moon-fieldcheck.inspect_fields(
    doc([citation("k", "[]"), one("k", 1)]),
    "[]",
  )
  assert_eq(report.before.stable, 0)
  assert_eq(report.issues.length(), 2)
  assert_eq(report.issues[0].code, "INVALID_CITATION_ITEMS")
  assert_eq(report.issues[1].code, "DUPLICATE_CITATION_ID")
  assert_eq(report.issues[1].related, 1)
}

///|
test "successful report contains no identifiers or citation text" {
  let before = doc([
    citation(
      "secret-cid", "[{\"id\":\"secret-item\",\"uris\":[\"secret-uri\"],\"itemData\":{\"title\":\"secret-title\"}}]",
    ),
  ])
  let after = doc([one("secret-cid", 71)])
  let result = @moon-fieldcheck.compare(before, after)
  assert_true(@json.valid(result))
  assert_true(result.find("ITEMS_CHANGED") is Some(_))
  assert_true(result.find("secret") is None)
}
