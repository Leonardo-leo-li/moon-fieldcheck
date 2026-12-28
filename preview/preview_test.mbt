///|
test "JS bridge serializes the same schema on all targets" {
  let output = @preview.compare("[]", "[]")
  assert_eq(
    output, "{\"ok\":true,\"before\":{\"fields\":0,\"citations\":0,\"bibliographies\":0,\"other\":0,\"stable\":0},\"after\":{\"fields\":0,\"citations\":0,\"bibliographies\":0,\"other\":0,\"stable\":0},\"issues\":[],\"changes\":[],\"unchanged\":0}",
  )
}
